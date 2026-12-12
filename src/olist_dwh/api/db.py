"""Acceso de solo lectura a DuckDB para la capa de servicio FastAPI."""

from __future__ import annotations

import os
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import duckdb

from olist_dwh.config import DUCKDB_PATH, ENV_DB_PATH


class WarehouseUnavailableError(RuntimeError):
    """Error cuando la base DuckDB o el esquema marts no estan disponibles."""


def get_db_path(override: Path | None = None) -> Path:
    """Resuelve la ruta de la base DuckDB (parametro > variable de entorno > default)."""
    if override is not None:
        return Path(override)
    env_value = os.getenv(ENV_DB_PATH)
    if env_value:
        return Path(env_value)
    return DUCKDB_PATH


@contextmanager
def get_readonly_connection(
    db_path: Path | None = None,
) -> Iterator[duckdb.DuckDBPyConnection]:
    """Abre una conexion DuckDB en modo solo lectura y garantiza su cierre."""
    resolved = get_db_path(db_path)
    if not resolved.is_file():
        raise WarehouseUnavailableError(
            f"No se encontro la base analitica en '{resolved}'. "
            "Ejecuta `python -m olist_dwh.sample_data`, `python -m olist_dwh.ingest` y "
            "`dbt build --project-dir dbt_project --profiles-dir dbt_project`."
        )

    try:
        con = duckdb.connect(str(resolved), read_only=True)
    except duckdb.Error as exc:
        raise WarehouseUnavailableError(
            f"No fue posible abrir DuckDB en '{resolved}': {exc}"
        ) from exc

    try:
        yield con
    finally:
        con.close()


def query_all(
    sql: str,
    params: Sequence[Any] | None = None,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Ejecuta una consulta SQL parametrizada y retorna una lista de diccionarios."""
    with get_readonly_connection(db_path) as con:
        try:
            cursor = con.execute(sql, list(params) if params is not None else [])
            columns = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()
        except duckdb.Error as exc:
            raise WarehouseUnavailableError(
                f"Error consultando el esquema marts en DuckDB: {exc}"
            ) from exc
    return [dict(zip(columns, row, strict=True)) for row in rows]


def query_one(
    sql: str,
    params: Sequence[Any] | None = None,
    db_path: Path | None = None,
) -> dict[str, Any] | None:
    """Ejecuta una consulta SQL parametrizada y retorna la primera fila o None."""
    rows = query_all(sql=sql, params=params, db_path=db_path)
    return rows[0] if rows else None
