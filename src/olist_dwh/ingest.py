"""Capa Bronce: ingesta reproducible de los 6 CSV de Olist al esquema raw en DuckDB."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import duckdb

from olist_dwh.config import DUCKDB_PATH, OLIST_CSV_TABLES, RAW_DATA_DIR

LOGGER = logging.getLogger(__name__)


class IngestError(RuntimeError):
    """Error controlado durante la validacion o carga de CSV en DuckDB."""


def validate_raw_csvs(raw_dir: Path) -> dict[str, Path]:
    """Verifica que existan los 6 archivos CSV esperados de Olist en raw_dir."""
    raw_dir = Path(raw_dir)
    missing: list[str] = []
    resolved: dict[str, Path] = {}

    for table_name, filename in OLIST_CSV_TABLES.items():
        csv_path = raw_dir / filename
        if not csv_path.is_file() or csv_path.stat().st_size == 0:
            missing.append(filename)
        else:
            resolved[table_name] = csv_path.resolve()

    if missing:
        missing_str = ", ".join(missing)
        raise IngestError(
            f"Faltan archivos CSV de Olist en '{raw_dir}': {missing_str}. "
            "Genera datos sinteticos con `python -m olist_dwh.sample_data` "
            "o copia los 6 archivos CSV descargados desde Kaggle en `data/raw/`."
        )

    return resolved


def ingest_raw_tables(
    raw_dir: Path = RAW_DATA_DIR,
    db_path: Path = DUCKDB_PATH,
) -> dict[str, int]:
    """Carga los 6 CSV de Olist al esquema raw de DuckDB de forma idempotente."""
    csv_files = validate_raw_csvs(raw_dir)
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    counts: dict[str, int] = {}
    con = duckdb.connect(str(db_path))
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS raw;")
        for table_name, csv_path in csv_files.items():
            # table_name proviene exclusivamente de la lista blanca OLIST_CSV_TABLES
            csv_posix = csv_path.as_posix()
            con.execute(
                f"CREATE OR REPLACE TABLE raw.{table_name} AS "
                "SELECT * FROM read_csv_auto(?, header=true);",
                [csv_posix],
            )
            row_count = int(
                con.execute(f"SELECT COUNT(*) FROM raw.{table_name};").fetchone()[0]
            )
            counts[table_name] = row_count
            LOGGER.info(
                "Cargada tabla raw.%s <- %s (%d filas)",
                table_name,
                csv_path.name,
                row_count,
            )

        loaded_tables = {
            row[0]
            for row in con.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'raw';"
            ).fetchall()
        }
        expected_tables = set(OLIST_CSV_TABLES.keys())
        if not expected_tables.issubset(loaded_tables):
            diff = sorted(expected_tables - loaded_tables)
            raise IngestError(
                f"No se pudieron verificar todas las tablas en raw: faltan {diff}"
            )
    finally:
        con.close()

    return counts


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Carga los 6 CSV de Olist al esquema raw de DuckDB (Capa Bronce)."
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=RAW_DATA_DIR,
        help="Directorio que contiene los 6 CSV de Olist.",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DUCKDB_PATH,
        help="Ruta al archivo DuckDB de salida.",
    )
    return parser


def main() -> None:
    """Punto de entrada CLI para ejecutar la ingesta Bronce en DuckDB."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s"
    )
    args = _build_parser().parse_args()
    counts = ingest_raw_tables(raw_dir=args.raw_dir, db_path=args.db_path)
    total = sum(counts.values())
    LOGGER.info(
        "Capa Bronce completada en %s (%d tablas, %d filas totales).",
        args.db_path,
        len(counts),
        total,
    )


if __name__ == "__main__":
    main()
