
import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from io import BytesIO

# ==================================================
# 1. CONFIGURACIÓN GENERAL
# ==================================================

st.set_page_config(
    page_title="DataClean",
    page_icon="",
    layout="wide"
)

# Inicializar variables de sesión
if "pagina" not in st.session_state:
    st.session_state.pagina = "Inicio"

if "df_original" not in st.session_state:
    st.session_state.df_original = None

if "df_limpio" not in st.session_state:
    st.session_state.df_limpio = None

if "columnas_id" not in st.session_state:
    st.session_state.columnas_id = []

if "limpieza_realizada" not in st.session_state:
    st.session_state.limpieza_realizada = False


# ==================================================
# 2. FUNCIONES DE NAVEGACIÓN
# ==================================================

def ir_a(pagina):
    st.session_state.pagina = pagina


# ==================================================
# 3. FUNCIONES DE ANÁLISIS
# ==================================================

def obtener_variables(df):
    columnas_id = st.session_state.columnas_id

    numericas = [
        c for c in df.select_dtypes(include=np.number).columns
        if c not in columnas_id
    ]

    categoricas = [
        c for c in df.columns
        if c not in numericas and c not in columnas_id
    ]

    return numericas, categoricas


def detectar_atipicos(df, variables_numericas):
    limites = {}
    conteos = {}

    for col in variables_numericas:
        serie = df[col].dropna()

        if len(serie) == 0:
            limites[col] = (np.nan, np.nan)
            conteos[col] = 0
            continue

        q1 = serie.quantile(0.25)
        q3 = serie.quantile(0.75)
        iqr = q3 - q1

        inferior = q1 - 1.5 * iqr
        superior = q3 + 1.5 * iqr

        limites[col] = (inferior, superior)
        conteos[col] = int(
            ((serie < inferior) | (serie > superior)).sum()
        )

    return limites, conteos


def ejecutar_limpieza(df, numericas, categoricas, limites, metodo):
    resultado = df.copy()

    # Imputación de variables cuantitativas
    for col in numericas:
        if resultado[col].isna().any():
            if resultado[col].notna().any():
                resultado[col] = resultado[col].fillna(
                    resultado[col].median()
                )

    # Imputación de variables categóricas
    for col in categoricas:
        if resultado[col].isna().any():
            moda = resultado[col].mode(dropna=True)

            if not moda.empty:
                resultado[col] = resultado[col].fillna(moda.iloc[0])

    # Tratamiento de posibles valores atípicos
    if metodo == "Winsorización mediante IQR":
        for col in numericas:
            inferior, superior = limites[col]

            if pd.notna(inferior) and pd.notna(superior):
                resultado[col] = resultado[col].clip(
                    lower=inferior,
                    upper=superior
                )

    return resultado


# ==================================================
# 4. ENCABEZADO
# ==================================================

st.title("DataClean")
st.caption("Sistema de diagnóstico y limpieza de datos")

st.markdown("---")


# ==================================================
# 5. MENÚ DE NAVEGACIÓN
# ==================================================

st.subheader("Menú principal")

modulos = [
    ("Inicio", "Inicio"),
    ("Cargar datos", "Cargar datos"),
    ("Exploración", "Exploración"),
    ("Diagnóstico", "Diagnóstico"),
    ("Limpieza", "Limpieza"),
    ("Resultados", "Resultados"),
    ("Exportar", "Exportar")
]

# Primera fila de botones
filas = [
    modulos[:4],
    modulos[4:]
]

for fila in filas:
    columnas = st.columns(len(fila))

    for columna, (etiqueta, pagina) in zip(columnas, fila):
        with columna:
            st.button(
                etiqueta,
                key=f"btn_{pagina}",
                use_container_width=True,
                type=(
                    "primary"
                    if st.session_state.pagina == pagina
                    else "secondary"
                ),
                on_click=ir_a,
                args=(pagina,)
            )

st.markdown("---")


# ==================================================
# 6. MÓDULO: INICIO
# ==================================================

if st.session_state.pagina == "Inicio":

    st.header("Bienvenido a DataClean")

    st.write(
        "Plataforma para cargar, explorar, diagnosticar "
        "y limpiar bases de datos mediante Python."
    )

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Módulos disponibles", "6")

    with col2:
        st.metric("Formatos admitidos", "Excel / CSV")

    with col3:
        estado = (
            "Cargada"
            if st.session_state.df_original is not None
            else "Pendiente"
        )
        st.metric("Base de datos", estado)

    st.info(
        "Seleccione Cargar datos para comenzar "
        "o utilice los botones del menú superior."
    )


# ==================================================
# 7. MÓDULO: CARGAR DATOS
# ==================================================

elif st.session_state.pagina == "Cargar datos":

    st.header("Carga de bases de datos")

    archivo = st.file_uploader(
        "Seleccione un archivo Excel o CSV",
        type=["xlsx", "xls", "csv"],
        key="archivo_cargado"
    )

    if archivo is not None:

        try:
            if archivo.name.lower().endswith(".csv"):
                df = pd.read_csv(archivo)
            else:
                df = pd.read_excel(archivo)

            st.session_state.df_original = df.copy()
            st.session_state.df_limpio = None
            st.session_state.limpieza_realizada = False
            st.session_state.columnas_id = []

            st.success("Archivo cargado correctamente.")

        except Exception as e:
            st.error(f"Error al leer el archivo: {e}")

    if st.session_state.df_original is not None:

        df = st.session_state.df_original

        st.subheader("Vista preliminar")
        st.dataframe(df.head(15), use_container_width=True)

        col1, col2, col3 = st.columns(3)

        col1.metric("Filas", df.shape[0])
        col2.metric("Columnas", df.shape[1])
        col3.metric("Duplicados", int(df.duplicated().sum()))


# ==================================================
# 8. MÓDULO: EXPLORACIÓN
# ==================================================

elif st.session_state.pagina == "Exploración":

    st.header("Exploración de datos")

    if st.session_state.df_original is None:
        st.warning("Primero debe cargar una base de datos.")
    else:
        df = st.session_state.df_original

        st.subheader("Estructura de la base")

        estructura = pd.DataFrame({
            "Variable": df.columns,
            "Tipo de dato": df.dtypes.astype(str).values,
            "Valores no nulos": df.notna().sum().values,
            "Valores faltantes": df.isna().sum().values
        })

        st.dataframe(estructura, use_container_width=True)

        numericas, categoricas = obtener_variables(df)

        st.subheader("Estadística descriptiva")

        if numericas:
            st.dataframe(
                df[numericas].describe().T,
                use_container_width=True
            )
        else:
            st.info("No se identificaron variables cuantitativas.")

        st.subheader("Distribución de variables")

        if numericas:
            variable = st.selectbox(
                "Seleccione una variable cuantitativa:",
                numericas,
                key="exploracion_variable"
            )

            fig, ax = plt.subplots()
            ax.hist(df[variable].dropna(), bins=15)
            ax.set_title(f"Distribución de {variable}")
            ax.set_xlabel(variable)
            ax.set_ylabel("Frecuencia")
            st.pyplot(fig)
            plt.close(fig)

        if categoricas:
            variable_cat = st.selectbox(
                "Seleccione una variable categórica:",
                categoricas,
                key="exploracion_categoria"
            )

            frecuencias = df[variable_cat].value_counts(
                dropna=False
            )

            st.dataframe(
                frecuencias.rename("Frecuencia").to_frame(),
                use_container_width=True
            )


# ==================================================
# 9. MÓDULO: DIAGNÓSTICO
# ==================================================

elif st.session_state.pagina == "Diagnóstico":

    st.header("Diagnóstico de calidad de datos")

    if st.session_state.df_original is None:
        st.warning("Primero debe cargar una base de datos.")
    else:
        df = st.session_state.df_original

        st.subheader("Identificación de columnas identificadoras")

        columnas_id = st.multiselect(
            "Seleccione las columnas que son identificadores "
            "y que no deben tratarse como variables cuantitativas:",
            options=list(df.columns),
            default=st.session_state.columnas_id,
            key="seleccion_id"
        )

        st.session_state.columnas_id = columnas_id

        numericas, categoricas = obtener_variables(df)

        faltantes = df.isna().sum()
        total_faltantes = int(faltantes.sum())
        duplicados = int(df.duplicated().sum())

        limites, conteos = detectar_atipicos(df, numericas)
        total_atipicos = sum(conteos.values())

        col1, col2, col3 = st.columns(3)

        col1.metric("Valores faltantes", total_faltantes)
        col2.metric("Posibles atípicos", total_atipicos)
        col3.metric("Filas duplicadas", duplicados)

        st.subheader("Valores faltantes")

        tabla_faltantes = pd.DataFrame({
            "Variable": df.columns,
            "Cantidad": faltantes.values,
            "Porcentaje": (
                faltantes.values / len(df) * 100
                if len(df) > 0 else 0
            )
        })

        st.dataframe(
            tabla_faltantes,
            use_container_width=True
        )

        st.subheader("Posibles valores atípicos")

        tabla_atipicos = pd.DataFrame({
            "Variable": list(conteos.keys()),
            "Cantidad de posibles atípicos": list(conteos.values())
        })

        st.dataframe(
            tabla_atipicos,
            use_container_width=True
        )

        st.caption(
            "La detección se realiza mediante el criterio "
            "del rango intercuartílico (IQR)."
        )

        if total_faltantes == 0 and total_atipicos == 0:
            st.success(
                "No se detectaron valores faltantes ni posibles "
                "atípicos según el criterio utilizado."
            )


# ==================================================
# 10. MÓDULO: LIMPIEZA
# ==================================================

elif st.session_state.pagina == "Limpieza":

    st.header("Procesamiento y limpieza de datos")

    if st.session_state.df_original is None:
        st.warning("Primero debe cargar una base de datos.")
    else:
        df = st.session_state.df_original

        numericas, categoricas = obtener_variables(df)
        limites, conteos = detectar_atipicos(df, numericas)

        total_faltantes = int(df.isna().sum().sum())
        total_atipicos = sum(conteos.values())

        st.write("Resumen del diagnóstico:")

        col1, col2 = st.columns(2)
        col1.metric("Valores faltantes", total_faltantes)
        col2.metric("Posibles atípicos", total_atipicos)

        metodo = st.selectbox(
            "Seleccione el tratamiento de posibles atípicos:",
            [
                "Winsorización mediante IQR",
                "No modificar valores atípicos"
            ],
            key="metodo_atipicos"
        )

        st.info(
            "Los valores faltantes cuantitativos se imputarán "
            "con la mediana y los categóricos con la moda. "
            "Los identificadores seleccionados no se imputan."
        )

        if st.button(
            "Ejecutar limpieza",
            type="primary",
            use_container_width=True
        ):

            df_resultado = ejecutar_limpieza(
                df,
                numericas,
                categoricas,
                limites,
                metodo
            )

            st.session_state.df_limpio = df_resultado
            st.session_state.limpieza_realizada = True

            st.success("Proceso de limpieza finalizado.")

        if st.session_state.limpieza_realizada:
            st.success(
                "La base procesada está disponible "
                "en los módulos Resultados y Exportar."
            )


# ==================================================
# 11. MÓDULO: RESULTADOS
# ==================================================

elif st.session_state.pagina == "Resultados":

    st.header("Comparación de resultados")

    if not st.session_state.limpieza_realizada:
        st.warning(
            "Primero debe ejecutar el proceso de limpieza."
        )
    else:
        original = st.session_state.df_original
        limpio = st.session_state.df_limpio

        numericas, _ = obtener_variables(original)

        st.subheader("Comparación de valores faltantes")

        comparacion = pd.DataFrame({
            "Variable": original.columns,
            "Antes": original.isna().sum().values,
            "Después": limpio.isna().sum().values
        })

        st.dataframe(comparacion, use_container_width=True)

        if numericas:

            st.subheader("Comparación de estadísticos")

            filas = []

            for col in numericas:
                for momento, base in [
                    ("Antes", original),
                    ("Después", limpio)
                ]:
                    filas.append({
                        "Variable": col,
                        "Momento": momento,
                        "Media": base[col].mean(),
                        "Mediana": base[col].median(),
                        "Desviación estándar": base[col].std()
                    })

            st.dataframe(
                pd.DataFrame(filas),
                use_container_width=True
            )

            variable = st.selectbox(
                "Seleccione una variable para comparar:",
                numericas,
                key="resultado_variable"
            )

            fig, ax = plt.subplots()

            ax.boxplot(
                [
                    original[variable].dropna(),
                    limpio[variable].dropna()
                ],
                tick_labels=["Antes", "Después"]
            )

            ax.set_title(f"Comparación de {variable}")
            ax.set_ylabel(variable)

            st.pyplot(fig)
            plt.close(fig)

        col1, col2 = st.columns(2)

        col1.metric(
            "Filas originales",
            original.shape[0]
        )

        col2.metric(
            "Filas procesadas",
            limpio.shape[0]
        )


# ==================================================
# 12. MÓDULO: EXPORTAR
# ==================================================

elif st.session_state.pagina == "Exportar":

    st.header("Exportación de datos")

    if not st.session_state.limpieza_realizada:
        st.warning(
            "Primero debe ejecutar el proceso de limpieza."
        )
    else:
        df_limpio = st.session_state.df_limpio

        st.success("Base procesada lista para descargar.")

        st.dataframe(
            df_limpio.head(15),
            use_container_width=True
        )

        st.subheader("Descargar base de datos")

        col1, col2 = st.columns(2)

        with col1:
            salida = BytesIO()

            df_limpio.to_excel(
                salida,
                index=False,
                engine="openpyxl"
            )

            st.download_button(
                "Descargar Excel",
                data=salida.getvalue(),
                file_name="base_limpia.xlsx",
                mime=(
                    "application/vnd.openxmlformats-officedocument."
                    "spreadsheetml.sheet"
                ),
                use_container_width=True
            )

        with col2:
            datos_csv = df_limpio.to_csv(
                index=False
            ).encode("utf-8-sig")

            st.download_button(
                "Descargar CSV",
                data=datos_csv,
                file_name="base_limpia.csv",
                mime="text/csv",
                use_container_width=True
            )

        st.caption(
            "Los registros duplicados se reportan, "
            "pero no se eliminan automáticamente."
        )


# ==================================================
# 13. PIE DE PÁGINA
# ==================================================

st.markdown("---")

st.caption(
    "DataClean | Sistema de diagnóstico y limpieza de datos"
)
