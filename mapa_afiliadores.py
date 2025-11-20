import os
import math
import io
import pandas as pd
import streamlit as st
import folium
from folium.plugins import MarkerCluster
import streamlit.components.v1 as components

st.set_page_config(page_title="Prospectos", layout="wide")

def get_excel_path():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, "prospectos.xlsx")

@st.cache_data
def load_data(path):
    xls = pd.ExcelFile(path)
    afiliador = pd.read_excel(xls, "Prospectos_afiliador")
    franquicia = pd.read_excel(xls, "Prospectos_franquicia")
    return afiliador, franquicia

def preparar(df, estrato):
    df = df.copy()
    df = df.dropna(subset=["latitud", "longitud"])
    df["SCIAN"] = df["SCIAN"].astype(int)
    mapa_scian = {
        722511: "Restaurantes generales",
        722512: "Restaurantes generales",
        722513: "Restaurantes de antojitos",
        722514: "Pizzas, hamburguesas, hot dogs y pollos rostizados",
        722515: "Cafetería y fuente de sodas",
        722516: "Restaurantes de autoservicios",
        722517: "Pescados y mariscos",
        722518: "Tacos y tortas",
        722519: "Restaurantes generales"
    }
    df["Categoría"] = df["SCIAN"].map(mapa_scian).fillna("Otros")
    df["lat"] = df["latitud"]
    df["lon"] = df["longitud"]
    df["Estrato"] = estrato
    return df

def color_por_categoria(cat):
    colores = {
        "Restaurantes generales": "#e41a1c",
        "Pescados y mariscos": "#377eb8",
        "Tacos y tortas": "#4daf4a",
        "Cafetería y fuente de sodas": "#984ea3",
        "Restaurantes de autoservicios": "#008136",
        "Pizzas, hamburguesas, hot dogs y pollos rostizados": "#ff7f00",
        "Restaurantes de antojitos": "#f781bf",
        "Otros": "#999999"
    }
    return colores.get(cat, "#999999")

def descargar_excel(df):
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Prospectos")
    buffer.seek(0)
    return buffer

excel_path = get_excel_path()
afiliador_raw, franquicia_raw = load_data(excel_path)
afiliador = preparar(afiliador_raw, "Afiliador")
franquicia = preparar(franquicia_raw, "Franquicia")

with st.sidebar:
    st.title("Prospectos")
    estrato = st.radio("Seleccionar estrato", ["Afiliador", "Franquicia"])
    if estrato == "Afiliador":
        df_base = afiliador
    else:
        df_base = franquicia
    st.subheader("Filtrar referencia")
    cps = ["Todos"] + sorted(df_base["Código postal"].dropna().unique())
    categorias_sidebar = ["Todas"] + sorted(df_base["Categoría"].dropna().unique())
    cp_sel = st.selectbox("Código Postal", cps)
    cat_sel = st.selectbox("Categoría", categorias_sidebar)

df = df_base.copy()
if cp_sel != "Todos":
    df = df[df["Código postal"] == cp_sel]
if cat_sel != "Todas":
    df = df[df["Categoría"] == cat_sel]

st.subheader("Mapa")

if not df.empty:
    lat_centro = df["lat"].mean()
    lon_centro = df["lon"].mean()
else:
    lat_centro = df_base["lat"].mean()
    lon_centro = df_base["lon"].mean()

m = folium.Map(location=[lat_centro, lon_centro], zoom_start=12, tiles="CartoDB positron")

cluster = MarkerCluster().add_to(m)

for _, row in df.iterrows():
    color = color_por_categoria(row["Categoría"])
    folium.CircleMarker(
        location=[row["lat"], row["lon"]],
        radius=4,
        color=color,
        fill=True,
        fill_color=color,
        fill_opacity=0.8,
        tooltip=row["Nombre establecimiento"],
        popup=f"{row['Nombre establecimiento']}<br>Código postal: {row['Código postal']}<br>SCIAN: {row['SCIAN']}<br>{row['Categoría']}",
    ).add_to(cluster)

map_html = m._repr_html_()
components.html(map_html, height=600)

categorias_orden = [
    "Restaurantes generales",
    "Pescados y mariscos",
    "Tacos y tortas",
    "Cafetería y fuente de sodas",
    "Restaurantes de autoservicios",
    "Pizzas, hamburguesas, hot dogs y pollos rostizados",
    "Restaurantes de antojitos"
]

cols = st.columns(len(categorias_orden))

for i, cat in enumerate(categorias_orden):
    if cat in df_base["Categoría"].unique():
        color = color_por_categoria(cat)
        cols[i].markdown(f"<span style='font-size:28px;color:{color};'>●</span> {cat}", unsafe_allow_html=True)

st.subheader("Establecimientos")

cols_top = st.columns(3)
with cols_top[0]:
    st.download_button(
        "Descargar Excel",
        data=descargar_excel(df[["Nombre establecimiento", "Código postal", "latitud", "longitud", "SCIAN", "Categoría"]]),
        file_name=f"prospectos_{estrato.lower()}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
with cols_top[1]:
    st.download_button(
        "Descargar CSV",
        data=df[["Nombre establecimiento", "Código postal", "latitud", "longitud", "SCIAN", "Categoría"]].to_csv(index=False).encode("utf-8"),
        file_name=f"prospectos_{estrato.lower()}.csv",
        mime="text/csv"
    )

page_size = cols_top[2].selectbox("Mostrar por página", [20, 50, 100], index=0)

total = len(df)
paginas = max(1, math.ceil(total / page_size))
pagina = st.number_input("Página", min_value=1, max_value=paginas, value=1, step=1)

inicio = (pagina - 1) * page_size
fin = inicio + page_size

df_tabla = df[["Nombre establecimiento", "Código postal", "latitud", "longitud"]].reset_index(drop=True)

if total == 0:
    st.write("Sin registros para los filtros seleccionados")
else:
    st.write(f"Página {pagina} de {paginas} — mostrando registros {inicio + 1} a {min(fin, total)} de {total}")
    st.dataframe(df_tabla.iloc[inicio:fin], use_container_width=True, hide_index=True)
