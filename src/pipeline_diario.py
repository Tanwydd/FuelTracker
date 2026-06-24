# pipeline_diario.py
import pandas as pd
import json
import sys
from shapely.geometry import MultiPoint
sys.path.append(".")
from recomendador import recomendar_v2, calcular_tendencia_brent

df = pd.read_parquet("../data/processed/dataset_modelo_10anios.parquet")
snapshot = pd.read_parquet("../data/processed/snapshot_clusters_v2.parquet")
df_brent = df[["Fecha", "brent_usd"]].drop_duplicates().dropna()

fecha_actual = df["Fecha"].max()
fecha_min_semana = fecha_actual - pd.Timedelta(days=7)
ultima_semana = df[(df["Fecha"] > fecha_min_semana) & (df["Fecha"] <= fecha_actual)]

clusters_validos = snapshot[snapshot["cluster"] != -1]

# === 1. GeoJSON de estaciones (puntos) ===

# Estación más barata y más cara de cada cluster (para destacarlas en el mapa)
cheapest_ideess = set(
    clusters_validos.groupby("cluster")["precio_g95"].idxmin()
    .map(lambda i: int(clusters_validos.loc[i, "ideess"]))
)
expensive_ideess = set(
    clusters_validos.groupby("cluster")["precio_g95"].idxmax()
    .map(lambda i: int(clusters_validos.loc[i, "ideess"]))
)

features_estaciones = []
for _, row in clusters_validos.iterrows():
    ideess = row["ideess"]
    df_estacion = df[df["ideess"] == ideess]
    resultado = recomendar_v2(df_estacion, df_brent, snapshot, ideess, fecha_actual)

    hist = ultima_semana[ultima_semana["ideess"] == ideess].sort_values("Fecha")
    evolucion_g95 = hist["precio_g95"].dropna().round(3).tolist()
    evolucion_diesel = hist["precio_diesel"].dropna().round(3).tolist()

    detalle_geo = resultado.get("detalle_geografico")
    features_estaciones.append({
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [row["longitud"], row["latitud"]]},
        "properties": {
            "ideess": int(ideess),
            "rotulo": row.get("rotulo", ""),
            "municipio": row.get("Municipio", ""),
            "precio_g95": round(row["precio_g95"], 3),
            "precio_diesel": round(row["precio_diesel"], 3),
            "cluster": int(row["cluster"]),
            "recomendacion": resultado["recomendacion"],
            "razon": resultado.get("razon", resultado.get("detalle", "")),
            "percentil_cluster": detalle_geo["percentil_en_cluster"] if detalle_geo else None,
            "evolucion_g95": evolucion_g95,
            "evolucion_diesel": evolucion_diesel,
            "es_barata_cluster": int(ideess) in cheapest_ideess,
            "es_cara_cluster": int(ideess) in expensive_ideess,
        }
    })

with open("../docs/data/estaciones.geojson", "w", encoding="utf-8") as f:
    json.dump({"type": "FeatureCollection", "features": features_estaciones}, f, ensure_ascii=False)
print(f"OK {len(features_estaciones)} estaciones exportadas")

# === 2. GeoJSON de isobaras con bordes curvos (shapely buffer redondeado) ===
precio_medio_cluster = clusters_validos.groupby("cluster")["precio_g95"].mean()
vmin, vmax = precio_medio_cluster.min(), precio_medio_cluster.max()

def precio_a_color(precio):
    t = (precio - vmin) / (vmax - vmin) if vmax > vmin else 0.5
    if t < 0.5:
        r = int(44 + (253 - 44) * (t * 2))
        g = int(160 + (231 - 160) * (t * 2))
        b = int(44 + (37 - 44) * (t * 2))
    else:
        r = int(253 + (214 - 253) * ((t - 0.5) * 2))
        g = int(231 + (39 - 231) * ((t - 0.5) * 2))
        b = int(37 + (40 - 37) * ((t - 0.5) * 2))
    return f"#{r:02x}{g:02x}{b:02x}"

features_clusters = []
for cluster_id, grupo in clusters_validos.groupby("cluster"):
    if len(grupo) < 3:
        continue

    try:
        # Buffer redondeado: expande el convex hull con esquinas curvas
        geom = MultiPoint(list(zip(grupo["longitud"], grupo["latitud"])))
        hull_suave = geom.convex_hull.buffer(0.04, resolution=16, join_style=1)
        anillo = [[c[0], c[1]] for c in hull_suave.exterior.coords]
    except Exception:
        continue

    precio_medio = precio_medio_cluster[cluster_id]
    features_clusters.append({
        "type": "Feature",
        "geometry": {"type": "Polygon", "coordinates": [anillo]},
        "properties": {
            "cluster": int(cluster_id),
            "precio_medio_g95": round(precio_medio, 3),
            "n_estaciones": len(grupo),
            "color": precio_a_color(precio_medio),
        }
    })

with open("../docs/data/clusters.geojson", "w", encoding="utf-8") as f:
    json.dump({"type": "FeatureCollection", "features": features_clusters}, f, ensure_ascii=False)
print(f"OK {len(features_clusters)} isobaras de cluster exportadas")

# === 3. Metadatos ===
tendencia_global = calcular_tendencia_brent(df_brent, fecha_actual)
meta = {"fecha_actualizacion": str(fecha_actual.date()), "tendencia_brent": tendencia_global,
        "rango_precio_cluster": {"min": round(vmin, 3), "max": round(vmax, 3)}}
with open("../docs/data/meta.json", "w", encoding="utf-8") as f:
    json.dump(meta, f, ensure_ascii=False)
print("OK metadatos exportados")
