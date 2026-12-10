# InsureCraft — Week 5: Do it again, properly

## The challenge
Your week 3 pipeline was ETL: Python transformed the data before loading it. InsureCraft's platform team wants ELT: load the raw data first, transform it inside the database with dbt, and orchestrate everything with Airflow. Same data, same rules, different architecture. Your output must match week 3 exactly.

**Wednesday 9 December 10:00–17:00.**

## Starting point
Clone checkpoint `cp3-elt-start` into the Airflow and dbt sandbox. Your trainer gives you this week's schema (for example `w5_g1`). The extract and load code from week 3 is already in `dags/insurecraft_etl/elt_tasks.py`.

## Plan
| Slot | Build |
| --- | --- |
| 10:00–11:30 | Finish the DAG in `dags/insurecraft_elt.py`: four extract-and-load tasks; postcodes after policyholders. Trigger it and check the `raw_` tables appear |
| 11:30–14:00 | dbt: finish `stg_claims` and `stg_policyholders` using the macros provided, then build the `claims_summary` mart. Add the tests in `_marts.yml` |
| 14:00–16:00 | Add `dbt_build` and `reconcile` to the DAG. Reconcile against week 3 (`RECONCILE_SCHEMA`). Generate dbt docs and look at the lineage graph |
| 16:00–17:00 | Stretch, then prepare for the showcase on 15 Dec - 10 minutes presentation of the entire project |

## Definition of Done
- [ ] The DAG runs green end to end in the sandbox.
- [ ] `dbt build` passes (a warning about orphan claims is expected: explain it).
- [ ] Reconciliation matches week 3, or you can explain every difference.
- [ ] README updated: how to run it and what changed from week 3.

## Stretch
- Alert on failure: an `on_failure_callback` that tells someone (exercise from the Airflow session).
- An incremental model for payments; a snapshot that tracks policy changes over time.
- Point the week 4 Streamlit dashboard at your dbt-built `claims_summary`.

## Tips
- dbt runs from Airflow through a BashOperator: `cd <dbt dir> && dbt build --profiles-dir .`
- Run `python run_local.py` outside Airflow if you need to debug a step on its own.
- Keep staging models as tables (already configured): views recompute the clean-up inside every join and become very slow.
