# backfill_miteco.py
import requests
import pandas as pd
import time
from datetime import date, timedelta

IDCCAA_ANDALUCIA = "01"
FECHA_INICIO = date(2015, 1, 1)
FECHA_FIN = date(2026, 6, 22)
BASE_URL = "https://sedeaplicaciones.minetur.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/EstacionesTerrestresHist/FiltroCCAA"
LOTE_DIAS = 90  # escribir a disco cada 90 días procesados
SALIDA = "../data/raw/miteco_andalucia_2015_2026.parquet"

def fecha_str(d):
    return d.strftime("%d-%m-%Y")

def backfill():
    registros = []
    dia = FECHA_INICIO
    total_dias = (FECHA_FIN - FECHA_INICIO).days + 1
    contador = 0
    errores = 0
    primer_lote = True

    while dia <= FECHA_FIN:
        url = f"{BASE_URL}/{fecha_str(dia)}/{IDCCAA_ANDALUCIA}"
        try:
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            estaciones = data.get("ListaEESSPrecio", [])
            for est in estaciones:
                est["FechaConsulta"] = fecha_str(dia)
            registros.extend(estaciones)
            contador += 1

            if contador % 20 == 0:
                print(f"  {contador}/{total_dias} días | lote actual: {len(registros)} registros", flush=True)

            # --- Volcado a disco cada LOTE_DIAS, liberando memoria ---
            if contador % LOTE_DIAS == 0:
                df_lote = pd.DataFrame(registros)
                if primer_lote:
                    df_lote.to_parquet(SALIDA, index=False, engine="fastparquet")
                    primer_lote = False
                else:
                    # Append real a parquet requiere fastparquet en modo append
                    df_lote.to_parquet(SALIDA, index=False, engine="fastparquet", append=True)
                print(f"  >>> Volcado a disco: {len(registros)} registros liberados de RAM", flush=True)
                registros = []  # liberar memoria

        except Exception as e:
            errores += 1
            print(f"  ERROR en {fecha_str(dia)}: {e}", flush=True)

        dia += timedelta(days=1)
        time.sleep(0.3)

    # Volcar lo que quede al final
    if registros:
        df_lote = pd.DataFrame(registros)
        df_lote.to_parquet(SALIDA, index=False, engine="fastparquet", append=not primer_lote)

    print(f"\nTotal días procesados: {contador} | Errores: {errores}")
    print(f"Guardado en: {SALIDA}")

if __name__ == "__main__":
    backfill()