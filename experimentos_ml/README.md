# Experimentos ML — por qué se descartó para v1

## Conclusión

Tras iterar varios modelos sobre dos conjuntos de datos distintos, los resultados no
justificaron incluir ML en la primera versión del producto.

**Resultado final**: +0,1 % de mejora sobre el baseline naive. La lógica de reglas de
`src/recomendador.py` ofrece rendimiento equivalente con mucha menos complejidad operativa.

## Iteraciones

### Dataset corto (1,4 años, 2025-2026) — `historico_corto/`

Cadena completa de exploración antes de conseguir el histórico de 10 años:

| Script | Descripción |
|--------|-------------|
| `modelo_esbozo.py` | Primer esbozo de features y modelo |
| `baseline_naive.py` | Baseline de referencia (precio de ayer = precio de hoy) |
| `modelo_v2.py` | Segunda iteración con más features |
| `modelo_v3_horizonte3.py` | Predicción a 3 días vista |
| `modelo_v4_horizonte14.py` | Predicción a 14 días vista |
| `modelo_v5_final.py` | Versión final sobre el dataset corto |

### Dataset de 10 años (2015-2026) — este directorio

| Script | Descripción |
|--------|-------------|
| `modelo_v6_10anios.py` | Experimento final con todo el histórico disponible |

## Datos del experimento final

- Dataset: `data/processed/dataset_modelo_10anios.parquet` (~10 años, Andalucía completa)
- Mejora sobre naive: +0,1 %
- Conclusión: coste de mantenimiento del modelo > beneficio marginal en v1
