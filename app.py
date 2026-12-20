# -*- coding: utf-8 -*-
"""
DataClean: diagnóstico y limpieza de datos
Aplicación web desarrollada con Streamlit.
"""

from io import BytesIO

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import streamlit as st

# ------------------------------------------------------------
# CONFIGURACIÓN GENERAL
# ------------------------------------------------------------
st.set_page_config(
    page_title="DataClean | Limpieza de datos",
    page_icon="",
    layout="wide"
)

sns.set_theme(style="whitegrid")
pd.set_option("display.max_columns", None)

st.title("DataClean: diagnóstico y limpieza de datos")
st.write(
    "Cargue una base Excel o CSV para evaluar su calidad, "
    "identificar valores faltantes y posibles valores atípicos, "
    "y generar una versión procesada."
)

# ------------------------------------------------------------
# FUNCIONES
# ------------------------------------------------------------
def leer_archivo(archivo):
    """Lee archivos CSV o Excel cargados mediante Streamlit."""
    nombre = archivo.name.lower()

    if nombre.endswith(".csv"):
        try:
            return pd.read_csv(archivo)
        except UnicodeDecodeError:
            archivo.seek(0)
            return pd.read_csv(archivo, encoding="latin-1")

    if nombre.endswith((".xlsx", ".xls")):
        return pd.read_excel(archivo)

    raise ValueError("Formato no compatible. Utilice CSV, XLSX o XLS.")


def detectar_atipicos(datos, variables):
    """Calcula límites IQR y cantidad de posibles atípicos."""
    limites = {}
    resultados = []

    for variable in variables:
        serie = pd.to_numeric(datos[variable], errors="coerce").dropna()

        if serie.empty:
            limites[variable] = (np.nan, np.nan)
            resultados.append({
                "Variable": variable,
                "Límite inferior": np.nan,
                "Límite superior": np.nan,
                "Cantidad de posibles atípicos": 0
            })
            continue

        q1 = serie.quantile(0.25)
        q3 = serie.quantile(0.75)
        iqr = q3 - q1
        inferior = q1 - 1.5 * iqr
        superior = q3 + 1.5 * iqr

        limites[variable] = (inferior, superior)
        mascara = (datos[variable] < inferior) | (datos[variable] > superior)

        resultados.append({
            "Variable": variable,
            "Límite inferior": inferior,
            "Límite superior": superior,
            "Cantidad de posibles atípicos": int(mascara.sum())
        })

    return limites, pd.DataFrame(resultados)


def construir_excel(datos):
    """Devuelve el contenido de un Excel en memoria."""
    salida = BytesIO()
    with pd.ExcelWriter(salida, engine="openpyxl") as writer:
        datos.to_excel(writer, index=False, sheet_name="Base limpia")
    salida.seek(0)
    return salida.getvalue()


# ------------------------------------------------------------
# CARGA DEL ARCHIVO
# ------------------------------------------------------------
archivo = st.file_uploader(
    "Seleccione su base de datos",
    type=["xlsx", "xls", "csv"],
    help="Puede cargar archivos Excel o CSV."
)

if archivo is None:
    st.info("Para comenzar, cargue un archivo Excel o CSV.")
    st.stop()

try:
    df = leer_archivo(archivo)
except Exception as error:
    st.error(f"No fue posible leer el archivo: {error}")
    st.stop()

if df.empty:
    st.error("El archivo no contiene registros.")
    st.stop()

st.success(f"Archivo cargado correctamente: {archivo.name}")

# Usar una clave asociada al archivo para evitar conservar resultados
# de una carga anterior.
clave_archivo = f"{archivo.name}_{archivo.size}"
if st.session_state.get("clave_archivo") != clave_archivo:
    st.session_state["clave_archivo"] = clave_archivo
    st.session_state.pop("df_limpio", None)

# ------------------------------------------------------------
# VISTA PRELIMINAR Y CONFIGURACIÓN
# ------------------------------------------------------------
st.subheader("1. Vista preliminar")
col_a, col_b = st.columns(2)
col_a.metric("Observaciones", f"{df.shape[0]:,}")
col_b.metric("Variables", f"{df.shape[1]:,}")
st.dataframe(df.head(10), use_container_width=True)

st.subheader("2. Configuración de variables")
columnas_id = st.multiselect(
    "Seleccione las columnas identificadoras que deben excluirse "
    "del análisis de valores atípicos:",
    options=list(df.columns),
    default=[
        c for c in df.columns
        if str(c).strip().lower() in
        {"id", "dni", "codigo", "código", "nro", "número"}
    ]
)

variables_numericas = [
    c for c in df.select_dtypes(include=np.number).columns
    if c not in columnas_id
]
variables_categoricas = [
    c for c in df.columns
    if c not in variables_numericas and c not in columnas_id
]

st.caption(
    "Las columnas identificadoras se conservan en la base, "
    "pero no se imputan ni se evalúan como variables de análisis."
)
st.write("Variables cuantitativas:", variables_numericas or "Ninguna")
st.write("Variables categóricas:", variables_categoricas or "Ninguna")

# ------------------------------------------------------------
# DIAGNÓSTICO
# ------------------------------------------------------------
st.subheader("3. Diagnóstico inicial")

faltantes = df.isna().sum()
total_faltantes = int(faltantes.sum())
duplicados = int(df.duplicated().sum())

tabla_faltantes = pd.DataFrame({
    "Variable": df.columns,
    "Tipo de dato": [str(df[c].dtype) for c in df.columns],
    "Valores faltantes": [int(faltantes[c]) for c in df.columns],
    "Porcentaje faltante": [
        round(float(faltantes[c] / len(df) * 100), 2) for c in df.columns
    ]
})
st.dataframe(tabla_faltantes, use_container_width=True)

limites_iqr, tabla_atipicos = detectar_atipicos(df, variables_numericas)
total_atipicos = (
    int(tabla_atipicos["Cantidad de posibles atípicos"].sum())
    if not tabla_atipicos.empty else 0
)

m1, m2, m3 = st.columns(3)
m1.metric("Valores faltantes", f"{total_faltantes:,}")
m2.metric("Posibles valores atípicos", f"{total_atipicos:,}")
m3.metric("Registros duplicados", f"{duplicados:,}")

st.markdown("**Detección de posibles valores atípicos mediante IQR**")
if tabla_atipicos.empty:
    st.info("No hay variables cuantitativas para evaluar valores atípicos.")
else:
    st.dataframe(
        tabla_atipicos.round(3),
        use_container_width=True,
        hide_index=True
    )

# Gráficos del diagnóstico
g1, g2 = st.columns(2)

with g1:
    st.markdown("**Valores faltantes por variable**")
    fig, ax = plt.subplots(figsize=(7, 4))
    faltantes.plot(kind="bar", ax=ax, color="steelblue")
    ax.set_ylabel("Cantidad")
    ax.set_xlabel("Variable")
    ax.tick_params(axis="x", rotation=60)
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)

with g2:
    st.markdown("**Posibles valores atípicos por variable**")
    fig, ax = plt.subplots(figsize=(7, 4))
    if not tabla_atipicos.empty:
        sns.barplot(
            data=tabla_atipicos,
            x="Variable",
            y="Cantidad de posibles atípicos",
            color="indianred",
            ax=ax
        )
        ax.tick_params(axis="x", rotation=60)
    else:
        ax.text(0.5, 0.5, "No hay variables cuantitativas",
                ha="center", va="center")
        ax.set_xticks([])
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)

# ------------------------------------------------------------
# OPCIONES DE LIMPIEZA
# ------------------------------------------------------------
st.subheader("4. Tratamiento de datos")

if total_faltantes == 0 and total_atipicos == 0:
    st.success(
        "No se detectaron valores faltantes ni posibles valores atípicos "
        "con los criterios aplicados. La base puede conservarse sin cambios."
    )
else:
    st.warning(
        "Se detectaron posibles problemas de calidad. Revise las opciones "
        "de tratamiento y considere si son adecuadas para su investigación."
    )

metodo_atipicos = st.radio(
    "Tratamiento de posibles valores atípicos:",
    options=[
        "Winsorización mediante límites IQR",
        "Conservar los valores originales"
    ],
    horizontal=True
)

if st.button("Ejecutar diagnóstico y limpieza", type="primary"):
    df_limpio = df.copy()
    registro = []

    # Imputación de variables cuantitativas con mediana.
    for variable in variables_numericas:
        cantidad = int(df_limpio[variable].isna().sum())
        if cantidad > 0:
            mediana = df_limpio[variable].median()
            if pd.notna(mediana):
                df_limpio[variable] = df_limpio[variable].fillna(mediana)
                registro.append({
                    "Variable": variable,
                    "Procedimiento": "Imputación con mediana",
                    "Cantidad de celdas": cantidad
                })

    # Imputación de variables categóricas con moda.
    for variable in variables_categoricas:
        cantidad = int(df_limpio[variable].isna().sum())
        if cantidad > 0:
            moda = df_limpio[variable].mode(dropna=True)
            if not moda.empty:
                df_limpio[variable] = df_limpio[variable].fillna(moda.iloc[0])
                registro.append({
                    "Variable": variable,
                    "Procedimiento": "Imputación con moda",
                    "Cantidad de celdas": cantidad
                })

    # Winsorización con límites calculados sobre la base original.
    if metodo_atipicos == "Winsorización mediante límites IQR":
        for variable in variables_numericas:
            inferior, superior = limites_iqr[variable]
            if pd.notna(inferior) and pd.notna(superior):
                mascara = (
                    (df_limpio[variable] < inferior) |
                    (df_limpio[variable] > superior)
                )
                cantidad = int(mascara.sum())
                if cantidad > 0:
                    df_limpio[variable] = df_limpio[variable].clip(
                        lower=inferior,
                        upper=superior
                    )
                    registro.append({
                        "Variable": variable,
                        "Procedimiento": "Winsorización mediante IQR",
                        "Cantidad de celdas": cantidad
                    })

    st.session_state["df_limpio"] = df_limpio
    st.session_state["registro_limpieza"] = pd.DataFrame(registro)

# ------------------------------------------------------------
# RESULTADOS Y COMPARACIÓN
# ------------------------------------------------------------
if "df_limpio" in st.session_state:
    df_limpio = st.session_state["df_limpio"]
    registro = st.session_state.get("registro_limpieza", pd.DataFrame())

    st.subheader("5. Resultados de la limpieza")
    st.success("Proceso de procesamiento finalizado.")

    if registro.empty:
        st.write("No fue necesario modificar celdas de la base de datos.")
    else:
        st.markdown("**Registro de procedimientos aplicados**")
        st.dataframe(registro, use_container_width=True, hide_index=True)

    v1, v2, v3 = st.columns(3)
    v1.metric("Observaciones finales", f"{df_limpio.shape[0]:,}")
    v2.metric("Faltantes finales", f"{int(df_limpio.isna().sum().sum()):,}")
    v3.metric("Duplicados finales", f"{int(df_limpio.duplicated().sum()):,}")

    st.markdown("**Comparación de valores faltantes**")
    comparacion_faltantes = pd.DataFrame({
        "Variable": df.columns,
        "Antes": df.isna().sum().values,
        "Después": df_limpio.isna().sum().values
    })
    st.dataframe(comparacion_faltantes, use_container_width=True, hide_index=True)

    if variables_numericas:
        filas = []
        for variable in variables_numericas:
            for momento, base in [("Antes", df), ("Después", df_limpio)]:
                filas.append({
                    "Variable": variable,
                    "Momento": momento,
                    "Media": base[variable].mean(),
                    "Mediana": base[variable].median(),
                    "Desviación estándar": base[variable].std()
                })

        st.markdown("**Estadísticos descriptivos antes y después**")
        st.dataframe(
            pd.DataFrame(filas).round(3),
            use_container_width=True,
            hide_index=True
        )

        variable_grafico = st.selectbox(
            "Seleccione una variable cuantitativa para comparar:",
            variables_numericas
        )

        fig, axes = plt.subplots(1, 2, figsize=(10, 4))
        sns.boxplot(y=df[variable_grafico], ax=axes[0], color="salmon")
        axes[0].set_title("Antes del tratamiento")
        sns.boxplot(y=df_limpio[variable_grafico], ax=axes[1],
                    color="lightgreen")
        axes[1].set_title("Después del tratamiento")
        fig.suptitle(variable_grafico)
        fig.tight_layout()
        st.pyplot(fig)
        plt.close(fig)

    st.markdown("**Vista previa de la base procesada**")
    st.dataframe(df_limpio.head(20), use_container_width=True)

    # --------------------------------------------------------
    # DESCARGAS
    # --------------------------------------------------------
    st.subheader("6. Descargar base procesada")
    d1, d2 = st.columns(2)

    with d1:
        st.download_button(
            "Descargar Excel",
            data=construir_excel(df_limpio),
            file_name="base_datos_limpia.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    with d2:
        csv_bytes = df_limpio.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "Descargar CSV",
            data=csv_bytes,
            file_name="base_datos_limpia.csv",
            mime="text/csv"
        )

    st.caption(
        "Los registros duplicados se informan, pero no se eliminan "
        "automáticamente. Los posibles valores atípicos no necesariamente "
        "son errores; valide cada decisión según el contexto de los datos."
    )
