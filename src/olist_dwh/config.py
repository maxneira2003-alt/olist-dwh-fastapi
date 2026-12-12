"""Configuracion central de rutas y tablas esperadas del esquema Olist."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
WAREHOUSE_DIR = DATA_DIR / "warehouse"
DUCKDB_PATH = WAREHOUSE_DIR / "olist.duckdb"
DBT_PROJECT_DIR = PROJECT_ROOT / "dbt_project"
DOCS_DIR = PROJECT_ROOT / "docs"

ENV_DB_PATH = "OLIST_DWH_DB_PATH"

DEFAULT_SEED = 42
DEFAULT_NUM_ORDERS = 500
DEFAULT_SPAN_DAYS = 90
DEFAULT_API_HOST = "127.0.0.1"
DEFAULT_API_PORT = 8000

OLIST_CSV_TABLES: dict[str, str] = {
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
}

VALID_ORDER_STATUSES: tuple[str, ...] = (
    "delivered",
    "shipped",
    "canceled",
    "unavailable",
    "invoiced",
    "processing",
    "created",
    "approved",
)
