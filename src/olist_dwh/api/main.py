"""Aplicacion FastAPI que expone los indicadores Oro (marts) del Mini Data Warehouse Olist."""

from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse

from olist_dwh.api.db import (
    WarehouseUnavailableError,
    get_db_path,
    query_all,
    query_one,
)
from olist_dwh.api.schemas import (
    CategoryRankingItem,
    CategoryRankingResponse,
    DailyKPIItem,
    DailyKPIListResponse,
    HealthResponse,
    OrderItem,
    OrderListResponse,
    SummaryKPIResponse,
)
from olist_dwh.config import VALID_ORDER_STATUSES

app = FastAPI(
    title="Olist Mini Data Warehouse API",
    description=(
        "API REST de Analytics Engineering construida con **FastAPI + DuckDB + dbt-core** "
        "que sirve indicadores de negocio desde la capa **Oro (`marts`)** del esquema "
        "de e-commerce Olist."
    ),
    version="1.0.0",
)


@app.exception_handler(WarehouseUnavailableError)
async def warehouse_unavailable_handler(
    _request: Request,
    exc: WarehouseUnavailableError,
) -> JSONResponse:
    """Devuelve HTTP 503 claro cuando falta la base DuckDB o sus tablas marts."""
    return JSONResponse(
        status_code=503,
        content={
            "detail": str(exc),
            "hint": "Ejecuta sample_data -> ingest -> dbt build para construir el Data Warehouse.",
        },
    )


def _parse_iso_date(raw_value: str | None, field_name: str) -> date | None:
    """Valida una fecha ISO YYYY-MM-DD o lanza HTTP 400."""
    if raw_value is None:
        return None
    try:
        return date.fromisoformat(raw_value)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Formato de fecha invalido en '{field_name}': '{raw_value}'. Usa YYYY-MM-DD.",
        ) from exc


def _validate_date_window(
    start_date_raw: str | None,
    end_date_raw: str | None,
) -> tuple[date | None, date | None]:
    """Parsea y verifica que start_date no sea posterior a end_date."""
    start_dt = _parse_iso_date(start_date_raw, "start_date")
    end_dt = _parse_iso_date(end_date_raw, "end_date")
    if start_dt is not None and end_dt is not None and start_dt > end_dt:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Rango de fechas invalido: start_date ({start_dt}) "
                f"no puede ser mayor que end_date ({end_dt})."
            ),
        )
    return start_dt, end_dt


@app.get("/", tags=["Salud"], summary="Bienvenida y enlaces utiles")
def root() -> dict[str, str]:
    """Enlace rapido hacia Swagger UI y el endpoint de salud."""
    return {
        "service": "Olist Mini Data Warehouse API",
        "docs": "/docs",
        "health": "/health",
    }


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["Salud"],
    summary="Verifica estado de la API y conectividad con DuckDB",
)
def health() -> HealthResponse:
    """Comprueba que el archivo DuckDB exista y que el esquema marts responda."""
    tables_rows = query_all(
        """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'marts'
        ORDER BY table_name
        """
    )
    marts_tables = [str(row["table_name"]) for row in tables_rows]
    if "fct_orders" not in marts_tables:
        raise WarehouseUnavailableError(
            "El esquema 'marts' no contiene 'fct_orders'. "
            "Ejecuta `dbt build --project-dir dbt_project --profiles-dir dbt_project`."
        )

    count_row = query_one("SELECT COUNT(*) AS total_orders FROM marts.fct_orders")
    total_orders = int(count_row["total_orders"]) if count_row else 0
    return HealthResponse(
        status="ok",
        database_path=str(get_db_path()),
        marts_tables=marts_tables,
        total_orders=total_orders,
    )


@app.get(
    "/kpis/resumen",
    response_model=SummaryKPIResponse,
    tags=["Indicadores"],
    summary="KPIs globales del Data Warehouse con filtro opcional de fechas",
)
def get_summary_kpis(
    start_date: str | None = Query(
        default=None,
        description="Fecha inicial de compra inclusive (YYYY-MM-DD).",
    ),
    end_date: str | None = Query(
        default=None,
        description="Fecha final de compra inclusive (YYYY-MM-DD).",
    ),
) -> SummaryKPIResponse:
    """Devuelve volumen de ordenes, ingresos, ticket promedio, tasa de atraso y rating."""
    start_dt, end_dt = _validate_date_window(start_date, end_date)
    clauses: list[str] = []
    params: list[Any] = []

    if start_dt is not None:
        clauses.append("order_date >= ?")
        params.append(start_dt)
    if end_dt is not None:
        clauses.append("order_date <= ?")
        params.append(end_dt)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    row = query_one(
        f"""
        SELECT
            COUNT(*) AS total_orders,
            COALESCE(SUM(CASE WHEN order_status = 'delivered' THEN 1 ELSE 0 END), 0) AS delivered_orders,
            COALESCE(SUM(CASE WHEN order_status = 'canceled' THEN 1 ELSE 0 END), 0) AS canceled_orders,
            ROUND(COALESCE(SUM(total_amount), 0.0), 2) AS total_revenue,
            ROUND(COALESCE(AVG(total_amount), 0.0), 2) AS avg_ticket,
            ROUND(
                COALESCE(
                    100.0
                    * SUM(CASE WHEN order_status = 'delivered' AND is_late_delivery THEN 1 ELSE 0 END)
                    / NULLIF(SUM(CASE WHEN order_status = 'delivered' THEN 1 ELSE 0 END), 0),
                    0.0
                ),
                2
            ) AS late_delivery_pct,
            ROUND(AVG(review_score), 2) AS avg_review_score
        FROM marts.fct_orders
        {where_sql}
        """,
        params=params,
    )
    assert row is not None
    return SummaryKPIResponse(
        start_date=start_dt,
        end_date=end_dt,
        total_orders=int(row["total_orders"]),
        delivered_orders=int(row["delivered_orders"]),
        canceled_orders=int(row["canceled_orders"]),
        total_revenue=float(row["total_revenue"]),
        avg_ticket=float(row["avg_ticket"]),
        late_delivery_pct=float(row["late_delivery_pct"]),
        avg_review_score=(
            float(row["avg_review_score"])
            if row["avg_review_score"] is not None
            else None
        ),
    )


@app.get(
    "/kpis/diario",
    response_model=DailyKPIListResponse,
    tags=["Indicadores"],
    summary="Serie temporal diaria desde marts.mart_daily_kpis",
)
def get_daily_kpis(
    start_date: str | None = Query(
        default=None,
        description="Fecha inicial inclusive (YYYY-MM-DD).",
    ),
    end_date: str | None = Query(
        default=None,
        description="Fecha final inclusive (YYYY-MM-DD).",
    ),
    limit: int = Query(
        default=90,
        ge=1,
        le=365,
        description="Cantidad maxima de dias a retornar (mas recientes primero).",
    ),
) -> DailyKPIListResponse:
    """Retorna la evolucion diaria de ordenes, ingresos, atrasos y calificacion."""
    start_dt, end_dt = _validate_date_window(start_date, end_date)
    clauses: list[str] = []
    params: list[Any] = []

    if start_dt is not None:
        clauses.append("order_date >= ?")
        params.append(start_dt)
    if end_dt is not None:
        clauses.append("order_date <= ?")
        params.append(end_dt)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)
    rows = query_all(
        f"""
        SELECT
            order_date,
            total_orders,
            delivered_orders,
            canceled_orders,
            total_revenue,
            avg_ticket,
            late_deliveries,
            late_delivery_pct,
            avg_review_score
        FROM marts.mart_daily_kpis
        {where_sql}
        ORDER BY order_date DESC
        LIMIT ?
        """,
        params=params,
    )
    items = [DailyKPIItem(**row) for row in rows]
    return DailyKPIListResponse(count=len(items), items=items)


@app.get(
    "/ordenes",
    response_model=OrderListResponse,
    tags=["Órdenes"],
    summary="Consulta paginada de ordenes con filtros de estado, atraso y fechas",
)
def list_orders(
    status: str | None = Query(
        default=None,
        description="Estado de la orden (ej. delivered, canceled, shipped).",
    ),
    is_late: bool | None = Query(
        default=None,
        description="Filtra entregas atrasadas (true) o a tiempo (false).",
    ),
    start_date: str | None = Query(
        default=None,
        description="Fecha inicial de compra inclusive (YYYY-MM-DD).",
    ),
    end_date: str | None = Query(
        default=None,
        description="Fecha final de compra inclusive (YYYY-MM-DD).",
    ),
    limit: int = Query(default=25, ge=1, le=200, description="Filas por pagina."),
    offset: int = Query(default=0, ge=0, description="Desplazamiento de paginacion."),
) -> OrderListResponse:
    """Consulta marts.fct_orders con paginacion y filtros combinables."""
    start_dt, end_dt = _validate_date_window(start_date, end_date)
    clauses: list[str] = []
    params: list[Any] = []

    if status is not None:
        normalized_status = status.strip().lower()
        if normalized_status not in VALID_ORDER_STATUSES:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Estado invalido: '{status}'. "
                    f"Valores permitidos: {', '.join(VALID_ORDER_STATUSES)}."
                ),
            )
        clauses.append("order_status = ?")
        params.append(normalized_status)

    if is_late is not None:
        clauses.append("is_late_delivery = ?")
        params.append(is_late)
    if start_dt is not None:
        clauses.append("order_date >= ?")
        params.append(start_dt)
    if end_dt is not None:
        clauses.append("order_date <= ?")
        params.append(end_dt)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    count_row = query_one(
        f"SELECT COUNT(*) AS total_matching FROM marts.fct_orders {where_sql}",
        params=params,
    )
    total_matching = int(count_row["total_matching"]) if count_row else 0

    rows = query_all(
        f"""
        SELECT
            order_id,
            customer_id,
            customer_city,
            customer_state,
            order_status,
            order_date,
            items_count,
            items_amount,
            freight_amount,
            total_amount,
            primary_payment_type,
            review_score,
            delivery_days,
            is_late_delivery
        FROM marts.fct_orders
        {where_sql}
        ORDER BY order_date DESC, order_id DESC
        LIMIT ? OFFSET ?
        """,
        params=[*params, limit, offset],
    )
    items = [OrderItem(**row) for row in rows]
    return OrderListResponse(
        total_matching=total_matching,
        limit=limit,
        offset=offset,
        items=items,
    )


@app.get(
    "/categorias/top",
    response_model=CategoryRankingResponse,
    tags=["Categorías"],
    summary="Ranking de categorias de producto por ingresos y volumen vendido",
)
def get_top_categories(
    limit: int = Query(
        default=10,
        ge=1,
        le=100,
        description="Cantidad de categorias en el ranking.",
    ),
) -> CategoryRankingResponse:
    """Devuelve las categorias lideres desde marts.mart_category_kpis."""
    rows = query_all(
        """
        SELECT
            category_name,
            total_orders,
            items_sold,
            items_revenue,
            freight_revenue,
            total_revenue,
            avg_item_price,
            avg_review_score
        FROM marts.mart_category_kpis
        ORDER BY total_revenue DESC, items_sold DESC
        LIMIT ?
        """,
        params=[limit],
    )
    items = [CategoryRankingItem(**row) for row in rows]
    return CategoryRankingResponse(count=len(items), items=items)
