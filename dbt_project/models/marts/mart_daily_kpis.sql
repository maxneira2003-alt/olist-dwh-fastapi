with orders as (
    select * from {{ ref('fct_orders') }}
)

select
    order_date,
    count(*) as total_orders,
    sum(case when order_status = 'delivered' then 1 else 0 end) as delivered_orders,
    sum(case when order_status = 'canceled' then 1 else 0 end) as canceled_orders,
    round(sum(total_amount), 2) as total_revenue,
    round(avg(total_amount), 2) as avg_ticket,
    sum(case when order_status = 'delivered' and is_late_delivery then 1 else 0 end) as late_deliveries,
    round(
        coalesce(
            100.0
            * sum(case when order_status = 'delivered' and is_late_delivery then 1 else 0 end)
            / nullif(sum(case when order_status = 'delivered' then 1 else 0 end), 0),
            0.0
        ),
        2
    ) as late_delivery_pct,
    round(avg(review_score), 2) as avg_review_score
from orders
group by order_date
order by order_date
