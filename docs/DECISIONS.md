# Decisiones técnicas (`DECISIONS.md`)

## D-001: DuckDB como motor analítico embebido frente a PostgreSQL
- **Fecha:** 2026-12-12
- **Decisión:** Utilizar DuckDB (`data/warehouse/olist.duckdb`) como almacén analítico local integrado con `dbt-duckdb`.
- **Motivo:** Motor columnar OLAP sin servidor externo, cero configuración de puertos o credenciales, lectura nativa ultrarrápida de CSV (`read_csv_auto`) y ejecución completa en segundos sobre portátiles locales.
- **Consecuencias:** Permite reproducir todo el Data Warehouse y las 50 pruebas SQL en ~3 segundos sin infraestructura externa.

## D-002: Separación estricta de esquemas `raw`, `staging` y `marts`
- **Fecha:** 2026-12-12
- **Decisión:** Sobrescribir la macro `generate_schema_name` en `dbt_project/macros/generate_schema_name.sql` para materializar las capas exactamente en los esquemas `staging` (vistas) y `marts` (tablas), junto con `raw` creado en ingesta.
- **Motivo:** Evitar prefijos automáticos de dbt como `main_marts`, manteniendo consultas SQL limpias (`SELECT * FROM marts.fct_orders`) desde FastAPI, Spyder y herramientas BI.
- **Consecuencias:** El contrato de nombres entre `dbt`, `FastAPI` y scripts analíticos es transparente y predecible.

## D-003: Generador sintético 100 % compatible con el esquema Kaggle de Olist
- **Fecha:** 2026-12-12
- **Decisión:** Replicar exactamente los 6 nombres de archivo y columnas originales de Olist en `sample_data.py` (incluyendo los nombres históricos `product_name_lenght` y `product_description_lenght` y casos borde como entregas atrasadas, cancelaciones, categorías nulas y pagos divididos).
- **Motivo:** Permitir probar el flujo completo de inmediato y reemplazar los CSV sintéticos por los ~100.000 pedidos reales de Kaggle sin cambiar una sola línea de código ni SQL.
- **Consecuencias:** Cualquier usuario puede clonar el repositorio y ejecutar el warehouse en menos de un minuto o escalar al dataset real en 2 comandos.

## D-004: Consultas `read_only=True` exclusivas sobre la capa Oro (`marts`) desde FastAPI
- **Fecha:** 2026-12-12
- **Decisión:** Abrir DuckDB en modo solo lectura (`read_only=True`) por cada solicitud en `api/db.py`, añadiendo `mart_category_kpis` a la capa `marts` para que los 5 endpoints lean únicamente tablas Oro y admitan sobreescritura por variable de entorno `OLIST_DWH_DB_PATH`.
- **Motivo:** Garantizar aislamiento entre el proceso de escritura (`ingest`/`dbt`) y la capa de servicio, evitar bloqueos persistentes de archivos en Windows y facilitar pruebas 100 % aisladas con `tmp_path` y `TestClient`.
- **Consecuencias:** La API nunca acopla lógica de limpieza ni toca `raw`/`staging`, devolviendo HTTP `503` claro si aún no se construyó el warehouse.

## D-005: Entorno Python 3.12 + lanzador `run_api.py` + `Dockerfile` opcional
- **Fecha:** 2026-12-12
- **Decisión:** Crear `.venv` sobre Python 3.12 para máxima compatibilidad con `dbt-core` y `dbt-duckdb`, incluir `run_api.py` para levantar Swagger `/docs` con un solo comando o `F5` en Spyder, y proveer un `Dockerfile` liviano opcional.
- **Motivo:** Reducir fricción en Windows/Spyder y mantener portabilidad hacia contenedores Linux cuando se necesite desplegar.
- **Consecuencias:** Experiencia de arranque inmediata tanto local (`.venv` / Spyder) como en Docker.
