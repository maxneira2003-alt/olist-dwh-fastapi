with products as (
    select * from {{ ref('stg_products') }}
)

select
    product_id,
    product_category_name,
    product_name_length,
    product_description_length,
    product_photos_qty,
    product_weight_g,
    product_length_cm,
    product_height_cm,
    product_width_cm,
    round(
        coalesce(product_length_cm, 0.0)
        * coalesce(product_height_cm, 0.0)
        * coalesce(product_width_cm, 0.0),
        2
    ) as product_volume_cm3
from products
