# inspect_data_10anios.py
import pandas as pd

print("Cargando dataset de 10+ años (puede tardar unos segundos)...")
miteco = pd.read_parquet("miteco_andalucia_2015_2026.parquet")

print(f"Shape: {miteco.shape}")
print(f"Memoria en RAM: {miteco.memory_usage(deep=True).sum() / 1e9:.2f} GB")

miteco["Fecha"] = pd.to_datetime(miteco["FechaConsulta"], format="%d-%m-%Y")
print(f"\nRango fechas: {miteco['Fecha'].min()} → {miteco['Fecha'].max()}")
print(f"Días únicos: {miteco['Fecha'].nunique()} (esperado: 4191)")

# --- Comprobar duplicados (señal de que el append falló en algún lote) ---
duplicados = miteco.duplicated(subset=["IDEESS", "FechaConsulta"]).sum()
print(f"\nDuplicados (misma estación, misma fecha): {duplicados}")

# --- Estaciones únicas a lo largo de toda la serie ---
print(f"Estaciones únicas (IDEESS) en todo el periodo: {miteco['IDEESS'].nunique()}")

# --- Evolución del número de estaciones reportando por año (¿el geoportal creció con el tiempo?) ---
miteco["anio"] = miteco["Fecha"].dt.year
estaciones_por_anio = miteco.groupby("anio")["IDEESS"].nunique()
print("\n--- Estaciones únicas reportando por año ---")
print(estaciones_por_anio)

# --- Nulos en los dos productos clave ---
for col in ["Precio Gasolina 95 E5", "Precio Gasoleo A"]:
    vacios = (miteco[col].astype(str).str.strip() == "").mean() * 100
    print(f"\n{col}: {vacios:.1f}% vacío")
