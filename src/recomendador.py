# recomendador.py
import pandas as pd
import numpy as np


def calcular_tendencia_brent(df_brent, fecha_referencia, ventana_corta=7, ventana_larga=21):
    """
    Devuelve la tendencia del Brent: pendiente reciente y cruce de medias.
    Ponderación asimétrica: subidas pesan más que bajadas (efecto cohete y pluma).
    """
    brent = df_brent[df_brent["Fecha"] <= fecha_referencia].sort_values("Fecha").tail(ventana_larga + 5)

    if len(brent) < ventana_larga:
        return {"tendencia": "insuficiente_datos", "score": 0, "pct_cambio_7d": None}

    ma_corta = brent["brent_usd"].tail(ventana_corta).mean()
    ma_larga = brent["brent_usd"].tail(ventana_larga).mean()
    cruce = ma_corta - ma_larga

    precio_hoy = brent["brent_usd"].iloc[-1]
    precio_hace_7 = brent["brent_usd"].iloc[-ventana_corta] if len(brent) >= ventana_corta else precio_hoy
    pct_cambio_7d = (precio_hoy - precio_hace_7) / precio_hace_7 * 100

    if pct_cambio_7d > 0:
        score = pct_cambio_7d * 1.5
    else:
        score = pct_cambio_7d * 0.8

    if score > 3:
        tendencia = "subida_fuerte"
    elif score > 1:
        tendencia = "subida_leve"
    elif score < -3:
        tendencia = "bajada_fuerte"
    elif score < -1:
        tendencia = "bajada_leve"
    else:
        tendencia = "estable"

    return {
        "tendencia": tendencia,
        "score": round(score, 2),
        "pct_cambio_7d": round(pct_cambio_7d, 2),
        "cruce_ma": round(cruce, 3),
    }


def calcular_percentil_historico(df_estacion, fecha_referencia, ventana_dias=60):
    """
    Percentil del precio actual de una estación respecto a su propio histórico reciente.
    Percentil bajo = precio actual barato respecto a lo que suele costar ahí.
    """
    historico = df_estacion[
        (df_estacion["Fecha"] <= fecha_referencia) &
        (df_estacion["Fecha"] > fecha_referencia - pd.Timedelta(days=ventana_dias))
    ].sort_values("Fecha")

    if len(historico) < 10:
        return None

    precio_actual = historico["precio_g95"].iloc[-1]
    percentil = (historico["precio_g95"] <= precio_actual).mean() * 100

    return {
        "precio_actual": round(precio_actual, 3),
        "percentil_historico": round(percentil, 1),
        "precio_min_periodo": round(historico["precio_g95"].min(), 3),
        "precio_max_periodo": round(historico["precio_g95"].max(), 3),
    }


def calcular_percentil_cluster(df_snapshot, ideess, fecha_referencia):
    """
    Percentil de la estación dentro de su cluster geográfico en el día actual.
    """
    fila = df_snapshot[df_snapshot["ideess"] == ideess]
    if fila.empty or fila["cluster"].iloc[0] == -1:
        return None

    cluster_id = fila["cluster"].iloc[0]
    precio_estacion = fila["precio_g95"].iloc[0]

    mismo_cluster = df_snapshot[df_snapshot["cluster"] == cluster_id]
    percentil = (mismo_cluster["precio_g95"] <= precio_estacion).mean() * 100

    return {
        "cluster_id": int(cluster_id),
        "percentil_en_cluster": round(percentil, 1),
        "n_estaciones_cluster": len(mismo_cluster),
        "precio_medio_cluster": round(mismo_cluster["precio_g95"].mean(), 3),
    }


def recomendar_v2(df_estacion, df_brent, df_snapshot, ideess, fecha_referencia):
    """
    Función principal: el percentil geográfico (cluster) manda cuando es informativo
    (estación claramente barata o cara en su zona). Brent + histórico propio desempatan
    en la zona intermedia, donde la posición geográfica no diferencia por sí sola.
    """
    tendencia_brent = calcular_tendencia_brent(df_brent, fecha_referencia)
    percentil_hist = calcular_percentil_historico(df_estacion, fecha_referencia)
    percentil_cluster = calcular_percentil_cluster(df_snapshot, ideess, fecha_referencia)

    if percentil_hist is None:
        return {"recomendacion": "SIN_DATOS_SUFICIENTES", "detalle": "Histórico insuficiente para esta estación"}

    score_brent = tendencia_brent["score"]
    pctl_hist = percentil_hist["percentil_historico"]
    pctl_cluster = percentil_cluster["percentil_en_cluster"] if percentil_cluster else 50

    if pctl_cluster <= 25:
        n_est = percentil_cluster["n_estaciones_cluster"]
        if score_brent > 1.5:
            recomendacion = "REPOSTAR_AHORA"
            razon = (
                f"Estás en el percentil {pctl_cluster:.0f} (más barato) de tu zona "
                f"({n_est} estaciones) y Brent sube ({tendencia_brent['pct_cambio_7d']}% últimos 7d) — "
                f"aprovecha antes de que suba aquí también."
            )
        else:
            recomendacion = "REPOSTAR_BUENA_ZONA"
            razon = (
                f"Estás en el percentil {pctl_cluster:.0f} (más barato) de tu zona "
                f"({n_est} estaciones). Buen sitio para repostar independientemente de Brent."
            )

    elif pctl_cluster >= 75:
        n_est = percentil_cluster["n_estaciones_cluster"]
        if score_brent < -1.5:
            recomendacion = "ESPERA_O_CAMBIA_ZONA"
            razon = (
                f"Tu precio está entre los más caros de tu zona (percentil {pctl_cluster:.0f} "
                f"sobre {n_est} estaciones) y Brent baja ({tendencia_brent['pct_cambio_7d']}% últimos 7d). "
                f"Espera o busca otra estación cercana."
            )
        else:
            recomendacion = "CAMBIA_ZONA"
            razon = (
                f"Tu precio está entre los más caros de tu zona (percentil {pctl_cluster:.0f} "
                f"sobre {n_est} estaciones). Hay opciones más baratas a poca distancia."
            )

    else:
        if score_brent > 1.5 and pctl_hist < 50:
            recomendacion = "REPOSTAR_AHORA"
            razon = (
                f"Brent subiendo ({tendencia_brent['pct_cambio_7d']}% últimos 7d) y tu precio "
                f"está relativamente bajo en su propio histórico (percentil {pctl_hist})."
            )
        elif score_brent < -1.5 and pctl_hist >= 50:
            recomendacion = "ESPERA"
            razon = (
                f"Brent bajando ({tendencia_brent['pct_cambio_7d']}% últimos 7d) y tu precio "
                f"está caro en su propio histórico (percentil {pctl_hist}). Probablemente bajará."
            )
        else:
            recomendacion = "NEUTRO"
            razon = "Sin señal fuerte de Brent ni de zona. Decide según conveniencia logística."

    return {
        "recomendacion": recomendacion,
        "razon": razon,
        "detalle_brent": tendencia_brent,
        "detalle_historico": percentil_hist,
        "detalle_geografico": percentil_cluster,
    }