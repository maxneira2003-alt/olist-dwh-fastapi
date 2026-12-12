with orders as (
    select * from {{ ref('stg_orders') }}
),

items_agg as (
    select
        order_id,
        count(*) as items_count,
        round(sum(price), 2) as items_amount,
        round(sum(freight_value), 2) as freight_amount,
        round(sum(item_total_value), 2) as order_gross_amount,
        arg_min(product_id, order_item_id) as primary_product_id
    from {{ ref('stg_order_items') }}
    group by order_id
),

payments_agg as (
    select
        order_id,
        round(sum(payment_value), 2) as payment_total,
        max(payment_installments) as max_installments,
        arg_max(payment_type, payment_value) as primary_payment_type
    from {{ ref('stg_payments') }}
    group by order_id
),

reviews_agg as (
    select
        order_id,
        round(avg(review_score), 2) as review_score,
        count(*) as reviews_count
    from {{ ref('stg_reviews') }}
    group by order_id
),

customers as (
    select
        customer_id,
        customer_city,
        customer_state
    from {{ ref('dim_customers') }}
)

select
    o.order_id,
    o.customer_id,
    c.customer_city,
    c.customer_state,
    o.order_status,
    o.order_date,
    o.purchased_at,
    o.approved_at,
    o.delivered_carrier_at,
    o.delivered_customer_at,
    o.estimated_delivery_at,
    coalesce(i.items_count, 0) as items_count,
    coalesce(i.items_amount, 0.0) as items_amount,
    coalesce(i.freight_amount, 0.0) as freight_amount,
    round(coalesce(i.order_gross_amount, p.payment_total, 0.0), 2) as total_amount,
    i.primary_product_id,
    coalesce(p.primary_payment_type, 'desconocido') as primary_payment_type,
    coalesce(p.max_installments, 1) as max_installments,
    r.review_score,
    coalesce(r.reviews_count, 0) as reviews_count,
    case
        when o.delivered_customer_at is not null
        then round(date_diff('hour', o.purchased_at, o.delivered_customer_at) / 24.0, 2)
        else null
    end as delivery_days,
    case
        when o.delivered_customer_at is not null
            and o.estimated_delivery_at is not null
            and o.delivered_customer_at > o.estimated_delivery_at
        then true
        else false
    end as is_late_delivery
from orders as o
left join items_agg as i on o.order_id = i.order_id
left join payments_agg as p on o.order_id = p.order_id
left join reviews_agg as r on o.order_id = r.order_id
left join customers as c on o.customer_id = c.customer_id
