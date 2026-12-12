"""Pruebas offline del Dashboard BI y todos los endpoints FastAPI sobre DuckDB temporal."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest
from fastapi.testclient import TestClient

from olist_dwh.api.main import app
from olist_dwh.config import ENV_DB_PATH
from run_api import build_uvicorn_command


def _create_mock_marts_db(db_path: Path) -> None:
    """Crea un DuckDB minimo con esquemas raw, staging y marts para pruebas aisladas."""
    con = duckdb.connect(str(db_path))
    try:
        con.execute("CREATE SCHEMA raw;")
        con.execute("CREATE SCHEMA staging;")
        con.execute("CREATE SCHEMA marts;")
        con.execute("CREATE TABLE raw.orders (order_id VARCHAR);")
        con.execute("INSERT INTO raw.orders VALUES ('ord_1'), ('ord_2'), ('ord_3');")
        con.execute(
            "CREATE VIEW staging.stg_orders AS SELECT order_id FROM raw.orders;"
        )

        con.execute(
            """
            CREATE TABLE marts.fct_orders (
                order_id VARCHAR,
                customer_id VARCHAR,
                customer_city VARCHAR,
                customer_state VARCHAR,
                order_status VARCHAR,
                order_date DATE,
                items_count INTEGER,
                items_amount DOUBLE,
                freight_amount DOUBLE,
                total_amount DOUBLE,
                primary_payment_type VARCHAR,
                max_installments INTEGER,
                review_score DOUBLE,
                delivery_days DOUBLE,
                is_late_delivery BOOLEAN
            );
            """
        )
        con.execute(
            """
            INSERT INTO marts.fct_orders VALUES
                ('ord_1', 'cust_1', 'sao paulo', 'SP', 'delivered', DATE '2025-10-01', 1, 100.0, 20.0, 120.0, 'credit_card', 3, 5.0, 5.5, FALSE),
                ('ord_2', 'cust_2', 'rio de janeiro', 'RJ', 'delivered', DATE '2025-10-02', 2, 200.0, 30.0, 230.0, 'boleto', 1, 2.0, 16.0, TRUE),
                ('ord_3', 'cust_3', 'curitiba', 'PR', 'canceled', DATE '2025-10-03', 1, 80.0, 15.0, 95.0, 'voucher', 1, 1.0, NULL, FALSE);
            """
        )
        con.execute(
            """
            CREATE TABLE marts.mart_daily_kpis (
                order_date DATE,
                total_orders INTEGER,
                delivered_orders INTEGER,
                canceled_orders INTEGER,
                total_revenue DOUBLE,
                avg_ticket DOUBLE,
                late_deliveries INTEGER,
                late_delivery_pct DOUBLE,
                avg_review_score DOUBLE
            );
            """
        )
        con.execute(
            """
            INSERT INTO marts.mart_daily_kpis VALUES
                (DATE '2025-10-01', 1, 1, 0, 120.0, 120.0, 0, 0.0, 5.0),
                (DATE '2025-10-02', 1, 1, 0, 230.0, 230.0, 1, 100.0, 2.0),
                (DATE '2025-10-03', 1, 0, 1, 95.0, 95.0, 0, 0.0, 1.0);
            """
        )
        con.execute(
            """
            CREATE TABLE marts.mart_category_kpis (
                category_name VARCHAR,
                total_orders INTEGER,
                items_sold INTEGER,
                items_revenue DOUBLE,
                freight_revenue DOUBLE,
                total_revenue DOUBLE,
                avg_item_price DOUBLE,
                avg_review_score DOUBLE
            );
            """
        )
        con.execute(
            """
            INSERT INTO marts.mart_category_kpis VALUES
                ('informatica_acessorios', 1, 2, 200.0, 30.0, 230.0, 100.0, 2.0),
                ('beleza_saude', 1, 1, 100.0, 20.0, 120.0, 100.0, 5.0);
            """
        )
    finally:
        con.close()


@pytest.fixture()
def api_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_path = tmp_path / "marts_test.duckdb"
    _create_mock_marts_db(db_path)
    monkeypatch.setenv(ENV_DB_PATH, str(db_path))
    return TestClient(app)


def test_dashboard_api_info_and_health(api_client: TestClient) -> None:
    dash = api_client.get("/")
    assert dash.status_code == 200
    assert "text/html" in dash.headers["content-type"]
    assert "Olist Commerce BI" in dash.text

    api_meta = api_client.get("/api")
    assert api_meta.status_code == 200
    assert api_meta.json()["docs"] == "/docs"

    resp = api_client.get("/health")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["status"] == "ok"
    assert payload["total_orders"] == 3
    assert "fct_orders" in payload["marts_tables"]
    assert "mart_daily_kpis" in payload["marts_tables"]


def test_summary_kpis_and_date_filters(api_client: TestClient) -> None:
    resp = api_client.get("/kpis/resumen")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_orders"] == 3
    assert data["delivered_orders"] == 2
    assert data["canceled_orders"] == 1
    assert data["total_revenue"] == pytest.approx(445.0)
    assert data["late_delivery_pct"] == pytest.approx(50.0)

    filtered = api_client.get(
        "/kpis/resumen", params={"start_date": "2025-10-01", "end_date": "2025-10-02"}
    )
    assert filtered.status_code == 200
    assert filtered.json()["total_orders"] == 2
    assert filtered.json()["total_revenue"] == pytest.approx(350.0)


def test_daily_kpis_orders_categories_geo_payments_and_lineage(
    api_client: TestClient,
) -> None:
    daily = api_client.get("/kpis/diario", params={"limit": 2})
    assert daily.status_code == 200
    assert daily.json()["count"] == 2
    assert daily.json()["items"][0]["order_date"] == "2025-10-03"

    late_orders = api_client.get(
        "/ordenes", params={"status": "delivered", "is_late": "true"}
    )
    assert late_orders.status_code == 200
    body = late_orders.json()
    assert body["total_matching"] == 1
    assert body["items"][0]["order_id"] == "ord_2"

    paged = api_client.get("/ordenes", params={"limit": 1, "offset": 1})
    assert paged.status_code == 200
    assert paged.json()["total_matching"] == 3
    assert len(paged.json()["items"]) == 1

    cats = api_client.get("/categorias/top", params={"limit": 1})
    assert cats.status_code == 200
    assert cats.json()["count"] == 1
    assert cats.json()["items"][0]["category_name"] == "informatica_acessorios"

    geo = api_client.get("/geografia/estados")
    assert geo.status_code == 200
    assert geo.json()["count"] == 3
    assert geo.json()["items"][0]["state"] == "RJ"

    payments = api_client.get("/pagos/resumen")
    assert payments.status_code == 200
    assert payments.json()["count"] == 3
    assert sum(p["share_pct"] for p in payments.json()["items"]) == pytest.approx(
        100.0, abs=0.1
    )

    arch = api_client.get("/warehouse/arquitectura")
    assert arch.status_code == 200
    arch_data = arch.json()
    assert len(arch_data["bronze"]) == 1
    assert len(arch_data["silver"]) == 1
    assert len(arch_data["gold"]) == 3


def test_api_error_handling_400_and_503(
    api_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bad_fmt = api_client.get("/kpis/resumen", params={"start_date": "2025-99-01"})
    assert bad_fmt.status_code == 400

    inverted = api_client.get(
        "/kpis/diario", params={"start_date": "2025-10-10", "end_date": "2025-10-01"}
    )
    assert inverted.status_code == 400

    bad_status = api_client.get("/ordenes", params={"status": "inventado"})
    assert bad_status.status_code == 400

    monkeypatch.setenv(ENV_DB_PATH, str(tmp_path / "no_existe.duckdb"))
    missing = api_client.get("/health")
    assert missing.status_code == 503
    assert "detail" in missing.json()


def test_run_api_launcher_command() -> None:
    cmd = build_uvicorn_command(host="127.0.0.1", port=8005, reload=True)
    assert "uvicorn" in cmd
    assert "olist_dwh.api.main:app" in cmd
    assert "--reload" in cmd
    assert "8005" in cmd
