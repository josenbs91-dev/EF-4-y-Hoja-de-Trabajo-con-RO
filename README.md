# EF-4-y-Hoja-de-Trabajo-con-RO

Aplicación **Streamlit** para procesar movimientos contables del **SIAF** y aplicar **equivalencias** desde una *Hoja de Trabajo*, con la siguiente regla **actualizada** para ajustar montos:

> **Regla de inversión de montos**: *Solo* se invierten los valores de **`debe`** y **`haber`** cuando el expediente **no** pertenece a `mayor` **1101 ni 1206** **y** su columna **`fase`** **no** es `'G'`.

En otras palabras, **NO** se invierten los montos si:
- `mayor` es **1101** o **1206**, o
- `fase` es **'G'**.

---

## Flujo
1. Carga un Excel **principal** con los movimientos SIAF (hoja por defecto o seleccionable) y un Excel de **equivalencias** que contenga una hoja llamada **`Hoja de Trabajo`** con al menos estas columnas:
   - `Cuentas Contables`
   - `Rubros`
2. Se construye el identificador `exp_contable` concatenando `ano_eje`, `nro_not_exp`, `ciclo` y `fase` (separados por guiones).
3. Se determina `mayor` y `sub_cta` desde la cuenta contable (si existe la columna `mayor` y/o `sub_cta` se respetan; si solo hay `cuenta` se derivan los primeros 4 y 6 dígitos).
4. **Ajuste de montos** mediante la regla descrita arriba.
5. **Equivalencias**: se hace *left join* por `mayor.sub_cta` (por ejemplo `1101.01`) de los movimientos contra `Cuentas Contables` y se trae el `Rubro`.
6. **Salida**: se genera un Excel con tres hojas:
   - `Resultado_Completo`: todos los registros con equivalencias
   - `TipoCTB1_1101`: filtrado por `tipo_ctb == 1` y `mayor == 1101`
   - `TipoCTB1_No1101`: filtrado por `tipo_ctb == 1` y `mayor != 1101`

> Si tu estructura varía, ajusta los nombres de columna en la sección **CONFIG** dentro de `app.py`.

---

## Requisitos
- Python 3.9+
- Ver `requirements.txt`

Instalación rápida:
```bash
pip install -r requirements.txt
```

## Ejecutar
```bash
streamlit run app.py
```

Abre la URL que te muestre Streamlit (normalmente `http://localhost:8501`).

---

## Formato de Entradas

### Excel de Movimientos (SIAF)
Columnas esperadas (puedes renombrar en **CONFIG** si difieren):
- `ano_eje`, `nro_not_exp`, `ciclo`, `fase`
- `debe`, `haber`
- `tipo_ctb` (numérico 1, 2, ...)
- `cuenta` **o** las columnas derivadas: `mayor`, `sub_cta`
- Opcionalmente: `mayor` y `sub_cta` ya calculadas

### Excel de Equivalencias
- Hoja: **`Hoja de Trabajo`**
- Columnas: `Cuentas Contables`, `Rubros`

`Cuentas Contables` debe coincidir con el formato `mayor.sub_cta`, por ejemplo `1101.01`.

---

## Cambios respecto al repositorio original
- Se implementó la nueva condición: **solo invertir `debe`/`haber` cuando `mayor` no está en {1101, 1206} y `fase` != `'G'`**.
- Limpieza y robustez en lectura de columnas y derivación de `mayor`/`sub_cta` desde `cuenta` si fuera necesario.
- Validaciones y mensajes de ayuda en la interfaz.

---

## Exportación
El botón **"Exportar Excel"** descarga un archivo `.xlsx` con las tres hojas descritas.

---

## Licencia
MIT
