# olist-dwh-fastapi — Mini Data Warehouse (DuckDB + dbt-core + FastAPI)

Proyecto local y reproducible de **Ingeniería de Datos moderna (*Analytics Engineering + Data Serving*)** que construye un **Mini Data Warehouse por capas (Bronce → Plata → Oro)** sobre datos transaccionales de e-commerce con el esquema oficial de **Olist** usando **DuckDB** y **dbt-core (`dbt-duckdb`)**, valida la calidad de los datos mediante **50 pruebas declarativas en SQL** y expone tanto una **API REST en FastAPI (`/docs`)** como un **Dashboard Ejecutivo interactivo (`Olist Commerce BI`)** servido directamente desde la misma aplicación en `http://127.0.0.1:8000/`.

> **Stack principal:** Python 3.12 · DuckDB · dbt-core · dbt-duckdb · FastAPI · Pydantic · Uvicorn · Pandas · Pytest · Ruff · Docker (opcional)

---

## Arquitectura por capas

```mermaid
flowchart LR
    A["CSVs Olist en data/raw/ (sintéticos o Kaggle)"] --> B["ingest.py (Capa Bronce)"]
    B --> C["DuckDB · esquema raw (6 tablas)"]
    C --> D["dbt-core · staging (Capa Plata · 6 vistas)"]
    D --> E["dbt-core · marts (Capa Oro · 5 tablas)"]
    E --> F["dbt test (50 tests SQL: unique, not_null, relationships)"]
    E --> G["FastAPI (read_only=True) · http://127.0.0.1:8000/docs"]
```

| Capa / Módulo | Herramienta | Responsabilidad principal | Salida |
| --- | --- | --- | --- |
| `src/olist_dwh/sample_data.py` | Python + Pandas | Genera 6 CSV deterministas (`seed=42`, 500 órdenes, 90 días) respetando el esquema exacto de Kaggle Olist, incluyendo atrasos, cancelaciones, pagos divididos y categorías nulas. | `data/raw/olist_*.csv` |
| `src/olist_dwh/ingest.py` | Python + DuckDB | Valida los 6 CSV y los carga de forma idempotente (`CREATE OR REPLACE TABLE`) en el esquema `raw`. | `raw.*` en `olist.duckdb` |
| `dbt_project/models/staging/` | `dbt-core` + `dbt-duckdb` | 6 vistas (`stg_orders`, `stg_order_items`, `stg_customers`, `stg_products`, `stg_payments`, `stg_reviews`) con tipado, limpieza, normalización y deduplicación. | Esquema `staging` |
| `dbt_project/models/marts/` | `dbt-core` + `dbt-duckdb` | Esquema estrella (`dim_customers`, `dim_products`, `fct_orders`) + Data Marts (`mart_daily_kpis`, `mart_category_kpis`) validados con 50 pruebas SQL. | Esquema `marts` |
| `src/olist_dwh/api/` | FastAPI + Pydantic + DuckDB | API REST de solo lectura (`read_only=True`) que sirve KPIs, series diarias, órdenes paginadas y ranking de categorías con manejo limpio de errores `400`/`503`. | `http://127.0.0.1:8000/docs` |
| `run_api.py` / `Dockerfile` | Uvicorn / Docker | Arranque inmediato en local/Spyder (`F5`) y empaquetado opcional en contenedor Linux. | Servicio REST portable |

---

## Modelo dimensional y calidad de datos (`dbt build`)

- **Modelos construidos:** `6` vistas en `staging` + `5` tablas en `marts` (`11` modelos totales).
- **Pruebas declarativas (`dbt test`):** `50` pruebas SQL (`unique`, `not_null`, `accepted_values` en `order_status` y `review_score`, e integridad referencial `relationships` entre `fct_orders.customer_id` y `dim_customers.customer_id`).
- **Resultado verificado:** `PASS=61 WARN=0 ERROR=0` en ~3 segundos.

### Indicadores reales del dataset sintético base (`seed=42`, 500 órdenes)

| Indicador (`/kpis/resumen`) | Valor obtenido |
| --- | ---: |
| Órdenes totales | `500` (`441` entregadas · `27` canceladas) |
| Ingresos totales | `156.542,05` |
| Ticket promedio | `313,08` |
| Tasa de entregas atrasadas | `16.78 %` |
| Calificación promedio | `3.86 / 5.0` |

---

## Endpoints de la API REST (`/docs`) y Dashboard BI (`/`)

Al abrir **http://127.0.0.1:8000/** se carga **Olist Commerce BI** (tema editorial cálido con 2 vistas: *Panel Ejecutivo de Ventas* y *Data Warehouse & Explorador de Órdenes*), consumiendo en vivo todos los endpoints de la API:

| Método | Endpoint | Descripción | Parámetros clave |
| --- | --- | --- | --- |
| `GET` | `/` (y `/dashboard`) | Interfaz web interactiva **Olist Commerce BI** con KPIs, gráficos Plotly, mapa de Brasil y explorador de órdenes. | — |
| `GET` | `/health` | Verifica estado del servicio, tablas `marts` y total de órdenes en DuckDB. | — |
| `GET` | `/kpis/resumen` | KPIs globales (órdenes, ingresos, ticket promedio, % atrasos, rating medio). | `start_date`, `end_date` |
| `GET` | `/kpis/diario` | Serie temporal diaria desde `marts.mart_daily_kpis`. | `start_date`, `end_date`, `limit` |
| `GET` | `/ordenes` | Listado paginado de `marts.fct_orders` con filtros combinables. | `status`, `is_late`, `start_date`, `end_date`, `limit`, `offset` |
| `GET` | `/categorias/top` | Ranking de categorías de producto por ingresos y volumen vendido. | `limit` |
| `GET` | `/geografia/estados` | Ingresos, entregas y tasa de atraso por estado de Brasil con coordenadas. | `start_date`, `end_date` |
| `GET` | `/pagos/resumen` | Participación de ingresos y cuotas promedio por medio de pago. | `start_date`, `end_date` |
| `GET` | `/warehouse/arquitectura` | Inventario en vivo de tablas y filas por capa (`raw`, `staging`, `marts`). | — |

---

## Instalación y ejecución paso a paso

### Windows (PowerShell)

```powershell
git clone https://github.com/maxneira2003-alt/olist-dwh-fastapi.git
cd olist-dwh-fastapi

py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
```

### Linux / macOS

```bash
git clone https://github.com/maxneira2003-alt/olist-dwh-fastapi.git
cd olist-dwh-fastapi

python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 1. Construir el Mini Data Warehouse (Bronce → Plata → Oro)

```powershell
# Generar los 6 CSV sintéticos con esquema Olist en data/raw/
python -m olist_dwh.sample_data

# Cargar los 6 CSV al esquema raw de DuckDB (Capa Bronce)
python -m olist_dwh.ingest

# Ejecutar modelos staging/marts y los 50 tests declarativos en SQL
dbt build --project-dir dbt_project --profiles-dir dbt_project
```

### 2. Levantar la API REST y probar Swagger UI

- **Con Uvicorn:**
  ```powershell
  uvicorn olist_dwh.api.main:app --reload --app-dir src
  ```
- **O directamente desde terminal / `F5` en Spyder (abre `/docs` automáticamente):**
  ```powershell
  python run_api.py
  ```

Luego abre **http://127.0.0.1:8000/** para ver el **Dashboard Olist Commerce BI** (o **http://127.0.0.1:8000/docs** para probar Swagger UI).

### 3. Reemplazar por los datos reales de Olist (Kaggle)

Cuando quieras procesar los ~100.000 pedidos reales sin cambiar código ni SQL:
1. Descarga el dataset *Brazilian E-Commerce Public Dataset by Olist* desde Kaggle.
2. Copia los 6 archivos CSV (`olist_orders_dataset.csv`, `olist_order_items_dataset.csv`, `olist_customers_dataset.csv`, `olist_products_dataset.csv`, `olist_order_payments_dataset.csv`, `olist_order_reviews_dataset.csv`) dentro de `data/raw/`.
3. Vuelve a ejecutar:
   ```powershell
   python -m olist_dwh.ingest
   dbt build --project-dir dbt_project --profiles-dir dbt_project
   ```

### 4. Explorar la capa Oro en Spyder

Configura el intérprete de Spyder apuntando a `.venv/Scripts/python.exe` (Windows) o `.venv/bin/python` (Linux) y ejecuta:

```python
import duckdb

con = duckdb.connect("data/warehouse/olist.duckdb", read_only=True)
df_kpis = con.execute(
    "SELECT * FROM marts.mart_daily_kpis ORDER BY order_date DESC LIMIT 15"
).df()
df_orders = con.execute("SELECT * FROM marts.fct_orders LIMIT 20").df()
df_cats = con.execute("SELECT * FROM marts.mart_category_kpis LIMIT 10").df()
con.close()

print(df_kpis.head())
print(df_cats)
```

### 5. Empaquetado opcional con Docker

```bash
docker build -t olist-dwh-fastapi .
docker run --rm -p 8000:8000 olist-dwh-fastapi
```

---

## Calidad de código y pruebas automatizadas

```powershell
ruff format --check .
ruff check .
pytest -v
```

---

## Estructura del repositorio

```text
olist-dwh-fastapi/
├── AGENTS.md
├── README.md
├── requirements.txt
├── pytest.ini
├── Dockerfile
├── run_api.py
├── data/
│   ├── raw/                        # CSVs de Olist (ignorados en Git)
│   └── warehouse/                  # olist.duckdb (ignorado en Git)
├── dbt_project/
│   ├── dbt_project.yml
│   ├── profiles.yml
│   ├── macros/
│   │   └── generate_schema_name.sql
│   └── models/
│       ├── staging/                # 6 vistas Plata + sources.yml + schema.yml
│       └── marts/                  # 5 tablas Oro + schema.yml
├── docs/
│   ├── ARCHITECTURE.md
│   ├── DECISIONS.md
│   └── BITACORA.md
├── src/olist_dwh/
│   ├── config.py
│   ├── sample_data.py
│   ├── ingest.py
│   └── api/
│       ├── db.py
│       ├── schemas.py
│       └── main.py
└── tests/
    ├── test_ingest.py
    └── test_api.py
```
