-- TODO: a singular test returns the rows that BREAK a rule. dbt fails the test if any rows come back.
-- Return claims from claims_summary where days_to_report or days_open is negative.

select claims
from {{ ref('claims_summary') }}
where days_to_report < 0 or days_open < 0