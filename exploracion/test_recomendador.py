# test_recomendador.py
import pandas as pd
from recomendador import recomendar

df = pd.read_parquet("dataset_modelo_10anios.parquet")
df_brent = df[["Fecha", "brent_usd"]].drop_duplicates().dropna()
df_snapshot = pd.read_parquet("snapshot_clusters_v2.parquet")

fecha_test = df["Fecha"].max()
ideess_ejemplo = df["ideess"].iloc[0]

df_estacion = df[df["ideess"] == ideess_ejemplo]

resultado = recomendar(df_estacion, df_brent, df_snapshot, ideess_ejemplo, fecha_test)

import json
print(json.dumps(resultado, indent=2, default=str, ensure_ascii=False))