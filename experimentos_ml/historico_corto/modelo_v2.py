# modelo_v2.py
import pandas as pd
import numpy as np
import lightgbm as lgb
from sklearn.metrics import mean_absolute_error

HORIZONTE = 7

df = pd.read_parquet("dataset_modelo_v1.parquet")
df = df.dropna(subset=["precio_g95", "brent_usd"]).sort_values(["ideess", "Fecha"]).copy()

clusters = pd.read_parquet("snapshot_clusters_v2.parquet")[["ideess", "cluster"]]
df = df.merge(clusters, on="ideess", how="left")
df["cluster"] = df["cluster"].fillna(-1)

# === Features (igual que antes) ===
for lag in [1, 7, 14, 30]:
    df[f"precio_lag_{lag}"] = df.groupby("ideess")["precio_g95"].shift(lag)

# Momentum propio: cuánto se ha movido la estación recientemente
df["delta_7_propio"] = df["precio_lag_1"] - df["precio_lag_7"]
df["delta_14_propio"] = df["precio_lag_1"] - df["precio_lag_14"]

brent_diario = df[["Fecha", "brent_usd"]].drop_duplicates().sort_values("Fecha")
brent_diario["brent_pct_7"] = brent_diario["brent_usd"].pct_change(7)
brent_diario["brent_pct_14"] = brent_diario["brent_usd"].pct_change(14)
brent_diario["brent_ma7"] = brent_diario["brent_usd"].rolling(7).mean()
brent_diario["brent_ma21"] = brent_diario["brent_usd"].rolling(21).mean()
brent_diario["brent_cruce_ma"] = brent_diario["brent_ma7"] - brent_diario["brent_ma21"]
df = df.merge(
    brent_diario[["Fecha", "brent_pct_7", "brent_pct_14", "brent_cruce_ma"]],
    on="Fecha", how="left"
)

cluster_medio = (
    df.groupby(["Fecha", "cluster"])["precio_g95"].mean()
    .reset_index().rename(columns={"precio_g95": "precio_medio_cluster"})
)
df = df.merge(cluster_medio, on=["Fecha", "cluster"], how="left")
# Delta del cluster respecto a su propio histórico (no el nivel absoluto)
cluster_medio_lag7 = (
    df.groupby(["Fecha", "cluster"])["precio_g95"].mean().reset_index()
    .rename(columns={"precio_g95": "precio_medio_cluster_actual"})
)

df["dia_semana"] = df["Fecha"].dt.dayofweek
df["mes"] = df["Fecha"].dt.month
df["rotulo"] = df["rotulo"].astype("category").cat.codes  # codificar marca

# === EXCLUIR cluster -1 (estaciones aisladas) del entrenamiento ===
df_validas = df[df["cluster"] != -1].copy()
print(f"Filas tras excluir aisladas: {len(df_validas)} (antes: {len(df)})")

# === TARGET: el DELTA, no el nivel ===
df_validas["precio_futuro"] = df_validas.groupby("ideess")["precio_g95"].shift(-HORIZONTE)
df_validas["target_delta"] = df_validas["precio_futuro"] - df_validas["precio_lag_1"]

features = [
    "delta_7_propio", "delta_14_propio",
    "brent_pct_7", "brent_pct_14", "brent_cruce_ma",
    "dia_semana", "mes", "cluster", "rotulo",
]
df_modelo = df_validas.dropna(subset=features + ["target_delta"]).copy()
print(f"Filas para entrenar: {len(df_modelo)}")

fecha_corte = df_modelo["Fecha"].quantile(0.85)
train = df_modelo[df_modelo["Fecha"] <= fecha_corte]
test = df_modelo[df_modelo["Fecha"] > fecha_corte]

X_train, y_train = train[features], train["target_delta"]
X_test, y_test = test[features], test["target_delta"]

modelos = {}
preds = {}
for q in [0.1, 0.5, 0.9]:
    m = lgb.LGBMRegressor(
        objective="quantile", alpha=q,
        n_estimators=300, learning_rate=0.05,
        max_depth=5, num_leaves=20, verbose=-1
    )
    m.fit(X_train, y_train)
    modelos[q] = m
    preds[q] = m.predict(X_test)

# === Reconstruir precio absoluto a partir del delta predicho ===
precio_real_test = test["precio_futuro"].values
precio_pred_p50 = test["precio_lag_1"].values + preds[0.5]

mae_delta = mean_absolute_error(y_test, preds[0.5])
mae_absoluto = mean_absolute_error(precio_real_test, precio_pred_p50)

print(f"\nMAE en el delta: {mae_delta:.4f} €")
print(f"MAE en precio absoluto reconstruido: {mae_absoluto:.4f} €")
print(f"(comparar con baseline naive: 0.0260 €)")

cobertura = (
    (precio_real_test >= test["precio_lag_1"].values + preds[0.1]) &
    (precio_real_test <= test["precio_lag_1"].values + preds[0.9])
).mean()
print(f"Cobertura intervalo p10-p90: {cobertura*100:.1f}%")

importancia = pd.Series(modelos[0.5].feature_importances_, index=features).sort_values(ascending=False)
print("\n--- Importancia de variables ---")
print(importancia)