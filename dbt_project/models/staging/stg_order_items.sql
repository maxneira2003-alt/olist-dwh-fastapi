with source as (
    select * from {{ source('raw_olist', 'order_items') }}
),

cleaned as (
    select
        trim(cast(order_id as varchar)) || '-' || cast(try_cast(order_item_id as integer) as varchar) as order_item_sk,
        trim(cast(order_id as varchar)) as order_id,
        try_cast(order_item_id as integer) as order_item_id,
        trim(cast(product_id as varchar)) as product_id,
        trim(cast(seller_id as varchar)) as seller_id,
        try_cast(shipping_limit_date as timestamp) as shipping_limit_at,
        coalesce(try_cast(price as double), 0.0) as price,
        coalesce(try_cast(freight_value as double), 0.0) as freight_value,
        round(
            coalesce(try_cast(price as double), 0.0)
            + coalesce(try_cast(freight_value as double), 0.0),
            2
        ) as item_total_value
    from source
    where order_id is not null and order_item_id is not null
),

deduped as (
    select *
    from cleaned
    qualify row_number() over (
        partition by order_id, order_item_id
        order by shipping_limit_at desc nulls last
    ) = 1
)

select * from deduped
