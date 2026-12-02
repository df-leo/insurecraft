# InsureCraft — Week 4: Scale and show

## The question
InsureCraft's head of claims wants to know where claims get stuck. The answer is in the claim events log: every status change and every handler action on every claim, about 3 million rows. That is too much to work with comfortably in pandas, so you will use PySpark on Databricks, bring a small summary back to Postgres, and show it in a Streamlit dashboard.

**Wednesday 2 December, 09:00–12:00 and 13:00–15:00. Presentations Thursday 3 December, 10:00–12:00.**

## 09:00–09:15 · Start from the reference
Your group has changed. Clone checkpoint `cp1-etl`, set up `.env` with this week's schema (for example `w4_g3`), and run `python main.py`. You now have a working `claims_summary` and `data/processed/claims_summary.csv`.

## 09:15–12:00 · PySpark on Databricks Free Edition
1. In Catalog Explorer, create a volume (for example `workspace.default.insurecraft`).
2. Upload the eight `claim_events_YYYY.parquet` files into a folder called `claim_events`, and upload `claims_summary.csv`.
3. Import `notebooks/claim_stage_bottlenecks.py` (Workspace > Import > File). One person's workspace hosts it; the group works on it together.
4. Work through the notebook: clean the events, work out the time each claim spent in each status, join your summary, and aggregate by region, peril, status and year.
5. The last cell writes `stage_bottlenecks.csv` to your volume. Download it into `data/processed/`.

Reading the statuses: `Notified` means waiting to be assessed, `Assessed` means waiting for a decision, `Approved` means waiting to be paid.

Free Edition has a daily usage limit. Avoid re-running the whole notebook repeatedly; re-run only the cell you changed.

## 13:00–13:30 · Back into Postgres
`python load_aggregate.py` loads `stage_bottlenecks` into your schema using the load function from week 3.

## 13:30–15:00 · Streamlit
Build a dashboard (`streamlit run app/streamlit_app.py`) with at least: headline numbers, where claims get stuck, claims over time and a map. Run it locally; never deploy it with database credentials inside. Then prepare your presentation.

## Thursday presentations (10 minutes plus 5 for questions)
You are InsureCraft's data team reporting to claims leadership. Cover:
1. What you built, in one diagram.
2. One insight, backed by a number from your own output.
3. The data quality problems you found and how you handled each.
4. What you would do next.

Assessed with the presentation rubric (`presentation_rubric.md`).

## Export the notebook
Before you finish, export the notebook (File > Export > Source file) into your repository so your work is not trapped in one person's workspace.
