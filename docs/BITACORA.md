# Bitácora del proyecto (`BITACORA.md`)

## 2026-12-12 – Construcción completa del Proyecto Nivel 3 (`olist-dwh-fastapi`)

### Lo implementado
1. **Entorno y repositorio:** creación de `olist-dwh-fastapi` con entorno virtual Python 3.12 (`.venv`), `duckdb 2.0.1`, `dbt-core 1.12.8`, `dbt-duckdb 1.11.1`, `fastapi`, `uvicorn`, `pandas`, `pytest`, `ruff` y `spyder-kernels`, más `.venv/Lib/site-packages/olist_dwh.pth` para importación directa desde Spyder.
2. **Capa Bronce (`src/olist_dwh/`):**
   - `config.py`: rutas centrales y catálogo de los 6 CSV de Olist.
   - `sample_data.py`: generador sintético determinista (`seed=42`, `500` órdenes a lo largo de `90` días, `2.869` filas totales en 6 CSV) respetando el esquema exacto de Kaggle.
   - `ingest.py`: validación de archivos y carga idempotente (`CREATE OR REPLACE TABLE`) al esquema `raw` de DuckDB.
3. **Capas Plata y Oro (`dbt_project/`):**
   - 6 vistas de limpieza y deduplicación en `staging` (`stg_orders`, `stg_order_items`, `stg_customers`, `stg_products`, `stg_payments`, `stg_reviews`).
   - 5 tablas analíticas en `marts` (`dim_customers`, `dim_products`, `fct_orders`, `mart_daily_kpis`, `mart_category_kpis`).
   - 50 pruebas declarativas de calidad de datos (`unique`, `not_null`, `accepted_values`, `relationships`).
4. **API REST y empaquetado (`src/olist_dwh/api/`, `run_api.py`, `Dockerfile`):**
   - Endpoints documentados en español (`/health`, `/kpis/resumen`, `/kpis/diario`, `/ordenes`, `/categorias/top`) en modo `read_only=True` con manejo limpio de HTTP `400` y `503`.
   - Lanzador `run_api.py` (terminal o `F5` en Spyder) y `Dockerfile` opcional basado en `python:3.12-slim`.

### Resultados de validación obtenidos
- **Bronce (`sample_data` + `ingest`):** 6 tablas cargadas en `data/warehouse/olist.duckdb` (`orders=500`, `order_items=609`, `customers=500`, `products=250`, `payments=541`, `reviews=469`).
- **Plata y Oro (`dbt build`):** **`PASS=61 WARN=0 ERROR=0`** (6 vistas staging + 5 tablas marts + 50 tests SQL en `3.06s`).
- **KPIs servidos por FastAPI (`/kpis/resumen`):** `500` órdenes (`441` entregadas, `27` canceladas), ingresos totales `156.542,05`, ticket promedio `313,08`, tasa de atraso `16.78 %`, calificación media `3.86 / 5`.
- **Calidad y pruebas:** `ruff format --check .`, `ruff check .`, `pytest -v` (100 % offline sobre `tmp_path` y `TestClient`) y verificación visual de Swagger UI (`/docs`) en navegador.

---

## 2026-12-12 – Incorporación del Dashboard Ejecutivo `Olist Commerce BI`

### Lo implementado
1. **Nuevos endpoints analíticos en `src/olist_dwh/api/main.py`:** `GET /geografia/estados`, `GET /pagos/resumen` y `GET /warehouse/arquitectura`, manteniendo consultas exclusivamente `read_only=True`.
2. **Interfaz visual `Olist Commerce BI` (`src/olist_dwh/api/static/`):** servida directamente desde FastAPI en `GET /` (sin dependencias Python adicionales ni servidores extra) con diseño editorial cálido (esmeralda/terracota/marfil) dividido en 2 vistas:
   - **Panel Ejecutivo de Ventas:** filtros globales de fecha, 5 KPIs, evolución diaria ingresos/órdenes, donut de medios de pago, top categorías por ingresos/rating y mapa logístico de Brasil por estado.
   - **Data Warehouse & Explorador de Órdenes:** monitor Medallion en vivo (`raw` → `staging` → `marts`) con conteos reales desde DuckDB y tabla paginada filtrable por estado y atraso.
3. **Verificación completa:** `ruff`, `pytest` (8/8 en verde sin advertencias) y validación visual en vivo en navegador de ambas pestañas.
