with source as (
    select * from {{ source('raw_olist', 'products') }}
),

cleaned as (
    select
        trim(cast(product_id as varchar)) as product_id,
        coalesce(
            nullif(lower(trim(cast(product_category_name as varchar))), ''),
            'sin_categoria'
        ) as product_category_name,
        try_cast(product_name_lenght as integer) as product_name_length,
        try_cast(product_description_lenght as integer) as product_description_length,
        try_cast(product_photos_qty as integer) as product_photos_qty,
        try_cast(product_weight_g as double) as product_weight_g,
        try_cast(product_length_cm as double) as product_length_cm,
        try_cast(product_height_cm as double) as product_height_cm,
        try_cast(product_width_cm as double) as product_width_cm
    from source
    where product_id is not null
),

deduped as (
    select *
    from cleaned
    qualify row_number() over (
        partition by product_id
        order by product_category_name
    ) = 1
)

select * from deduped
