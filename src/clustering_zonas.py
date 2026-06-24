# clustering_zonas.py
import pandas as pd
import numpy as np
from sklearn.cluster import DBSCAN
import folium

df = pd.read_parquet("../data/processed/dataset_modelo_10anios.parquet")
ultima_fecha = df["Fecha"].max()
snapshot = df[df["Fecha"] == ultima_fecha].dropna(subset=["precio_g95", "latitud", "longitud"]).copy()

coords = np.radians(snapshot[["latitud", "longitud"]].values)
kms_per_radian = 6371.0088
epsilon = 5 / kms_per_radian

# --- Comparativa min_samples=4 vs 3 ---
for min_s in [4, 3]:
    db = DBSCAN(eps=epsilon, min_samples=min_s, metric="haversine")
    labels = db.fit_predict(coords)
    n_clusters = len(set(labels)) - (1 if -1 in labels else 0)
    n_aisladas = (labels == -1).sum()
    print(f"min_samples={min_s}: {n_clusters} clusters, {n_aisladas} aisladas ({n_aisladas/len(snapshot)*100:.1f}%)")

# --- Nos quedamos con min_samples=3 para el resto del análisis ---
db = DBSCAN(eps=epsilon, min_samples=3, metric="haversine")
snapshot["cluster"] = db.fit_predict(coords)

n_clusters = len(set(snapshot["cluster"])) - (1 if -1 in snapshot["cluster"].values else 0)
print(f"\nUsando min_samples=3 → {n_clusters} clusters, {(snapshot['cluster']==-1).sum()} aisladas")

resumen_clusters = (
    snapshot[snapshot["cluster"] != -1]
    .groupby("cluster")
    .agg(
        n_estaciones=("ideess", "count"),
        precio_medio_g95=("precio_g95", "mean"),
        precio_min_g95=("precio_g95", "min"),
        lat_centro=("latitud", "mean"),
        lon_centro=("longitud", "mean"),
        municipios=("Municipio", lambda x: ", ".join(x.unique()[:3])),
    )
    .sort_values("precio_medio_g95")
)

print("\n--- TOP 10 zonas más baratas ---")
print(resumen_clusters.head(10).to_string())

print("\n--- TOP 10 zonas más caras ---")
print(resumen_clusters.tail(10).to_string())

snapshot["percentil_en_cluster"] = snapshot.groupby("cluster")["precio_g95"].rank(pct=True)
snapshot.to_parquet("../data/processed/snapshot_clusters_v2.parquet", index=False)
print("\n✓ Guardado snapshot_clusters_v2.parquet")