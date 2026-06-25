# pipeline_diario.py
import pandas as pd
import json
import sys
import numpy as np
from shapely.geometry import MultiPoint, LineString
from scipy.interpolate import griddata
from sklearn.metrics.pairwise import haversine_distances
from skimage import measure
sys.path.append(".")
from recomendador import recomendar_v2, calcular_tendencia_brent

df = pd.read_parquet("../data/processed/dataset_modelo_10anios.parquet")
snapshot_raw = pd.read_parquet("../data/processed/snapshot_clusters_v2.parquet")
df_brent = df[["Fecha", "brent_usd"]].drop_duplicates().dropna()

fecha_actual = df["Fecha"].max()
fecha_min_semana = fecha_actual - pd.Timedelta(days=7)
ultima_semana = df[(df["Fecha"] > fecha_min_semana) & (df["Fecha"] <= fecha_actual)]

# Estaciones base con datos válidos de diesel y coordenadas
estaciones_base = snapshot_raw.dropna(
    subset=["precio_diesel", "precio_g95", "latitud", "longitud"]
).copy()

# === Clustering greedy centrado en las más baratas de diesel ===
# Ordena por diesel ascendente: la más barata actúa como ancla de su cluster.
# Dentro de un radio de 7 km, todas las estaciones sin asignar se suman al cluster.
# Esto evita que una ciudad entera caiga en un solo cluster: cada barrio barato
# genera su propio núcleo.

def clustering_centrado_baratas(df_est, radio_km=7, min_estaciones=3):
    df_est = df_est.copy().reset_index(drop=True)
    coords_rad = np.radians(df_est[["latitud", "longitud"]].values)
    asignado = np.full(len(df_est), -1, dtype=int)
    cluster_id = 0
    R = 6371.0

    for _, seed in df_est.sort_values("precio_diesel").iterrows():
        idx = df_est.index[df_est["ideess"] == seed["ideess"]]
        if len(idx) == 0 or asignado[idx[0]] != -1:
            continue
        seed_coord = np.radians([[seed["latitud"], seed["longitud"]]])
        dists = haversine_distances(coords_rad, seed_coord).flatten() * R
        mask = (dists <= radio_km) & (asignado == -1)
        if mask.sum() >= min_estaciones:
            asignado[mask] = cluster_id
            cluster_id += 1

    df_est["cluster"] = asignado
    return df_est

estaciones = clustering_centrado_baratas(estaciones_base)
clusters_validos = estaciones[estaciones["cluster"] != -1].copy()
print(f"Clusters generados: {clusters_validos['cluster'].nunique()} "
      f"sobre {len(clusters_validos)} estaciones")

# === Rango de precio para color mapping (diesel, percentiles 5-95 para no saturar) ===
vmin = float(estaciones["precio_diesel"].quantile(0.05))
vmax = float(estaciones["precio_diesel"].quantile(0.95))

def precio_a_color(precio):
    t = max(0.0, min(1.0, (precio - vmin) / (vmax - vmin))) if vmax > vmin else 0.5
    if t < 0.5:
        r = int(44  + (253 - 44)  * t * 2)
        g = int(160 + (231 - 160) * t * 2)
        b = int(44  + (37  - 44)  * t * 2)
    else:
        s = (t - 0.5) * 2
        r = int(253 + (214 - 253) * s)
        g = int(231 + (39  - 231) * s)
        b = int(37  + (40  - 37)  * s)
    return f"#{r:02x}{g:02x}{b:02x}"

# === 1. GeoJSON de estaciones ===
precio_medio_cluster = clusters_validos.groupby("cluster")["precio_diesel"].mean()

cheapest_ideess = set(
    clusters_validos.groupby("cluster")["precio_diesel"]
    .idxmin().map(lambda i: int(clusters_validos.loc[i, "ideess"]))
)
expensive_ideess = set(
    clusters_validos.groupby("cluster")["precio_diesel"]
    .idxmax().map(lambda i: int(clusters_validos.loc[i, "ideess"]))
)

features_estaciones = []
for _, row in clusters_validos.iterrows():
    ideess = row["ideess"]
    df_estacion = df[df["ideess"] == ideess]
    resultado = recomendar_v2(df_estacion, df_brent, estaciones, ideess, fecha_actual)

    hist = ultima_semana[ultima_semana["ideess"] == ideess].sort_values("Fecha")
    evolucion_g95    = hist["precio_g95"].dropna().round(3).tolist()
    evolucion_diesel = hist["precio_diesel"].dropna().round(3).tolist()

    detalle_geo = resultado.get("detalle_geografico")
    features_estaciones.append({
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [row["longitud"], row["latitud"]]},
        "properties": {
            "ideess":            int(ideess),
            "rotulo":            row.get("rotulo", ""),
            "municipio":         row.get("Municipio", ""),
            "precio_g95":        round(float(row["precio_g95"]),    3),
            "precio_diesel":     round(float(row["precio_diesel"]), 3),
            "cluster":           int(row["cluster"]),
            "recomendacion":     resultado["recomendacion"],
            "razon":             resultado.get("razon", resultado.get("detalle", "")),
            "percentil_cluster": detalle_geo["percentil_en_cluster"] if detalle_geo else None,
            "evolucion_g95":     evolucion_g95,
            "evolucion_diesel":  evolucion_diesel,
            "es_barata_cluster": int(ideess) in cheapest_ideess,
            "es_cara_cluster":   int(ideess) in expensive_ideess,
            "color":             precio_a_color(row["precio_diesel"]),
        }
    })

with open("../docs/data/estaciones.geojson", "w", encoding="utf-8") as f:
    json.dump({"type": "FeatureCollection", "features": features_estaciones}, f, ensure_ascii=False)
print(f"OK {len(features_estaciones)} estaciones exportadas")

# === 2. GeoJSON de zonas (envolventes redondeadas) ===
features_clusters = []
for cluster_id, grupo in clusters_validos.groupby("cluster"):
    if len(grupo) < 3:
        continue
    try:
        geom = MultiPoint(list(zip(grupo["longitud"], grupo["latitud"])))
        hull_suave = geom.convex_hull.buffer(0.04, resolution=16, join_style=1)
        anillo = [[round(c[0], 5), round(c[1], 5)] for c in hull_suave.exterior.coords]
    except Exception:
        continue

    precio_medio = precio_medio_cluster[cluster_id]
    features_clusters.append({
        "type": "Feature",
        "geometry": {"type": "Polygon", "coordinates": [anillo]},
        "properties": {
            "cluster":            int(cluster_id),
            "precio_medio_diesel": round(float(precio_medio), 3),
            "n_estaciones":       len(grupo),
            "color":              precio_a_color(precio_medio),
        }
    })

with open("../docs/data/clusters.geojson", "w", encoding="utf-8") as f:
    json.dump({"type": "FeatureCollection", "features": features_clusters}, f, ensure_ascii=False)
print(f"OK {len(features_clusters)} zonas exportadas")

# === 3. Isobaras de precio diesel (líneas de contorno interpoladas) ===
LAT_MIN, LAT_MAX = 35.9, 38.8
LON_MIN, LON_MAX = -7.6, -1.6
GRID_RES = 220

lon_g, lat_g = np.meshgrid(
    np.linspace(LON_MIN, LON_MAX, GRID_RES),
    np.linspace(LAT_MIN, LAT_MAX, GRID_RES)
)

puntos_xy      = estaciones[["longitud", "latitud"]].values
precios_diesel = estaciones["precio_diesel"].values

price_grid    = griddata(puntos_xy, precios_diesel, (lon_g, lat_g), method="linear")
price_grid_nn = griddata(puntos_xy, precios_diesel, (lon_g, lat_g), method="nearest")
price_grid    = np.where(np.isnan(price_grid), price_grid_nn, price_grid)

niveles_iso = np.percentile(precios_diesel, [20, 35, 50, 65, 80])

features_isobaras = []
for nivel in niveles_iso:
    contornos = measure.find_contours(price_grid, nivel)
    for contorno in contornos:
        lons = LON_MIN + contorno[:, 1] / (GRID_RES - 1) * (LON_MAX - LON_MIN)
        lats = LAT_MIN + contorno[:, 0] / (GRID_RES - 1) * (LAT_MAX - LAT_MIN)
        coords_raw = list(zip(lons.tolist(), lats.tolist()))
        if len(coords_raw) < 6:
            continue
        # Simplificar con shapely para reducir tamaño de archivo (~800m tolerancia)
        line = LineString(coords_raw).simplify(0.008)
        coords = [[round(c[0], 4), round(c[1], 4)] for c in line.coords]
        if len(coords) >= 4:
            features_isobaras.append({
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": coords},
                "properties": {
                    "nivel_precio": round(float(nivel), 3),
                    "color":        precio_a_color(nivel),
                }
            })

with open("../docs/data/isobaras.geojson", "w", encoding="utf-8") as f:
    json.dump({"type": "FeatureCollection", "features": features_isobaras}, f, ensure_ascii=False)
print(f"OK {len(features_isobaras)} segmentos de isobara exportados")

# === 4. Metadatos ===
tendencia_global = calcular_tendencia_brent(df_brent, fecha_actual)
meta = {
    "fecha_actualizacion":  str(fecha_actual.date()),
    "tendencia_brent":      tendencia_global,
    "rango_precio_diesel":  {"min": round(vmin, 3), "max": round(vmax, 3)},
    "n_clusters":           int(clusters_validos["cluster"].nunique()),
}
with open("../docs/data/meta.json", "w", encoding="utf-8") as f:
    json.dump(meta, f, ensure_ascii=False)
print("OK metadatos exportados")
