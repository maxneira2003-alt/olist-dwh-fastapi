"""Pruebas offline de generacion sintetica e ingesta Bronce en DuckDB."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from olist_dwh.config import OLIST_CSV_TABLES
from olist_dwh.ingest import IngestError, ingest_raw_tables, validate_raw_csvs
from olist_dwh.sample_data import generate_olist_sample_data


def test_sample_data_and_ingest_creates_all_six_raw_tables(tmp_path: Path) -> None:
    """Genera CSV sinteticos y verifica la creacion e idempotencia de las 6 tablas raw."""
    raw_dir = tmp_path / "raw"
    db_path = tmp_path / "warehouse" / "test_olist.duckdb"

    generated_counts = generate_olist_sample_data(
        output_dir=raw_dir,
        num_orders=60,
        span_days=30,
        seed=42,
    )
    assert set(generated_counts.keys()) == set(OLIST_CSV_TABLES.keys())
    assert generated_counts["orders"] == 60
    assert generated_counts["customers"] == 60
    assert generated_counts["order_items"] >= 60

    loaded_counts = ingest_raw_tables(raw_dir=raw_dir, db_path=db_path)
    assert loaded_counts == generated_counts
    assert db_path.is_file()

    # Re-ejecutar ingesta debe ser idempotente (CREATE OR REPLACE)
    reloaded_counts = ingest_raw_tables(raw_dir=raw_dir, db_path=db_path)
    assert reloaded_counts == generated_counts

    con = duckdb.connect(str(db_path), read_only=True)
    try:
        tables = {
            row[0]
            for row in con.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'raw';"
            ).fetchall()
        }
        assert tables == set(OLIST_CSV_TABLES.keys())

        statuses = {
            row[0]
            for row in con.execute(
                "SELECT DISTINCT order_status FROM raw.orders;"
            ).fetchall()
        }
        assert "delivered" in statuses
    finally:
        con.close()


def test_validate_raw_csvs_raises_clear_error_when_missing(tmp_path: Path) -> None:
    """Si faltan archivos CSV de Olist, debe lanzar IngestError con mensaje claro."""
    empty_dir = tmp_path / "empty_raw"
    empty_dir.mkdir()

    with pytest.raises(IngestError, match="sample_data"):
        validate_raw_csvs(empty_dir)


def test_sample_data_invalid_parameters(tmp_path: Path) -> None:
    """Valida parametros no positivos del generador sintetico."""
    with pytest.raises(ValueError, match="num_orders"):
        generate_olist_sample_data(output_dir=tmp_path, num_orders=0)

    with pytest.raises(ValueError, match="span_days"):
        generate_olist_sample_data(output_dir=tmp_path, span_days=-5)
