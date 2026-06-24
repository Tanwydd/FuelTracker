# clustering_diesel_comparativa.py
import pandas as pd
import numpy as np
from sklearn.cluster import DBSCAN

df = pd.read_parquet("dataset_modelo_v1.parquet")
ultima_fecha = df["Fecha"].max()
snapshot = df[df["Fecha"] == ultima_fecha].dropna(
    subset=["precio_g95", "precio_diesel", "latitud", "longitud"]
).copy()

coords = np.radians(snapshot[["latitud", "longitud"]].values)
kms_per_radian = 6371.0088
epsilon = 5 / kms_per_radian

db = DBSCAN(eps=epsilon, min_samples=3, metric="haversine")
snapshot["cluster"] = db.fit_predict(coords)

resumen = (
    snapshot[snapshot["cluster"] != -1]
    .groupby("cluster")
    .agg(
        n_estaciones=("ideess", "count"),
        precio_medio_g95=("precio_g95", "mean"),
        precio_medio_diesel=("precio_diesel", "mean"),
        municipios=("Municipio", lambda x: ", ".join(x.unique()[:3])),
    )
)

print("--- TOP 10 zonas MÁS BARATAS en DIÉSEL ---")
print(resumen.sort_values("precio_medio_diesel").head(10).to_string())

print("\n--- TOP 10 zonas MÁS CARAS en DIÉSEL ---")
print(resumen.sort_values("precio_medio_diesel").tail(10).to_string())

# --- ¿Las zonas baratas en G95 son también baratas en Diésel? ---
resumen["rank_g95"] = resumen["precio_medio_g95"].rank()
resumen["rank_diesel"] = resumen["precio_medio_diesel"].rank()
correlacion = resumen["rank_g95"].corr(resumen["rank_diesel"])
print(f"\nCorrelación de ranking entre zonas (G95 vs Diésel): {correlacion:.3f}")

# --- Spread global de cada combustible ---
print(f"\nSpread G95: {snapshot['precio_g95'].max() - snapshot['precio_g95'].min():.3f}€")
print(f"Spread Diésel: {snapshot['precio_diesel'].max() - snapshot['precio_diesel'].min():.3f}€")

# --- Diferencia G95-Diésel por estación (el margen del operador) ---
snapshot["diff_g95_diesel"] = snapshot["precio_g95"] - snapshot["precio_diesel"]
print(f"\nDiferencia media G95-Diésel: {snapshot['diff_g95_diesel'].mean():.3f}€")
print(f"Rango de esa diferencia: {snapshot['diff_g95_diesel'].min():.3f} a {snapshot['diff_g95_diesel'].max():.3f}€")

snapshot.to_parquet("snapshot_clusters_diesel.parquet", index=False)