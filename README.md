# FuelTracker

Sistema de análisis de precios de carburante en Andalucía cruzados con el precio del
Brent, para recomendar cuándo y dónde repostar.

## Estructura

```
data/raw/           — Datos brutos descargados (MITECO + Brent, 10 años 2015-2026)
data/processed/     — Dataset limpio listo para usar y snapshot de clusters
src/                — Scripts de producción
outputs/            — Resultados visuales generados
experimentos_ml/    — Exploración de ML (probado y descartado para v1)
exploracion/        — Scripts y datos de análisis exploratorio puntual
```

## Pipeline

1. **Backfill** — `src/backfill_miteco.py` y `src/backfill_brent.py` descargan el histórico
2. **Limpieza** — `src/clean_data.py` parsea precios, elimina outliers y cruza con Brent
3. **Clustering** — `src/clustering_zonas.py` agrupa estaciones por zona geográfica
   (DBSCAN eps=5 km, min_samples=3)
4. **Recomendación** — `src/recomendador.py` contiene la lógica de reglas (`recomendar_v2`
   y sus helpers)

Los parquets ya están generados en `data/`; los scripts de backfill solo son necesarios
para actualizar el histórico.

## Uso rápido

Ejecutar desde la raíz del proyecto:

```bash
python src/test_recomendador.py
```

O desde Python:

```python
import pandas as pd
from src.recomendador import recomendar

df = pd.read_parquet("data/processed/dataset_modelo_10anios.parquet")
df_brent = df[["Fecha", "brent_usd"]].drop_duplicates().dropna()
df_snapshot = pd.read_parquet("data/processed/snapshot_clusters_v2.parquet")

resultado = recomendar(df[df["ideess"] == ideess], df_brent, df_snapshot, ideess, fecha)
```

## Despliegue en GitHub Pages

La interfaz pública es un mapa Leaflet.js completamente estático alojado en `.githubPages/`.
No hay servidor propio ni base de datos: toda la lógica de recomendación se pre-calcula en
Python y se publica como JSON estático que el navegador solo lee y pinta.

### Activar GitHub Pages

1. Ir a **Settings → Pages** del repositorio
2. Source: **Deploy from a branch**
3. Branch: `main` | Folder: `/.githubPages`
4. Guardar — la URL pública aparece en unos segundos

### Actualización automática

El workflow `.github/workflows/actualizar_datos.yml` ejecuta `src/pipeline_diario.py`
cada día a las **6:00 UTC** vía cron de GitHub Actions. Genera tres archivos en
`.githubPages/data/` y hace commit automático:

| Archivo | Contenido |
|---------|-----------|
| `estaciones.geojson` | Marcador por estación con recomendación y evolución de precios |
| `clusters.geojson` | Polígonos (isobaras) de zonas, coloreados por precio medio |
| `meta.json` | Fecha de actualización y tendencia global del Brent |

También se puede lanzar manualmente desde **Actions → Actualizar datos diarios → Run workflow**.

### Regenerar los datos localmente

```bash
cd src
python pipeline_diario.py
```

## Decisión sobre ML

Se exploró un modelo predictivo con 10 años de histórico (`experimentos_ml/modelo_v6_10anios.py`).
Resultado: +0,1 % de mejora sobre el baseline naive — no justifica la complejidad en v1.
La lógica de reglas de `src/recomendador.py` es el enfoque adoptado para la versión inicial.
Ver `experimentos_ml/README.md` para el detalle completo.
