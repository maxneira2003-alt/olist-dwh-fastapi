# Arquitectura del Mini Data Warehouse (`olist-dwh-fastapi`)

## 1. Arquitectura Medallion + Data Serving

```mermaid
flowchart LR
    A["CSV Olist en data/raw/ (sintéticos o Kaggle)"] --> B["ingest.py (Capa Bronce)"]
    B --> C["DuckDB · esquema raw (6 tablas)"]
    C --> D["dbt-core · staging (Capa Plata · 6 vistas)"]
    D --> E["dbt-core · marts (Capa Oro · 5 tablas)"]
    E --> F["dbt test (50 pruebas declarativas SQL)"]
    E --> G["FastAPI (read_only=True) · REST /docs"]
```

## 2. Capas del Data Warehouse (`data/warehouse/olist.duckdb`)

1. **Capa Bronce (`raw.*` — Python + DuckDB):**
   - `sample_data.py` genera 6 CSV deterministas (`seed=42`) con exactamente los mismos nombres de archivo y columnas que el dataset público de Olist en Kaggle.
   - `ingest.py` valida la existencia de los 6 CSV y ejecuta cargas idempotentes (`CREATE OR REPLACE TABLE raw.<tabla> AS SELECT * FROM read_csv_auto(...)`).
2. **Capa Plata (`staging.*` — `dbt-core`, vistas SQL):**
   - `stg_orders`, `stg_order_items`, `stg_customers`, `stg_products`, `stg_payments`, `stg_reviews`.
   - Limpia espacios/mayúsculas, convierte fechas con `try_cast`, corrige nombres históricos del dataset original (`product_name_lenght` → `product_name_length`), asigna `'sin_categoria'` a productos sin categoría, genera llaves subrogadas (`order_item_sk`, `payment_sk`, `review_sk`) y deduplica con `qualify row_number()`.
3. **Capa Oro (`marts.*` — `dbt-core`, tablas físicas):**
   - **Esquema estrella:**
     - `dim_customers`: clientes únicos con código postal de 5 dígitos, ciudad y estado normalizados.
     - `dim_products`: productos con categoría normalizada, dimensiones físicas y volumen (`product_volume_cm3`).
     - `fct_orders`: hechos a nivel de orden con cantidad de ítems, subtotal, flete, monto total, método de pago principal, calificación de reseña, `delivery_days` e indicador booleano `is_late_delivery`.
   - **Tablas agregadas (Data Marts):**
     - `mart_daily_kpis`: serie temporal por `order_date` con órdenes, entregadas, canceladas, ingresos, ticket promedio, porcentaje de entregas atrasadas y rating promedio.
     - `mart_category_kpis`: ranking de categorías por ingresos, volumen de ítems vendidos, precio promedio y calificación media (excluyendo órdenes canceladas).
4. **Capa de Servicio (`src/olist_dwh/api/` — FastAPI):**
   - Lee exclusivamente desde el esquema `marts` en modo `read_only=True` para garantizar desacoplamiento entre transformación y consumo.

## 3. Pruebas declarativas de calidad (`dbt test`)

Se ejecutan **50 pruebas SQL automáticas** en `dbt build`:
- `unique` y `not_null` en todas las llaves primarias y subrogadas de `staging` y `marts`.
- `accepted_values` en `order_status` (8 estados válidos de Olist) y `review_score` (`1..5`).
- `relationships` validando integridad referencial de `fct_orders.customer_id -> dim_customers.customer_id`.

## 4. Contratos de la API REST

| Método y ruta | Fuente Gold | Parámetros | Errores controlados |
| --- | --- | --- | --- |
| `GET /health` | `information_schema` + `marts.fct_orders` | — | `503` si falta DuckDB o `marts` |
| `GET /kpis/resumen` | `marts.fct_orders` | `start_date`, `end_date` | `400` fechas inválidas, `503` |
| `GET /kpis/diario` | `marts.mart_daily_kpis` | `start_date`, `end_date`, `limit` | `400` fechas inválidas, `503` |
| `GET /ordenes` | `marts.fct_orders` | `status`, `is_late`, `start_date`, `end_date`, `limit`, `offset` | `400` estado/fechas inválidos, `503` |
| `GET /categorias/top` | `marts.mart_category_kpis` | `limit` | `503` si falta DuckDB |
