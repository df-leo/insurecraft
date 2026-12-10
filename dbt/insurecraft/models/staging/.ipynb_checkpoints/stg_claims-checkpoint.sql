-- Valid claims: rebuild clean_claims() from week 3 in SQL. The peril mapping is done for you.
with source as (
    select distinct * from {{ source('insurecraft_raw', 'raw_claims') }}   -- removes exact duplicate rows
),

standardised as (
    select
        claim_id,
        policy_id,
        loss_date::date      as loss_date,
        reported_date::date  as reported_date,
        closed_date::date    as closed_date,
        case lower({{ tidy('peril') }})
            when 'escape of water'   then 'Escape of water'
            when 'storm'             then 'Storm'
            when 'flood'             then 'Flood'
            when 'theft'             then 'Theft'
            when 'fire'              then 'Fire'
            when 'accidental damage' then 'Accidental damage'
            when 'subsidence'        then 'Subsidence'
        end as peril,
        claim_type,
        status,  -- TODO: map to Open / Settled / Declined / Closed / Reopened the same way ('clsd' means Closed)
        description
    from source
)

-- TODO: keep only valid claims (same rules as week 3), then keep one row per claim_id
select * from standardised
