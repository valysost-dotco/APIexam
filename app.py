import streamlit as st
import requests
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(
    page_title="Análisis de Rendimiento Futbolístico | Football-Data API",
    layout="wide"
)

# --- PALETA OFICIAL DEL CURSO ---
GRIS_CONTEXTO = "#B9C3D1"
AZUL_DESTAQUE = "#1C4C9A"
PALETA_CATEGORIAS = ["#1C4C9A", "#E69F00", "#56B4E9", "#009E73", "#0072B2"]

# --- VALIDACIÓN SEGURA DEL TOKEN ---
try:
    TOKEN = st.secrets["mi_token"]
    if not TOKEN or TOKEN == "AQUI_VA_TU_TOKEN":
        st.error("Falta configurar un token válido en Secrets (`mi_token`). Revisa la configuración de la plataforma o tu archivo `.streamlit/secrets.toml`.")
        st.stop()
except Exception:
    st.error("No se encontró la clave `mi_token` en `st.secrets`. Configúrala antes de continuar.")
    st.stop()

# --- CONSULTA CON CACHÉ A LA API ---
@st.cache_data(ttl=3600)
def obtener_datos_partidos(token):
    headers = {"X-Auth-Token": token}
    # Consultamos partidos finalizados de las principales ligas europeas (PL, PD, SA, BL1, FL1)
    url = "https://api.football-data.org/v4/matches?competitions=PL,PD,SA,BL1,FL1&status=FINISHED"
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 403:
            return None, "Token inválido o sin permisos para estas competiciones (Error 403)."
        if resp.status_code == 429:
            return None, "Se alcanzó el límite de peticiones por minuto de la API (Error 429). Espera un momento."
        if resp.status_code != 200:
            return None, f"La API respondió con un error inesperado (Código {resp.status_code})."
        
        data = resp.json().get("matches", [])
        if not data:
            return None, "La API no devolvió partidos registrados."

        registros = []
        for m in data:
            score = m.get("score", {}).get("fullTime", {})
            goles_local = score.get("home")
            goles_visita = score.get("away")
            if goles_local is not None and goles_visita is not None:
                registros.append({
                    "fecha": pd.to_datetime(m["utcDate"]).date(),
                    "liga": m["competition"]["name"],
                    "jornada": m.get("matchday", 0),
                    "local": m["homeTeam"]["shortName"] or m["homeTeam"]["name"],
                    "visitante": m["awayTeam"]["shortName"] or m["awayTeam"]["name"],
                    "goles_local": int(goles_local),
                    "goles_visitante": int(goles_visita),
                    "goles_totales": int(goles_local) + int(goles_visita)
                })
        df = pd.DataFrame(registros)
        return df, None
    except requests.exceptions.RequestException as e:
        return None, f"Error de conexión con la API: {e}"

# --- CARGA DE DATOS ---
st.title("Monitor de Producción Ofensiva en Ligas Europeas")
st.caption("Fuente: Football-Data.org API v4 | Datos actualizados mediante caché")

df_raw, error_api = obtener_datos_partidos(TOKEN)

if error_api:
    st.warning(f"No se pudieron cargar los datos: {error_api}")
    st.stop()

if df_raw is None or df_raw.empty:
    st.info("No hay registros disponibles tras limpiar los datos de la API.")
    st.stop()

# --- CONTROLES EN LA BARRA LATERAL (MÍNIMO DOS FUNCIONALES) ---
st.sidebar.header("Filtros de Análisis")

ligas_disponibles = sorted(df_raw["liga"].unique())
ligas_seleccionadas = st.sidebar.multiselect(
    "Selecciona una o más ligas:",
    options=ligas_disponibles,
    default=ligas_disponibles
)

fecha_min = df_raw["fecha"].min()
fecha_max = df_raw["fecha"].max()
rango_fechas = st.sidebar.date_input(
    "Rango de fechas de partidos:",
    value=(fecha_min, fecha_max),
    min_value=fecha_min,
    max_value=fecha_max
)

# Validar selección de filtros
if not ligas_seleccionadas:
    st.warning("Selecciona al menos una liga en la barra lateral para visualizar los datos.")
    st.stop()

if isinstance(rango_fechas, tuple) and len(rango_fechas) == 2:
    f_inicio, f_fin = rango_fechas
else:
    f_inicio, f_fin = fecha_min, fecha_max

df_filtrado = df_raw[
    (df_raw["liga"].isin(ligas_seleccionadas)) &
    (df_raw["fecha"] >= f_inicio) &
    (df_raw["fecha"] <= f_fin)
]

if df_filtrado.empty:
    st.warning("No existen partidos registrados para la combinación de ligas y fechas seleccionada.")
    st.stop()

# --- INDICADORES ARRIBA (3 TARJETAS ST.METRIC) ---
col_m1, col_m2, col_m3 = st.columns(3)
total_partidos = len(df_filtrado)
promedio_goles = df_filtrado["goles_totales"].mean()
pct_local = (df_filtrado["goles_local"].sum() / max(df_filtrado["goles_totales"].sum(), 1)) * 100

col_m1.metric("Partidos Analizados", f"{total_partidos:,}")
col_m2.metric("Promedio de Goles por Partido", f"{promedio_goles:.2f} goles")
col_m3.metric("Proporción de Goles Locales", f"{pct_local:.1f} %")

st.divider()

# --- CUADRÍCULA DE 4 GRÁFICAS (4 TIPOS DE PREGUNTA) ---
fila1_col1, fila1_col2 = st.columns(2)
fila2_col1, fila2_col2 = st.columns(2)

# GRÁFICA 1: EVOLUCIÓN (¿Cómo cambió esto con el tiempo?)
with fila1_col1:
    evolucion = df_filtrado.groupby("fecha")["goles_totales"].mean().reset_index()
    fig1, ax1 = plt.subplots(figsize=(6, 4))
    ax1.plot(evolucion["fecha"], evolucion["goles_totales"], color=AZUL_DESTAQUE, linewidth=2, marker="o", markersize=4)
    ax1.axhline(promedio_goles, color=GRIS_CONTEXTO, linestyle="--", linewidth=1.5, label=f"Media global ({promedio_goles:.2f})")
    ax1.set_title("El promedio de goles fluctúa por fecha alrededor de la media", fontsize=11, fontweight="bold", loc="left")
    ax1.set_xlabel("Fecha del encuentro (YYYY-MM-DD)")
    ax1.set_ylabel("Promedio de goles (goles / partido)")
    ax1.legend(frameon=False)
    plt.xticks(rotation=30)
    sns.despine(ax=ax1)
    plt.tight_layout()
    st.pyplot(fig1)

# GRÁFICA 2: COMPARACIÓN (¿Qué grupo tiene más? ¿Cuál se comporta distinto?)
with fila1_col2:
    comp_ligas = df_filtrado.groupby("liga")["goles_totales"].mean().sort_values(ascending=True)
    fig2, ax2 = plt.subplots(figsize=(6, 4))
    colores_barras = [AZUL_DESTAQUE if val == comp_ligas.max() else GRIS_CONTEXTO for val in comp_ligas.values]
    ax2.barh(comp_ligas.index, comp_ligas.values, color=colores_barras)
    ax2.set_title("La liga líder supera al resto en promedio anotador por partido", fontsize=11, fontweight="bold", loc="left")
    ax2.set_xlabel("Promedio de goles por partido (goles)")
    ax2.set_ylabel("Competición")
    for idx, val in enumerate(comp_ligas.values):
        ax2.text(val + 0.05, idx, f"{val:.2f}", va="center", fontsize=9)
    sns.despine(ax=ax2)
    plt.tight_layout()
    st.pyplot(fig2)

# GRÁFICA 3: DISTRIBUCIÓN (¿Cómo se reparten los valores? ¿Hay casos extremos?)
with fila2_col1:
    fig3, ax3 = plt.subplots(figsize=(6, 4))
    conteo_goles = df_filtrado["goles_totales"].value_counts().sort_index()
    colores_dist = [AZUL_DESTAQUE if g in [2, 3] else GRIS_CONTEXTO for g in conteo_goles.index]
    ax3.bar(conteo_goles.index.astype(str), conteo_goles.values, color=colores_dist)
    ax3.set_title("La mayoría de los encuentros concentran entre 2 y 3 goles totales", fontsize=11, fontweight="bold", loc="left")
    ax3.set_xlabel("Goles totales en el partido (goles)")
    ax3.set_ylabel("Frecuencia (número de partidos)")
    sns.despine(ax=ax3)
    plt.tight_layout()
    st.pyplot(fig3)

# GRÁFICA 4: RELACIÓN (¿Estas dos variables se mueven juntas?)
with fila2_col2:
    fig4, ax4 = plt.subplots(figsize=(6, 4))
    for i, liga in enumerate(ligas_seleccionadas[:5]):
        sub = df_filtrado[df_filtrado["liga"] == liga]
        ax4.scatter(
            sub["goles_local"],
            sub["goles_visitante"],
            label=liga,
            color=PALETA_CATEGORIAS[i % len(PALETA_CATEGORIAS)],
            alpha=0.7,
            s=45
        )
    ax4.set_title("Los goles de local y visitante mantienen dispersión independiente", fontsize=11, fontweight="bold", loc="left")
    ax4.set_xlabel("Goles equipo local (goles)")
    ax4.set_ylabel("Goles equipo visitante (goles)")
    if len(ligas_seleccionadas) > 1:
        ax4.legend(title="Liga", frameon=False, fontsize=8)
    sns.despine(ax=ax4)
    plt.tight_layout()
    st.pyplot(fig4)
