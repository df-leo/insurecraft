{#
  One row per valid claim: the same table you built in Python in week 3, now in SQL.
  Build it from ref('stg_claims'), ref('stg_claim_payments'), ref('stg_policyholders') and ref('stg_postcodes').

  Columns, in this order:
    claim_id, policy_ref, product, claim_type, peril, region, local_authority, latitude, longitude,
    loss_date, reported_date, days_to_report, status, days_open, total_paid, payment_count

  Hints:
    policy_ref: 'PH-' || left(encode(sha256(convert_to('{{ env_var("PSEUDONYM_SALT") }}' || policy_id, 'UTF8')), 'hex'), 12)
    as-of date for open claims: '{{ var("as_of_date") }}'::date
    In Postgres, date minus date gives a whole number of days.
    Claims whose policy is missing from the export are excluded (as in week 3).

  This is a Jinja comment on purpose: dbt would run the {{ }} hints above inside an ordinary -- comment,
  and put your salt into the compiled SQL and the logs.
#}

--importing cleaned data from staging layer
with claims as (
    select * from {{ ref('stg_claims') }}
),

policyholders as (
    select * from {{ ref('stg_policyholders') }}
),

postcodes as (
    select * from {{ ref('stg_postcodes') }}
),

--aggregate payments to one row per claim to avoid duplicates
payments as (
    select
        claim_id,
        sum(amount) as total_paid,
        count(*) as payment_count
    from {{ ref('stg_claim_payments') }}
    group by claim_id
)

select
    --selecting the columns in order asked
    claims.claim_id,
    --pseudomise using hint 
    'PH-' || left(
        encode(
            sha256(convert_to(
                '{{ env_var("PSEUDONYM_SALT") }}' 
                || claims.policy_id, 'UTF8'
            )), 'hex'
        ), 12
    ) as policy_ref,
    policyholders.product,
    claims.claim_type,
    claims.peril,
    postcodes.region,
    postcodes.local_authority,
    postcodes.latitude,
    postcodes.longitude,
    claims.loss_date,
    claims.reported_date,
    claims.reported_date - claims.loss_date as days_to_report,
    claims.status,
    case
        when claims.status in ('Settled', 'Declined', 'Closed') and claims.closed_date is not null
            then claims.closed_date - claims.reported_date
        else '{{ var("as_of_date") }}'::date --as of date times using hint
            - claims.reported_date
    end as days_open,
    --replacing null values with zero for total paid and payment count
    coalesce(payments.total_paid, 0) as total_paid,
    coalesce(payments.payment_count, 0) as payment_count

from claims
--joins 
inner join policyholders using (policy_id) --Claims whose policy is missing from the export are excluded so using inner join
left join postcodes using (postcode)
left join payments using (claim_id)

order by claims.claim_id
