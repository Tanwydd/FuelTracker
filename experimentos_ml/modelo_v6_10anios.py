# modelo_v6_10anios.py
import pandas as pd
import numpy as np
import lightgbm as lgb
from sklearn.metrics import mean_absolute_error

HORIZONTE = 14

df = pd.read_parquet("dataset_modelo_10anios.parquet")
df = df.dropna(subset=["precio_g95", "brent_usd"]).sort_values(["ideess", "Fecha"]).copy()

clusters = pd.read_parquet("snapshot_clusters_v2.parquet")[["ideess", "cluster"]]
df = df.merge(clusters, on="ideess", how="left")
df["cluster"] = df["cluster"].fillna(-1)

for lag in [1, 7, 14, 30]:
    df[f"precio_lag_{lag}"] = df.groupby("ideess")["precio_g95"].shift(lag)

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

# Con 10 años, "mes" ya debería tener sentido real - lo reincorporamos
df["mes"] = df["Fecha"].dt.month
df["anio"] = df["Fecha"].dt.year  # nuevo: por si hay tendencia estructural a largo plazo
df["rotulo"] = df["rotulo"].astype("category")

df_validas = df[df["cluster"] != -1].copy()
df_validas["cluster"] = df_validas["cluster"].astype("category")

df_validas["precio_futuro"] = df_validas.groupby("ideess")["precio_g95"].shift(-HORIZONTE)
df_validas["target_delta"] = df_validas["precio_futuro"] - df_validas["precio_lag_1"]

features = [
    "delta_7_propio", "delta_14_propio",
    "brent_pct_7", "brent_pct_14", "brent_cruce_ma",
    "mes", "cluster", "rotulo",
]
df_modelo = df_validas.dropna(subset=features + ["target_delta"]).copy()
print(f"Filas para entrenar: {len(df_modelo)}")

# Split temporal: ahora con 10+ años, dejamos el último año completo como test
fecha_corte = df_modelo["Fecha"].quantile(0.85)
train = df_modelo[df_modelo["Fecha"] <= fecha_corte]
test = df_modelo[df_modelo["Fecha"] > fecha_corte]
print(f"Train hasta: {fecha_corte.date()} | Train: {len(train)} | Test: {len(test)}")

X_train, y_train = train[features], train["target_delta"]
X_test, y_test = test[features], test["target_delta"]

modelos = {}
preds = {}
for q in [0.1, 0.5, 0.9]:
    m = lgb.LGBMRegressor(
        objective="quantile", alpha=q,
        n_estimators=400, learning_rate=0.05,
        max_depth=5, num_leaves=25,
        min_child_samples=100,
        reg_lambda=1.0,
        verbose=-1
    )
    m.fit(X_train, y_train, categorical_feature=["cluster", "rotulo"])
    modelos[q] = m
    preds[q] = m.predict(X_test)

precio_real_test = test["precio_futuro"].values
precio_pred_p50 = test["precio_lag_1"].values + preds[0.5]

mae_absoluto = mean_absolute_error(precio_real_test, precio_pred_p50)
mae_naive = mean_absolute_error(test["precio_futuro"], test["precio_lag_1"])

print(f"\nHorizonte: {HORIZONTE} días")
print(f"MAE modelo (absoluto): {mae_absoluto:.4f} €")
print(f"MAE naive: {mae_naive:.4f} €")
print(f"Mejora vs naive: {(1 - mae_absoluto/mae_naive)*100:.1f}%")

cobertura = (
    (precio_real_test >= test["precio_lag_1"].values + preds[0.1]) &
    (precio_real_test <= test["precio_lag_1"].values + preds[0.9])
).mean()
print(f"Cobertura intervalo p10-p90: {cobertura*100:.1f}%")

importancia = pd.Series(modelos[0.5].feature_importances_, index=features).sort_values(ascending=False)
print("\n--- Importancia de variables ---")
print(importancia)