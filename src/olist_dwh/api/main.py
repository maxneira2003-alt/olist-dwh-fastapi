"""Aplicacion FastAPI que sirve el Dashboard BI y los endpoints Oro (marts) de Olist."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from olist_dwh.api.db import (
    WarehouseUnavailableError,
    get_db_path,
    get_readonly_connection,
    query_all,
    query_one,
)
from olist_dwh.api.schemas import (
    CategoryRankingItem,
    CategoryRankingResponse,
    DailyKPIItem,
    DailyKPIListResponse,
    HealthResponse,
    LayerTableInfo,
    OrderItem,
    OrderListResponse,
    PaymentMethodItem,
    PaymentSummaryResponse,
    StateMetricItem,
    StateMetricResponse,
    SummaryKPIResponse,
    WarehouseArchitectureResponse,
)
from olist_dwh.config import VALID_ORDER_STATUSES

STATIC_DIR = Path(__file__).resolve().parent / "static"

_BRAZIL_STATE_META: dict[str, tuple[str, float, float]] = {
    "AC": ("Acre", -9.0238, -70.8120),
    "AL": ("Alagoas", -9.5713, -36.7820),
    "AM": ("Amazonas", -3.4168, -65.8561),
    "AP": ("Amapá", 1.4102, -51.7700),
    "BA": ("Bahia", -12.9714, -38.5014),
    "CE": ("Ceará", -3.7172, -38.5433),
    "DF": ("Distrito Federal", -15.7939, -47.8828),
    "ES": ("Espírito Santo", -20.3155, -40.3128),
    "GO": ("Goiás", -16.6869, -49.2648),
    "MA": ("Maranhão", -2.5387, -44.2825),
    "MG": ("Minas Gerais", -19.9167, -43.9345),
    "MS": ("Mato Grosso do Sul", -20.4697, -54.6201),
    "MT": ("Mato Grosso", -15.6014, -56.0979),
    "PA": ("Pará", -1.4558, -48.4902),
    "PB": ("Paraíba", -7.1195, -34.8450),
    "PE": ("Pernambuco", -8.0476, -34.8770),
    "PI": ("Piauí", -5.0892, -42.8019),
    "PR": ("Paraná", -25.4284, -49.2733),
    "RJ": ("Rio de Janeiro", -22.9068, -43.1729),
    "RN": ("Rio Grande do Norte", -5.7945, -35.2110),
    "RO": ("Rondônia", -8.7612, -63.9004),
    "RR": ("Roraima", 2.8235, -60.6758),
    "RS": ("Rio Grande do Sul", -30.0346, -51.2177),
    "SC": ("Santa Catarina", -27.5954, -48.5480),
    "SE": ("Sergipe", -10.9472, -37.0731),
    "SP": ("São Paulo", -23.5505, -46.6333),
    "TO": ("Tocantins", -10.1689, -48.3317),
}

app = FastAPI(
    title="Olist Commerce BI — Mini Data Warehouse API",
    description=(
        "API REST + Panel Ejecutivo BI de Analytics Engineering construida con "
        "**FastAPI + DuckDB + dbt-core** sobre la capa **Oro (`marts`)** del esquema "
        "de e-commerce Olist."
    ),
    version="1.1.0",
)

if STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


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


@app.get("/", include_in_schema=False)
@app.get("/dashboard", include_in_schema=False)
def serve_dashboard() -> FileResponse:
    """Sirve el Dashboard interactivo Olist Commerce BI conectado a esta API."""
    index_path = STATIC_DIR / "index.html"
    if not index_path.is_file():
        raise HTTPException(
            status_code=404, detail="No se encontro el dashboard estatico."
        )
    return FileResponse(index_path, media_type="text/html; charset=utf-8")


@app.get("/api", tags=["Salud"], summary="Metadatos y enlaces utiles de la API")
def api_info() -> dict[str, str]:
    """Enlace rapido hacia el Dashboard BI, Swagger UI y el endpoint de salud."""
    return {
        "service": "Olist Commerce BI — Mini Data Warehouse API",
        "dashboard": "/",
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


@app.get(
    "/geografia/estados",
    response_model=StateMetricResponse,
    tags=["Indicadores"],
    summary="Ventas, entregas y tasa de atraso por estado de Brasil",
)
def get_state_metrics(
    start_date: str | None = Query(
        default=None, description="Fecha inicial (YYYY-MM-DD)."
    ),
    end_date: str | None = Query(default=None, description="Fecha final (YYYY-MM-DD)."),
) -> StateMetricResponse:
    """Agrega marts.fct_orders por estado del cliente con coordenadas para mapa."""
    start_dt, end_dt = _validate_date_window(start_date, end_date)
    clauses: list[str] = ["customer_state IS NOT NULL"]
    params: list[Any] = []

    if start_dt is not None:
        clauses.append("order_date >= ?")
        params.append(start_dt)
    if end_dt is not None:
        clauses.append("order_date <= ?")
        params.append(end_dt)

    where_sql = f"WHERE {' AND '.join(clauses)}"
    rows = query_all(
        f"""
        SELECT
            customer_state AS state,
            COUNT(*) AS total_orders,
            COALESCE(SUM(CASE WHEN order_status = 'delivered' THEN 1 ELSE 0 END), 0) AS delivered_orders,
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
            ROUND(AVG(delivery_days), 2) AS avg_delivery_days,
            ROUND(AVG(review_score), 2) AS avg_review_score
        FROM marts.fct_orders
        {where_sql}
        GROUP BY customer_state
        ORDER BY total_revenue DESC
        """,
        params=params,
    )
    items: list[StateMetricItem] = []
    for row in rows:
        code = str(row["state"]).upper()
        state_name, lat, lon = _BRAZIL_STATE_META.get(code, (code, -14.235, -51.9253))
        items.append(
            StateMetricItem(
                state=code,
                state_name=state_name,
                latitude=lat,
                longitude=lon,
                total_orders=int(row["total_orders"]),
                delivered_orders=int(row["delivered_orders"]),
                total_revenue=float(row["total_revenue"]),
                avg_ticket=float(row["avg_ticket"]),
                late_delivery_pct=float(row["late_delivery_pct"]),
                avg_delivery_days=(
                    float(row["avg_delivery_days"])
                    if row["avg_delivery_days"] is not None
                    else None
                ),
                avg_review_score=(
                    float(row["avg_review_score"])
                    if row["avg_review_score"] is not None
                    else None
                ),
            )
        )
    return StateMetricResponse(count=len(items), items=items)


@app.get(
    "/pagos/resumen",
    response_model=PaymentSummaryResponse,
    tags=["Indicadores"],
    summary="Distribucion de ingresos y ordenes por medio de pago principal",
)
def get_payment_summary(
    start_date: str | None = Query(
        default=None, description="Fecha inicial (YYYY-MM-DD)."
    ),
    end_date: str | None = Query(default=None, description="Fecha final (YYYY-MM-DD)."),
) -> PaymentSummaryResponse:
    """Agrega marts.fct_orders por primary_payment_type."""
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
    rows = query_all(
        f"""
        SELECT
            primary_payment_type AS payment_type,
            COUNT(*) AS total_orders,
            ROUND(COALESCE(SUM(total_amount), 0.0), 2) AS total_revenue,
            ROUND(COALESCE(AVG(total_amount), 0.0), 2) AS avg_ticket,
            ROUND(COALESCE(AVG(max_installments), 1.0), 2) AS avg_installments
        FROM marts.fct_orders
        {where_sql}
        GROUP BY primary_payment_type
        ORDER BY total_revenue DESC
        """,
        params=params,
    )
    grand_total = sum(float(r["total_revenue"]) for r in rows) or 1.0
    items = [
        PaymentMethodItem(
            payment_type=str(r["payment_type"]),
            total_orders=int(r["total_orders"]),
            total_revenue=float(r["total_revenue"]),
            share_pct=round(100.0 * float(r["total_revenue"]) / grand_total, 2),
            avg_ticket=float(r["avg_ticket"]),
            avg_installments=float(r["avg_installments"]),
        )
        for r in rows
    ]
    return PaymentSummaryResponse(count=len(items), items=items)


@app.get(
    "/warehouse/arquitectura",
    response_model=WarehouseArchitectureResponse,
    tags=["Salud"],
    summary="Inventario en vivo de tablas y conteos en Bronce (raw), Plata (staging) y Oro (marts)",
)
def get_warehouse_architecture() -> WarehouseArchitectureResponse:
    """Inspecciona los esquemas raw, staging y marts directamente desde DuckDB."""
    buckets: dict[str, list[LayerTableInfo]] = {"raw": [], "staging": [], "marts": []}
    with get_readonly_connection() as con:
        rows = con.execute(
            """
            SELECT table_schema, table_name, table_type
            FROM information_schema.tables
            WHERE table_schema IN ('raw', 'staging', 'marts')
            ORDER BY table_schema, table_name
            """
        ).fetchall()
        for schema_name, table_name, table_type in rows:
            schema_str = str(schema_name)
            table_str = str(table_name)
            # Nombres verificados desde information_schema
            count_val = int(
                con.execute(
                    f'SELECT COUNT(*) FROM "{schema_str}"."{table_str}"'
                ).fetchone()[0]
            )
            buckets[schema_str].append(
                LayerTableInfo(
                    schema_name=schema_str,
                    table_name=table_str,
                    table_type=str(table_type),
                    row_count=count_val,
                )
            )
    return WarehouseArchitectureResponse(
        database_path=str(get_db_path()),
        bronze=buckets["raw"],
        silver=buckets["staging"],
        gold=buckets["marts"],
    )
