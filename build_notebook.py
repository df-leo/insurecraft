"""Generate the Databricks notebook from spark_jobs/stage_bottlenecks.py so the two never drift.

    python build_notebook.py   ->  notebooks/claim_stage_bottlenecks.py (Databricks source format)

Import it in Databricks: Workspace > Import > File, choose the .py file.
"""
from pathlib import Path

here = Path(__file__).parent
module = (here / "spark_jobs" / "stage_bottlenecks.py").read_text()
functions = module.split('AS_OF = "2026-10-31 23:59:59"', 1)[1].strip()

SEP = "\n\n# COMMAND ----------\n\n"


def md(text: str) -> str:
    return "\n".join("# MAGIC " + line if line else "# MAGIC" for line in ["%md", *text.strip().splitlines()])


cells = [
    md("""
# InsureCraft: where do claims get stuck?
Week 4 through-line project. Spark reads ~3 million claim events, works out how long each claim spent in every
status, joins your week 3 `claims_summary`, and boils it all down to a few thousand rows for Postgres and Streamlit.

**Before you start:** in Catalog Explorer, create a volume (for example `workspace.default.insurecraft`) and upload
- the eight `claim_events_YYYY.parquet` files into a folder called `claim_events`
- your week 3 `claims_summary.csv` (from `data/processed/`)

Reading the stages: a claim's time *in* a status lasts until the next status change.
`Notified` = waiting to be assessed. `Assessed` = waiting for a decision. `Approved` = waiting to be paid.
"""),
    'dbutils.widgets.text("volume_path", "/Volumes/workspace/default/insurecraft")\n'
    'VOLUME = dbutils.widgets.get("volume_path")\n'
    'AS_OF = "2026-10-31 23:59:59"',
    "from pyspark.sql import DataFrame, Window\nfrom pyspark.sql import functions as F\n\n" + functions,
    md("## 1. Read the raw inputs"),
    'events = spark.read.parquet(f"{VOLUME}/claim_events/")\n'
    'summary = spark.read.csv(f"{VOLUME}/claims_summary.csv", header=True, inferSchema=True)\n'
    'print(f"{events.count():,} events, {summary.count():,} claims in the summary")\n'
    'display(events.limit(10))',
    md("## 2. Clean the events\nHow many duplicates and missing timestamps did you remove? Put the numbers in your presentation."),
    'clean = clean_events(events)\n'
    'print(f"Removed {events.count() - clean.count():,} rows")',
    md("## 3. Time spent in each status"),
    'durations = stage_durations(clean, AS_OF)\ndisplay(durations.limit(20))',
    md("## 4. Aggregate the bottlenecks"),
    'bottlenecks = stage_bottlenecks(durations, summary)\n'
    'print(f"{bottlenecks.count():,} rows")\n'
    'display(bottlenecks)',
    md("## 5. Export for Postgres\nThis writes one small CSV to your volume. Download it from Catalog Explorer into your repo's "
       "`data/processed/` folder, then run `python load_aggregate.py`."),
    'bottlenecks.toPandas().to_csv(f"{VOLUME}/stage_bottlenecks.csv", index=False)\n'
    'print("Written", f"{VOLUME}/stage_bottlenecks.csv")',
    md("## Stretch: handler activity per status\nForward-fill the latest status onto every activity row, then count."),
    'display(activity_by_stage(clean).groupBy("stage").agg(F.avg("activities").alias("avg_activities")))',
]

out = here / "notebooks" / "claim_stage_bottlenecks.py"
out.parent.mkdir(exist_ok=True)
out.write_text("# Databricks notebook source\n" + SEP.join(cells) + "\n")
print(f"Wrote {out}")
