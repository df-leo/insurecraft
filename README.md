# InsureCraft ETL — week 3 reference (cp1)
- Python ETL: `claims_ops` (Postgres) + `policyholders.csv` + postcodes.io → `claims_summary` in your schema.
- Set up `.env` from `.env.example`, put `policyholders.csv` in `data/`, then `pip install -r requirements.txt`, `pytest`, `python main.py`.
- Cleaning rules are documented in `src/insurecraft_etl/transform.py`. Week 4 groups start from here.
