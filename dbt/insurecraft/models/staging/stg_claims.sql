with source as (SELECT * FROM  {{source('insurecraft_raw', 'raw_claims')}}), 
    remove_duplicates AS (SELECT DISTINCT * FROM source), 
    trimmed_whitespace AS (
        SELECT
        -- CASE is like if statements, the else nullifies anything left over (even though this is the SQL default even without it), e.g. unknown, ?, "" 
            case lower(trim(peril))   
                when 'escape of water' then 'Escape of water'
                when 'storm' then 'Storm'
                when 'flood'then 'Flood'
                when 'theft' then 'Theft'
                when 'fire' then 'Fire'
                when 'accidental damage' then 'Accidental damage'
                when 'subsidence' then 'Subsidence'
                else null
            end as peril,
            case lower(trim(status))
                when 'open' then 'Open'
                when 'settled' then 'Settled'
                when 'declined' then 'Declined'
                when 'closed' then 'Closed'
                when 'clsd'  then 'Closed'
                when 'reopened' then 'Reopened'
                else null
            end as status,
            claim_id,
            policy_id,
            loss_date,
            reported_date,
            closed_date,
            claim_type
        FROM remove_duplicates),
    filter_to_correct_peril_status AS (
        SELECT 
            * FROM trimmed_whitespace 
                WHERE peril IS NOT NULL 
                    AND status IS NOT NULL), -- use single quotation for sql filtering, capitalise Unknown because we uppercased it in the earlier CTE
    drop_rows AS (SELECT * FROM filter_to_correct_peril_status WHERE loss_date IS NOT NULL AND reported_date IS NOT NULL),
    drop_rows_again AS (SELECT * FROM drop_rows WHERE reported_date >= loss_date),  -- ONLY keep rows where the customer reported their claim AFTER the incident ocurred
    cleaned AS (
        SELECT 
            loss_date::DATE,   -- Just cast all 3 date columns to DATE
            reported_date::DATE, 
            closed_date::DATE,
            peril, 
            status,  
            claim_id, 
            policy_id,  
            claim_type    -- we choose to drop the descriptions column
        FROM drop_rows_again)
SELECT * FROM cleaned
