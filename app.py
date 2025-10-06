import io
import re
from typing import Tuple

import pandas as pd
import streamlit as st

# =====================
# ====== CONFIG =======
# Ajusta aquí si tus columnas tienen otros nombres
COLS = {
    "year": "ano_eje",
    "exp": "nro_not_exp",
    "cycle": "ciclo",
    "phase": "fase",
    "debit": "debe",
    "credit": "haber",
    "type": "tipo_ctb",
    "account": "cuenta",      # si no existe, se espera mayor/sub_cta
    "mayor": "mayor",
    "subcta": "sub_cta",
}

EQUIV_SHEET = "Hoja de Trabajo"
EQUIV_ACCOUNT = "Cuentas Contables"
EQUIV_RUBRO = "Rubros"

# =====================
# ====== UTILS ========
def ensure_columns(df: pd.DataFrame, names):
    missing = [c for c in names if c not in df.columns]
    if missing:
        raise ValueError(f"Faltan columnas: {missing}")

def normalize_text(s: pd.Series) -> pd.Series:
    return s.astype(str).str.strip()

def derive_mayor_subcta(df: pd.DataFrame) -> pd.DataFrame:
    # Si ya existen, no tocar
    if COLS["mayor"] in df.columns and COLS["subcta"] in df.columns:
        return df

    if COLS["account"] not in df.columns:
        raise ValueError(
            "No se encontraron columnas 'mayor'/'sub_cta' ni 'cuenta' para derivarlas."
        )

    cuenta = normalize_text(df[COLS["account"]])
    # Tomar primeros 4 y 6 dígitos si cumple patrón
    mayor = cuenta.str.extract(r"(\d{4})")[0]
    subcta = cuenta.str.extract(r"(\d{6})")[0]
    df[COLS["mayor"]] = mayor
    df[COLS["subcta"]] = subcta.str[4:6]
    return df

def build_mayor_subcta_key(df: pd.DataFrame) -> pd.Series:
    return normalize_text(df[COLS["mayor"]]) + "." + normalize_text(df[COLS["subcta"]])

def build_exp_id(df: pd.DataFrame) -> pd.Series:
    return (
        normalize_text(df[COLS['year']]) + "-" +
        normalize_text(df[COLS['exp']]) + "-" +
        normalize_text(df[COLS['cycle']]) + "-" +
        normalize_text(df[COLS['phase']])
    )

def apply_inversion_rule(df: pd.DataFrame) -> pd.DataFrame:
    """
    Regla solicitada:
    Invertir montos SÓLO cuando:
        mayor NO está en {1101, 1206}  Y  fase != 'G'
    """
    mayor_col = normalize_text(df[COLS["mayor"]])
    fase_col = normalize_text(df[COLS["phase"]]).str.upper()

    mask_no_1101_1206 = ~mayor_col.isin(["1101", "1206"])
    mask_fase_not_G = fase_col != "G"
    mask_invertir = mask_no_1101_1206 & mask_fase_not_G

    # swap/invert debe/haber donde corresponda
    debe = pd.to_numeric(df[COLS["debit"]], errors="coerce").fillna(0)
    haber = pd.to_numeric(df[COLS["credit"]], errors="coerce").fillna(0)

    # "invierte los signos/valores": swap y cambio de signo
    new_debe = df[COLS["debit"]].copy()
    new_haber = df[COLS["credit"]].copy()

    new_debe[mask_invertir] = (-haber)[mask_invertir]
    new_haber[mask_invertir] = (-debe)[mask_invertir]

    df[COLS["debit"]] = pd.to_numeric(new_debe, errors="coerce").fillna(0)
    df[COLS["credit"]] = pd.to_numeric(new_haber, errors="coerce").fillna(0)
    return df

def merge_equivalences(mov: pd.DataFrame, equiv: pd.DataFrame) -> pd.DataFrame:
    key_mov = build_mayor_subcta_key(mov).rename("key")
    mov = mov.copy()
    mov["mayor_subcta"] = key_mov

    equiv = equiv.copy()
    ensure_columns(equiv, [EQUIV_ACCOUNT, EQUIV_RUBRO])
    equiv["key"] = normalize_text(equiv[EQUIV_ACCOUNT])

    out = mov.merge(equiv[["key", EQUIV_RUBRO]], how="left", left_on="mayor_subcta", right_on="key")
    out.drop(columns=["key"], inplace=True)
    return out

def export_to_excel(df_full: pd.DataFrame) -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="xlsxwriter") as writer:
        # Hoja 1: Resultado_Completo
        df_full.to_excel(writer, index=False, sheet_name="Resultado_Completo")

        # Hoja 2 y 3
        if COLS["type"] in df_full.columns and COLS["mayor"] in df_full.columns:
            tipo1 = df_full[df_full[COLS["type"]] == 1]
            tipo1_1101 = tipo1[tipo1[COLS["mayor"]] == "1101"]
            tipo1_no1101 = tipo1[tipo1[COLS["mayor"]] != "1101"]

            tipo1_1101.to_excel(writer, index=False, sheet_name="TipoCTB1_1101")
            tipo1_no1101.to_excel(writer, index=False, sheet_name="TipoCTB1_No1101")
        else:
            # si faltan columnas, igual escribimos vacías para mantener interfaz
            pd.DataFrame().to_excel(writer, index=False, sheet_name="TipoCTB1_1101")
            pd.DataFrame().to_excel(writer, index=False, sheet_name="TipoCTB1_No1101")
    return buffer.getvalue()

# =====================
# ====== UI ===========
st.set_page_config(page_title="Procesador SIAF con Equivalencias (RO)", layout="wide")

st.title("Procesador de Exp Contable – SIAF con Equivalencias (RO)")
st.caption("Regla de inversión: mayor ∉ {1101, 1206} y fase != 'G'")

st.sidebar.header("Cargar archivos")
mov_file = st.sidebar.file_uploader("Excel de Movimientos (SIAF)", type=["xls", "xlsx"])
equiv_file = st.sidebar.file_uploader("Excel de Equivalencias (Hoja: 'Hoja de Trabajo')", type=["xls", "xlsx"])

if mov_file and equiv_file:
    try:
        # Leer movimientos
        df_mov = pd.read_excel(mov_file)
        ensure_columns(df_mov, [COLS["year"], COLS["exp"], COLS["cycle"], COLS["phase"], COLS["debit"], COLS["credit"]])
        df_mov = derive_mayor_subcta(df_mov)

        # Normalizaciones
        for c in [COLS["mayor"], COLS["subcta"], COLS["phase"]]:
            if c in df_mov.columns:
                df_mov[c] = normalize_text(df_mov[c])

        # ID expediente
        df_mov["exp_contable"] = build_exp_id(df_mov)

        # Regla de inversión actualizada
        df_mov = apply_inversion_rule(df_mov)

        # Leer equivalencias
        df_equiv = pd.read_excel(equiv_file, sheet_name=EQUIV_SHEET)
        df_out = merge_equivalences(df_mov, df_equiv)

        st.success("Archivos procesados correctamente.")
        st.dataframe(df_out.head(200))

        xlsx_bytes = export_to_excel(df_out)
        st.download_button(
            label="⬇️ Exportar Excel (3 hojas)",
            data=xlsx_bytes,
            file_name="resultado_equivalencias.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

        with st.expander("Columnas detectadas y configuración"):
            st.json(COLS)

    except Exception as e:
        st.error(f"Ocurrió un error: {e}")
else:
    st.info("Sube ambos archivos para procesar: Movimientos y Equivalencias ('Hoja de Trabajo').")
