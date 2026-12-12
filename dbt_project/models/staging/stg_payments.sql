with source as (
    select * from {{ source('raw_olist', 'payments') }}
),

cleaned as (
    select
        trim(cast(order_id as varchar)) || '-' || cast(try_cast(payment_sequential as integer) as varchar) as payment_sk,
        trim(cast(order_id as varchar)) as order_id,
        try_cast(payment_sequential as integer) as payment_sequential,
        lower(trim(cast(payment_type as varchar))) as payment_type,
        coalesce(try_cast(payment_installments as integer), 1) as payment_installments,
        coalesce(try_cast(payment_value as double), 0.0) as payment_value
    from source
    where order_id is not null and payment_sequential is not null
),

deduped as (
    select *
    from cleaned
    qualify row_number() over (
        partition by order_id, payment_sequential
        order by payment_value desc
    ) = 1
)

select * from deduped
