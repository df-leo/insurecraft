{#
  One row per policy: rebuild clean_policyholders() from week 3 in SQL.
  Macros that already exist (see macros/): {{ tidy('product') }} and {{ normalise_postcode('postcode') }}.
  Put the name of the column you want to clean inside the brackets.
  raw_policyholders has a _source_row column: use it to keep the FIRST row for each policy_id.
  Output columns: policy_id, product, postcode. Names and dates of birth must not leave this model.

  This hint is a Jinja comment on purpose: dbt would run the macros inside an ordinary -- comment.
#}

-- implement the macro 'normalise_postcode.sql' here and 'tidy.sql'

with source as (select distinct * from {{ source('insurecraft_raw', 'raw_policyholders') }}),
cleaned as (
    select
        upper(trim(policy_id)) as policy_id,
        case lower(trim(product))
            when 'buildings'            then 'Buildings'
            when 'contents'             then 'Contents'
            when 'buildings & contents' then 'Buildings & Contents'
            when 'buildings and contents' then 'Buildings & Contents'
            else null
        end as product,
        case
            when upper(replace(postcode, ' ', '')) ~ '^[A-Z]{1,2}[0-9][A-Z0-9]?[0-9][A-Z]{2}$'
            then left(upper(replace(postcode, ' ', '')), length(upper(replace(postcode, ' ', ''))) - 3)
                 || ' '
                 || right(upper(replace(postcode, ' ', '')), 3)
            else null
        end as postcode,

        start_date
    from source),
deduplicated as (
    select *,
           row_number() over (partition by policy_id order by policy_id) as rn
    from cleaned)
select
    policy_id,
    product,
    postcode,
    start_date
from deduplicated
where rn = 1
