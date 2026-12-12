with source as (
    select * from {{ source('raw_olist', 'customers') }}
),

cleaned as (
    select
        trim(cast(customer_id as varchar)) as customer_id,
        trim(cast(customer_unique_id as varchar)) as customer_unique_id,
        lpad(trim(cast(customer_zip_code_prefix as varchar)), 5, '0') as customer_zip_code_prefix,
        lower(trim(cast(customer_city as varchar))) as customer_city,
        upper(trim(cast(customer_state as varchar))) as customer_state
    from source
    where customer_id is not null
),

deduped as (
    select *
    from cleaned
    qualify row_number() over (
        partition by customer_id
        order by customer_unique_id
    ) = 1
)

select * from deduped
