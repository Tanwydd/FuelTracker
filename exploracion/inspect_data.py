# inspect_data.py
import pandas as pd

# === Cargar ambos datasets ===
brent = pd.read_parquet("brent_2025_2026.parquet")
miteco = pd.read_parquet("miteco_andalucia_2025_2026.parquet")

print("=" * 60)
print("BRENT")
print("=" * 60)
print(f"Shape: {brent.shape}")
print(f"Rango fechas: {brent['Date'].min()} → {brent['Date'].max()}")

# Normalizar Brent a fecha naive (sin timezone) para poder cruzar
brent["Fecha"] = pd.to_datetime(brent["Date"]).dt.tz_localize(None).dt.normalize()
print(brent[["Fecha", "Close"]].head(3))

print("\n" + "=" * 60)
print("MITECO")
print("=" * 60)
print(f"Shape: {miteco.shape}")
print(f"Columnas ({len(miteco.columns)}):")
for c in miteco.columns:
    print(f"  - {c}")

# Normalizar fecha de MITECO
miteco["Fecha"] = pd.to_datetime(miteco["FechaConsulta"], format="%d-%m-%Y")
print(f"\nRango fechas MITECO: {miteco['Fecha'].min()} → {miteco['Fecha'].max()}")

# Estaciones únicas
print(f"\nEstaciones únicas (IDEESS): {miteco['IDEESS'].nunique()}")

# Días con datos vs días esperados
dias_con_datos = miteco["Fecha"].nunique()
print(f"Días con datos: {dias_con_datos}")

# Nulos por columna de precio
print("\nNulos en columnas de precio:")
precio_cols = [c for c in miteco.columns if "Precio" in c]
for c in precio_cols:
    pct_nulo = miteco[c].isna().mean() * 100
    # Tratar strings vacíos también como nulo
    vacios = (miteco[c].astype(str).str.strip() == "").mean() * 100
    print(f"  {c}: {pct_nulo:.1f}% NaN, {vacios:.1f}% vacío")

# Muestra de una estación concreta a lo largo del tiempo
print("\n--- Muestra: evolución de una estación ---")
primera_ideess = miteco["IDEESS"].iloc[0]
muestra = miteco[miteco["IDEESS"] == primera_ideess][
    ["Fecha", "Rótulo", "Precio Gasolina 95 E5", "Precio Gasoleo A"]
].sort_values("Fecha")
print(f"IDEESS: {primera_ideess}")
print(muestra.head(10))

# Guardar versión normalizada para no repetir esto cada vez
miteco.to_parquet("miteco_andalucia_normalizado.parquet", index=False)
brent.to_parquet("brent_normalizado.parquet", index=False)
print("\n✓ Versiones normalizadas guardadas")