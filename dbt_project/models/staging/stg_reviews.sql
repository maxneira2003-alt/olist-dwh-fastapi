with source as (
    select * from {{ source('raw_olist', 'reviews') }}
),

cleaned as (
    select
        trim(cast(review_id as varchar)) || '-' || trim(cast(order_id as varchar)) as review_sk,
        trim(cast(review_id as varchar)) as review_id,
        trim(cast(order_id as varchar)) as order_id,
        try_cast(review_score as integer) as review_score,
        nullif(trim(cast(review_comment_title as varchar)), '') as review_comment_title,
        nullif(trim(cast(review_comment_message as varchar)), '') as review_comment_message,
        try_cast(review_creation_date as timestamp) as review_created_at,
        try_cast(review_answer_timestamp as timestamp) as review_answered_at
    from source
    where review_id is not null and order_id is not null
),

deduped as (
    select *
    from cleaned
    qualify row_number() over (
        partition by review_id, order_id
        order by review_answered_at desc nulls last, review_created_at desc nulls last
    ) = 1
)

select * from deduped
