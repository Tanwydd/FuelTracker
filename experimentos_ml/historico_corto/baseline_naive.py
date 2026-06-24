# baseline_naive.py
import pandas as pd
from sklearn.metrics import mean_absolute_error

df = pd.read_parquet("dataset_modelo_v1.parquet")
df = df.dropna(subset=["precio_g95"]).sort_values(["ideess", "Fecha"]).copy()

HORIZONTE = 7
df["target"] = df.groupby("ideess")["precio_g95"].shift(-HORIZONTE)
df_eval = df.dropna(subset=["target", "precio_g95"])

fecha_corte = df_eval["Fecha"].quantile(0.85)
test_naive = df_eval[df_eval["Fecha"] > fecha_corte]

mae_naive = mean_absolute_error(test_naive["target"], test_naive["precio_g95"])
print(f"MAE baseline naive (precio hoy = precio en {HORIZONTE} días): {mae_naive:.4f} €")