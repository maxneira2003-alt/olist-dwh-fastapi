with source as (
    select * from {{ source('raw_olist', 'orders') }}
),

cleaned as (
    select
        trim(cast(order_id as varchar)) as order_id,
        trim(cast(customer_id as varchar)) as customer_id,
        lower(trim(cast(order_status as varchar))) as order_status,
        try_cast(order_purchase_timestamp as timestamp) as purchased_at,
        cast(try_cast(order_purchase_timestamp as timestamp) as date) as order_date,
        try_cast(order_approved_at as timestamp) as approved_at,
        try_cast(order_delivered_carrier_date as timestamp) as delivered_carrier_at,
        try_cast(order_delivered_customer_date as timestamp) as delivered_customer_at,
        try_cast(order_estimated_delivery_date as timestamp) as estimated_delivery_at
    from source
    where order_id is not null
),

deduped as (
    select *
    from cleaned
    qualify row_number() over (
        partition by order_id
        order by purchased_at desc nulls last
    ) = 1
)

select * from deduped
