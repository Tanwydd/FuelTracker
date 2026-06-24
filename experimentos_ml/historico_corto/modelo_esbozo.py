# modelo_esbozo.py
import pandas as pd
import numpy as np
import lightgbm as lgb
from sklearn.metrics import mean_absolute_error

HORIZONTE = 7  # días vista

# === Cargar datos ===
df = pd.read_parquet("dataset_modelo_v1.parquet")
df = df.dropna(subset=["precio_g95", "brent_usd"]).sort_values(["ideess", "Fecha"]).copy()

# === Asignar cluster geográfico (del snapshot ya calculado) ===
clusters = pd.read_parquet("snapshot_clusters_v2.parquet")[["ideess", "cluster"]]
df = df.merge(clusters, on="ideess", how="left")
df["cluster"] = df["cluster"].fillna(-1)

# === Feature engineering ===
df = df.sort_values(["ideess", "Fecha"])

# Lags del propio precio
for lag in [1, 7, 14, 30]:
    df[f"precio_lag_{lag}"] = df.groupby("ideess")["precio_g95"].shift(lag)

# Tendencia de Brent (cambio % en distintas ventanas)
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

# Precio medio del cluster en cada fecha (excluyendo la propia estación)
cluster_medio = (
    df.groupby(["Fecha", "cluster"])["precio_g95"]
    .mean()
    .reset_index()
    .rename(columns={"precio_g95": "precio_medio_cluster"})
)
df = df.merge(cluster_medio, on=["Fecha", "cluster"], how="left")

# Estacionalidad
df["dia_semana"] = df["Fecha"].dt.dayofweek
df["mes"] = df["Fecha"].dt.month

# === Target: precio dentro de HORIZONTE días ===
df["target"] = df.groupby("ideess")["precio_g95"].shift(-HORIZONTE)

# === Dataset final de entrenamiento ===
features = [
    "precio_lag_1", "precio_lag_7", "precio_lag_14", "precio_lag_30",
    "brent_usd", "brent_pct_7", "brent_pct_14", "brent_cruce_ma",
    "precio_medio_cluster", "dia_semana", "mes", "cluster",
]
df_modelo = df.dropna(subset=features + ["target"]).copy()
print(f"Filas disponibles para entrenar: {len(df_modelo)}")

# === Split temporal (NO aleatorio, por fecha) ===
fecha_corte = df_modelo["Fecha"].quantile(0.85)
train = df_modelo[df_modelo["Fecha"] <= fecha_corte]
test = df_modelo[df_modelo["Fecha"] > fecha_corte]
print(f"Train: {len(train)} filas hasta {fecha_corte.date()}")
print(f"Test: {len(test)} filas después")

X_train, y_train = train[features], train["target"]
X_test, y_test = test[features], test["target"]

# === Modelo con quantile regression (p10, p50, p90) ===
modelos = {}
preds = {}
for q in [0.1, 0.5, 0.9]:
    m = lgb.LGBMRegressor(
        objective="quantile", alpha=q,
        n_estimators=300, learning_rate=0.05,
        max_depth=6, num_leaves=31, verbose=-1
    )
    m.fit(X_train, y_train)
    modelos[q] = m
    preds[q] = m.predict(X_test)

# === Evaluación ===
mae_p50 = mean_absolute_error(y_test, preds[0.5])
print(f"\nMAE (mediana, p50): {mae_p50:.4f} €")

cobertura = ((y_test >= preds[0.1]) & (y_test <= preds[0.9])).mean()
print(f"Cobertura del intervalo p10-p90: {cobertura*100:.1f}% (objetivo: ~80%)")

# === Importancia de features ===
print("\n--- Importancia de variables (modelo p50) ---")
importancia = pd.Series(modelos[0.5].feature_importances_, index=features).sort_values(ascending=False)
print(importancia)

# === Ejemplo real de predicción ===
ejemplo = test.iloc[[0]]
print(f"\n--- Ejemplo: estación {ejemplo['ideess'].values[0]} en {ejemplo['Fecha'].values[0]} ---")
print(f"Precio real a {HORIZONTE} días: {ejemplo['target'].values[0]:.3f}€")
print(f"Predicción p10: {modelos[0.1].predict(ejemplo[features])[0]:.3f}€")
print(f"Predicción p50: {modelos[0.5].predict(ejemplo[features])[0]:.3f}€")
print(f"Predicción p90: {modelos[0.9].predict(ejemplo[features])[0]:.3f}€")