# test_recomendador.py
import pandas as pd
from recomendador import recomendar_v2
import json

df = pd.read_parquet("../data/processed/dataset_modelo_10anios.parquet")
df_brent = df[["Fecha", "brent_usd"]].drop_duplicates().dropna()
df_snapshot = pd.read_parquet("../data/processed/snapshot_clusters_v2.parquet")

fecha_test = df["Fecha"].max()

# Elegir una estación que SÍ tenga cluster válido
ideess_con_cluster = df_snapshot[df_snapshot["cluster"] != -1]["ideess"].iloc[0]

df_estacion = df[df["ideess"] == ideess_con_cluster]

resultado = recomendar_v2(df_estacion, df_brent, df_snapshot, ideess_con_cluster, fecha_test)
print(json.dumps(resultado, indent=2, default=str, ensure_ascii=False))

# Probemos también con 3-4 estaciones distintas para ver variedad de recomendaciones
print("\n\n--- Muestra de varias estaciones ---")
muestra = df_snapshot[df_snapshot["cluster"] != -1]["ideess"].sample(5, random_state=42)
for ideess in muestra:
    df_est = df[df["ideess"] == ideess]
    res = recomendar_v2(df_est, df_brent, df_snapshot, ideess, fecha_test)
    print(f"\nIDEESS {ideess}: {res['recomendacion']} — {res['razon'][:80]}...")