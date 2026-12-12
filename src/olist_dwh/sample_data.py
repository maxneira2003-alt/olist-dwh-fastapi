"""Generador sintetico determinista compatible con el esquema CSV de Olist."""

from __future__ import annotations

import argparse
import logging
import random
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from olist_dwh.config import (
    DEFAULT_NUM_ORDERS,
    DEFAULT_SEED,
    DEFAULT_SPAN_DAYS,
    OLIST_CSV_TABLES,
    RAW_DATA_DIR,
)

LOGGER = logging.getLogger(__name__)

_BRAZIL_LOCATIONS: list[tuple[str, str, str]] = [
    ("sao paulo", "SP", "01310"),
    ("rio de janeiro", "RJ", "20040"),
    ("belo horizonte", "MG", "30130"),
    ("porto alegre", "RS", "90010"),
    ("curitiba", "PR", "80010"),
    ("florianopolis", "SC", "88010"),
    ("salvador", "BA", "40020"),
    ("brasilia", "DF", "70040"),
    ("recife", "PE", "50010"),
    ("fortaleza", "CE", "60025"),
    ("campinas", "SP", "13010"),
    ("goiania", "GO", "74015"),
]

_PRODUCT_CATEGORIES: list[tuple[str, float, float]] = [
    ("beleza_saude", 45.0, 260.0),
    ("informatica_acessorios", 80.0, 620.0),
    ("cama_mesa_banho", 55.0, 310.0),
    ("relogios_presentes", 95.0, 540.0),
    ("esporte_lazer", 60.0, 390.0),
    ("moveis_decoracao", 75.0, 480.0),
    ("utilidades_domesticas", 35.0, 220.0),
    ("telefonia", 65.0, 420.0),
    ("automotivo", 70.0, 380.0),
    ("brinquedos", 40.0, 210.0),
    ("ferramentas_jardim", 50.0, 290.0),
    ("perfumaria", 60.0, 280.0),
]

_PAYMENT_TYPES: list[str] = ["credit_card", "boleto", "voucher", "debit_card"]
_PAYMENT_WEIGHTS: list[float] = [0.72, 0.19, 0.06, 0.03]


def _fmt_ts(dt: datetime | None) -> str | None:
    """Formatea timestamp en formato estandar Olist (YYYY-MM-DD HH:MM:SS)."""
    if dt is None:
        return None
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def generate_olist_sample_data(
    output_dir: Path = RAW_DATA_DIR,
    num_orders: int = DEFAULT_NUM_ORDERS,
    span_days: int = DEFAULT_SPAN_DAYS,
    seed: int = DEFAULT_SEED,
    start_date: str = "2025-09-01",
) -> dict[str, int]:
    """Genera los 6 CSV de Olist con datos realistas y casos borde controlados."""
    if num_orders <= 0:
        raise ValueError("num_orders debe ser mayor que 0.")
    if span_days <= 0:
        raise ValueError("span_days debe ser mayor que 0.")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    base_dt = datetime.strptime(start_date, "%Y-%m-%d")

    # 1. Catalogo de productos (con ~3% de categoria nula para probar limpieza)
    num_products = max(60, min(250, num_orders // 2))
    product_rows: list[dict[str, object]] = []
    product_price_bounds: dict[str, tuple[float, float]] = {}

    for idx in range(1, num_products + 1):
        product_id = f"prod_{idx:05d}"
        cat_name, min_p, max_p = rng.choice(_PRODUCT_CATEGORIES)
        raw_cat: str | None = None if rng.random() < 0.03 else cat_name
        product_price_bounds[product_id] = (min_p, max_p)
        product_rows.append(
            {
                "product_id": product_id,
                "product_category_name": raw_cat,
                "product_name_lenght": rng.randint(24, 62),
                "product_description_lenght": rng.randint(180, 1400),
                "product_photos_qty": rng.randint(1, 6),
                "product_weight_g": rng.randint(150, 8500),
                "product_length_cm": rng.randint(16, 65),
                "product_height_cm": rng.randint(4, 45),
                "product_width_cm": rng.randint(11, 50),
            }
        )

    product_ids = [str(row["product_id"]) for row in product_rows]
    seller_ids = [f"seller_{idx:04d}" for idx in range(1, 45)]

    # Pool de clientes unicos (algunos clientes repiten compra)
    unique_customer_pool = max(30, int(num_orders * 0.88))
    unique_profiles: list[tuple[str, str, str, str]] = []
    for idx in range(1, unique_customer_pool + 1):
        city, state, zip_prefix = rng.choice(_BRAZIL_LOCATIONS)
        # Introduce espacios/mayusculas ocasionales para validar normalizacion en staging
        if idx % 17 == 0:
            city = f"  {city.upper()} "
        unique_profiles.append((f"cuniq_{idx:06d}", city, state, zip_prefix))

    customer_rows: list[dict[str, object]] = []
    order_rows: list[dict[str, object]] = []
    item_rows: list[dict[str, object]] = []
    payment_rows: list[dict[str, object]] = []
    review_rows: list[dict[str, object]] = []

    for idx in range(1, num_orders + 1):
        order_id = f"ord_{idx:06d}"
        customer_id = f"cust_{idx:06d}"
        c_unique_id, city, state, zip_prefix = rng.choice(unique_profiles)

        customer_rows.append(
            {
                "customer_id": customer_id,
                "customer_unique_id": c_unique_id,
                "customer_zip_code_prefix": zip_prefix,
                "customer_city": city,
                "customer_state": state,
            }
        )

        # Fecha de compra distribuida a lo largo de span_days
        offset_days = rng.randint(0, span_days - 1)
        offset_seconds = rng.randint(0, 86399)
        purchase_dt = base_dt + timedelta(days=offset_days, seconds=offset_seconds)
        estimated_dt = purchase_dt + timedelta(days=rng.randint(8, 22))

        roll_status = rng.random()
        if roll_status < 0.86:
            status = "delivered"
        elif roll_status < 0.92:
            status = "canceled"
        elif roll_status < 0.96:
            status = "shipped"
        elif roll_status < 0.98:
            status = "processing"
        else:
            status = "invoiced"

        approved_dt: datetime | None = purchase_dt + timedelta(hours=rng.randint(1, 24))
        carrier_dt: datetime | None = None
        delivered_dt: datetime | None = None
        is_late = False

        if status == "delivered":
            carrier_dt = approved_dt + timedelta(days=rng.randint(1, 4))
            if rng.random() < 0.14:
                # Caso borde controlado: entrega atrasada
                delivered_dt = estimated_dt + timedelta(days=rng.randint(1, 9))
                is_late = True
            else:
                lead_days = rng.randint(3, max(4, (estimated_dt - purchase_dt).days))
                delivered_dt = purchase_dt + timedelta(days=lead_days)
                if delivered_dt > estimated_dt:
                    delivered_dt = estimated_dt - timedelta(hours=rng.randint(2, 36))
        elif status == "shipped":
            carrier_dt = approved_dt + timedelta(days=rng.randint(1, 3))
        elif status == "canceled" and rng.random() < 0.4:
            approved_dt = None

        order_rows.append(
            {
                "order_id": order_id,
                "customer_id": customer_id,
                "order_status": status,
                "order_purchase_timestamp": _fmt_ts(purchase_dt),
                "order_approved_at": _fmt_ts(approved_dt),
                "order_delivered_carrier_date": _fmt_ts(carrier_dt),
                "order_delivered_customer_date": _fmt_ts(delivered_dt),
                "order_estimated_delivery_date": _fmt_ts(estimated_dt),
            }
        )

        # Items de la orden (1 a 3 items)
        n_items = rng.choices([1, 2, 3], weights=[0.76, 0.18, 0.06], k=1)[0]
        order_total = 0.0
        for item_seq in range(1, n_items + 1):
            prod_id = rng.choice(product_ids)
            min_p, max_p = product_price_bounds[prod_id]
            price = round(rng.uniform(min_p, max_p), 2)
            freight = round(rng.uniform(11.0, 48.0), 2)
            order_total += price + freight
            ship_limit = purchase_dt + timedelta(days=rng.randint(4, 7))
            item_rows.append(
                {
                    "order_id": order_id,
                    "order_item_id": item_seq,
                    "product_id": prod_id,
                    "seller_id": rng.choice(seller_ids),
                    "shipping_limit_date": _fmt_ts(ship_limit),
                    "price": price,
                    "freight_value": freight,
                }
            )

        # Pagos (ocasionalmente divididos en 2 metodos: ej. voucher + credit_card)
        order_total = round(order_total, 2)
        primary_type = rng.choices(_PAYMENT_TYPES, weights=_PAYMENT_WEIGHTS, k=1)[0]
        if rng.random() < 0.10 and order_total > 40.0:
            voucher_amt = round(min(25.0, order_total * 0.25), 2)
            remainder_amt = round(order_total - voucher_amt, 2)
            payment_rows.append(
                {
                    "order_id": order_id,
                    "payment_sequential": 1,
                    "payment_type": "credit_card",
                    "payment_installments": rng.randint(1, 6),
                    "payment_value": remainder_amt,
                }
            )
            payment_rows.append(
                {
                    "order_id": order_id,
                    "payment_sequential": 2,
                    "payment_type": "voucher",
                    "payment_installments": 1,
                    "payment_value": voucher_amt,
                }
            )
        else:
            installments = rng.randint(1, 10) if primary_type == "credit_card" else 1
            payment_rows.append(
                {
                    "order_id": order_id,
                    "payment_sequential": 1,
                    "payment_type": primary_type,
                    "payment_installments": installments,
                    "payment_value": order_total,
                }
            )

        # Resena realista (95% de ordenes reciben resena)
        if rng.random() < 0.95:
            if status == "canceled":
                score = rng.choices([1, 2, 3], weights=[0.65, 0.25, 0.10], k=1)[0]
                comment = "Pedido cancelado antes de la entrega."
            elif is_late:
                score = rng.choices(
                    [1, 2, 3, 4], weights=[0.35, 0.30, 0.25, 0.10], k=1
                )[0]
                comment = "Producto correcto pero llego con atraso."
            else:
                score = rng.choices(
                    [5, 4, 3, 2, 1], weights=[0.62, 0.22, 0.09, 0.04, 0.03], k=1
                )[0]
                comment = (
                    "Entrega rapida y conforme."
                    if score >= 4
                    else "Experiencia regular."
                )

            ref_dt = delivered_dt or (purchase_dt + timedelta(days=10))
            creation_dt = ref_dt + timedelta(days=1)
            answer_dt = creation_dt + timedelta(days=rng.randint(1, 3))
            review_rows.append(
                {
                    "review_id": f"rev_{idx:06d}",
                    "order_id": order_id,
                    "review_score": score,
                    "review_comment_title": f"Evaluacion {score}/5",
                    "review_comment_message": comment,
                    "review_creation_date": _fmt_ts(creation_dt),
                    "review_answer_timestamp": _fmt_ts(answer_dt),
                }
            )

    datasets: dict[str, pd.DataFrame] = {
        "orders": pd.DataFrame(order_rows),
        "order_items": pd.DataFrame(item_rows),
        "customers": pd.DataFrame(customer_rows),
        "products": pd.DataFrame(product_rows),
        "payments": pd.DataFrame(payment_rows),
        "reviews": pd.DataFrame(review_rows),
    }

    counts: dict[str, int] = {}
    for table_name, filename in OLIST_CSV_TABLES.items():
        df = datasets[table_name]
        csv_path = output_dir / filename
        df.to_csv(csv_path, index=False, encoding="utf-8")
        counts[table_name] = len(df)
        LOGGER.info("Generado %s (%d filas)", csv_path.name, len(df))

    return counts


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Genera datos sinteticos compatibles con el esquema CSV de Olist."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=RAW_DATA_DIR,
        help="Directorio de salida para los 6 archivos CSV.",
    )
    parser.add_argument(
        "--num-orders",
        type=int,
        default=DEFAULT_NUM_ORDERS,
        help="Cantidad de ordenes sinteticas a generar.",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=DEFAULT_SPAN_DAYS,
        help="Ventana temporal en dias cubierta por las ordenes.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help="Semilla aleatoria para reproducibilidad.",
    )
    return parser


def main() -> None:
    """Punto de entrada CLI para generar el dataset sintetico Olist."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s"
    )
    args = _build_parser().parse_args()
    counts = generate_olist_sample_data(
        output_dir=args.output_dir,
        num_orders=args.num_orders,
        span_days=args.days,
        seed=args.seed,
    )
    total = sum(counts.values())
    LOGGER.info(
        "Dataset sintetico Olist listo en %s (%d filas totales en 6 CSV).",
        args.output_dir,
        total,
    )


if __name__ == "__main__":
    main()
