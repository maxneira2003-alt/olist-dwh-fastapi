"""Modelos Pydantic para las respuestas JSON de la API REST Olist DWH."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Estado operativo de la API y conectividad con DuckDB."""

    status: str = Field(..., description="Estado general del servicio ('ok').")
    database_path: str = Field(..., description="Ruta del archivo DuckDB consultado.")
    marts_tables: list[str] = Field(
        ..., description="Tablas disponibles en el esquema marts."
    )
    total_orders: int = Field(
        ..., description="Cantidad de ordenes en marts.fct_orders."
    )


class SummaryKPIResponse(BaseModel):
    """KPIs globales de negocio sobre el periodo consultado."""

    start_date: date | None = Field(
        None, description="Fecha inicial del filtro aplicado (si corresponde)."
    )
    end_date: date | None = Field(
        None, description="Fecha final del filtro aplicado (si corresponde)."
    )
    total_orders: int = Field(..., description="Total de ordenes en el periodo.")
    delivered_orders: int = Field(..., description="Ordenes con estado delivered.")
    canceled_orders: int = Field(..., description="Ordenes con estado canceled.")
    total_revenue: float = Field(..., description="Ingresos totales (precio + flete).")
    avg_ticket: float = Field(..., description="Ticket promedio por orden.")
    late_delivery_pct: float = Field(
        ..., description="Porcentaje de ordenes entregadas con atraso (0 a 100)."
    )
    avg_review_score: float | None = Field(
        None, description="Calificacion promedio de resenas (escala 1 a 5)."
    )


class DailyKPIItem(BaseModel):
    """Registro diario de indicadores desde marts.mart_daily_kpis."""

    order_date: date
    total_orders: int
    delivered_orders: int
    canceled_orders: int
    total_revenue: float
    avg_ticket: float
    late_deliveries: int
    late_delivery_pct: float
    avg_review_score: float | None = None


class DailyKPIListResponse(BaseModel):
    """Serie temporal de KPIs diarios."""

    count: int
    items: list[DailyKPIItem]


class OrderItem(BaseModel):
    """Detalle analitico de una orden desde marts.fct_orders."""

    order_id: str
    customer_id: str
    customer_city: str | None = None
    customer_state: str | None = None
    order_status: str
    order_date: date
    items_count: int
    items_amount: float
    freight_amount: float
    total_amount: float
    primary_payment_type: str
    review_score: float | None = None
    delivery_days: float | None = None
    is_late_delivery: bool


class OrderListResponse(BaseModel):
    """Respuesta paginada del listado de ordenes."""

    total_matching: int = Field(
        ..., description="Total de ordenes que cumplen los filtros antes de paginar."
    )
    limit: int
    offset: int
    items: list[OrderItem]


class CategoryRankingItem(BaseModel):
    """Metricas agregadas de ingresos y volumen por categoria de producto."""

    category_name: str
    total_orders: int
    items_sold: int
    items_revenue: float
    freight_revenue: float
    total_revenue: float
    avg_item_price: float
    avg_review_score: float | None = None


class CategoryRankingResponse(BaseModel):
    """Ranking de categorias principales por ingresos."""

    count: int
    items: list[CategoryRankingItem]


class StateMetricItem(BaseModel):
    """Desempeno comercial y logistico por estado de Brasil."""

    state: str
    state_name: str
    latitude: float
    longitude: float
    total_orders: int
    delivered_orders: int
    total_revenue: float
    avg_ticket: float
    late_delivery_pct: float
    avg_delivery_days: float | None = None
    avg_review_score: float | None = None


class StateMetricResponse(BaseModel):
    """Distribucion geografica de ventas y entregas por estado."""

    count: int
    items: list[StateMetricItem]


class PaymentMethodItem(BaseModel):
    """Participacion de cada medio de pago principal."""

    payment_type: str
    total_orders: int
    total_revenue: float
    share_pct: float
    avg_ticket: float
    avg_installments: float


class PaymentSummaryResponse(BaseModel):
    """Resumen por medio de pago."""

    count: int
    items: list[PaymentMethodItem]


class LayerTableInfo(BaseModel):
    """Metadatos de una tabla o vista dentro del Data Warehouse."""

    schema_name: str
    table_name: str
    table_type: str
    row_count: int


class WarehouseArchitectureResponse(BaseModel):
    """Inventario en vivo de las capas Bronce (raw), Plata (staging) y Oro (marts)."""

    database_path: str
    bronze: list[LayerTableInfo]
    silver: list[LayerTableInfo]
    gold: list[LayerTableInfo]
