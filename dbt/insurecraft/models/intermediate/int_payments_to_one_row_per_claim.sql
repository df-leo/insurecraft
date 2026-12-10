-- SELECT * FROM {{ref('stg_claim_payments')}}
-- keep in mind that every other table was 1 row per something, eg. 1 row per claim, 1 row per postcode, 1 row per policy, 
-- this was multiple payment rows for the same claim
with one_row_per_claim_id AS (
    SELECT claim_id, ROUND(SUM(amount), 2) AS total_paid, COUNT(*) AS payment_count  
        FROM {{ref('stg_claim_payments')}}   -- from the staged table in our database 
        WHERE claim_id IS NOT NULL
        GROUP BY claim_id)
SELECT COUNT(*) FROM one_row_per_claim_id