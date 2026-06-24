# clean_data.py
import pandas as pd

print("Cargando...")
miteco = pd.read_parquet("../data/raw/miteco_andalucia_2015_2026.parquet")
brent = pd.read_parquet("../data/raw/brent_2015_2026.parquet")

miteco["Fecha"] = pd.to_datetime(miteco["FechaConsulta"], format="%d-%m-%Y")

# --- Eliminar los 9 duplicados ---
antes = len(miteco)
miteco = miteco.drop_duplicates(subset=["IDEESS", "FechaConsulta"], keep="first")
print(f"Duplicados eliminados: {antes - len(miteco)}")

# --- Limpieza de precios (coma → punto → float) ---
precio_cols = [c for c in miteco.columns if "Precio" in c]

def parse_precio(serie):
    return pd.to_numeric(
        serie.astype(str).str.strip().str.replace(",", ".", regex=False),
        errors="coerce"
    )

for c in precio_cols:
    miteco[c] = parse_precio(miteco[c])

miteco["Latitud"] = parse_precio(miteco["Latitud"])
miteco["Longitud (WGS84)"] = parse_precio(miteco["Longitud (WGS84)"])

miteco = miteco.rename(columns={
    "Precio Gasolina 95 E5": "precio_g95",
    "Precio Gasoleo A": "precio_diesel",
    "Longitud (WGS84)": "longitud",
    "Latitud": "latitud",
    "IDEESS": "ideess",
    "Rótulo": "rotulo",
})

cols_modelo = [
    "Fecha", "ideess", "rotulo", "Municipio", "Provincia",
    "latitud", "longitud", "precio_g95", "precio_diesel"
]
miteco_modelo = miteco[cols_modelo].copy()

# --- Filtro de outliers (precios fuera de rango plausible) ---
# Recordamos del dataset corto: había precios de 1.00€ irreales
antes_outliers = len(miteco_modelo)
miteco_modelo = miteco_modelo[
    (miteco_modelo["precio_g95"].between(0.8, 2.5) | miteco_modelo["precio_g95"].isna()) &
    (miteco_modelo["precio_diesel"].between(0.8, 2.5) | miteco_modelo["precio_diesel"].isna())
]
print(f"Filas eliminadas por outliers de precio: {antes_outliers - len(miteco_modelo)}")

# --- Brent: normalizar fecha y cruzar ---
brent["Fecha"] = pd.to_datetime(brent["Date"]).dt.tz_localize(None).dt.normalize()
brent_simple = brent[["Fecha", "Close"]].rename(columns={"Close": "brent_usd"})

df_completo = miteco_modelo.merge(brent_simple, on="Fecha", how="left")
df_completo = df_completo.sort_values("Fecha")
df_completo["brent_usd"] = df_completo.groupby("ideess")["brent_usd"].ffill()

print(f"\nFilas totales: {len(df_completo)}")
print(f"Con brent_usd: {df_completo['brent_usd'].notna().sum()} ({df_completo['brent_usd'].notna().mean()*100:.1f}%)")
print(f"Rango fechas final: {df_completo['Fecha'].min()} → {df_completo['Fecha'].max()}")

df_completo.to_parquet("../data/processed/dataset_modelo_10anios.parquet", index=False)
print("\n✓ Guardado dataset_modelo_10anios.parquet")
print(f"Tamaño: {df_completo.memory_usage(deep=True).sum() / 1e9:.2f} GB en memoria")