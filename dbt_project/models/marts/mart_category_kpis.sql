with items as (
    select * from {{ ref('stg_order_items') }}
),

products as (
    select * from {{ ref('dim_products') }}
),

orders as (
    select
        order_id,
        order_status,
        review_score
    from {{ ref('fct_orders') }}
)

select
    p.product_category_name as category_name,
    count(distinct i.order_id) as total_orders,
    count(*) as items_sold,
    round(sum(i.price), 2) as items_revenue,
    round(sum(i.freight_value), 2) as freight_revenue,
    round(sum(i.item_total_value), 2) as total_revenue,
    round(avg(i.price), 2) as avg_item_price,
    round(avg(o.review_score), 2) as avg_review_score
from items as i
inner join products as p on i.product_id = p.product_id
inner join orders as o on i.order_id = o.order_id
where o.order_status <> 'canceled'
group by p.product_category_name
order by total_revenue desc
