# Databricks notebook source
# MAGIC %md
# MAGIC # InsureCraft: where do claims get stuck?
# MAGIC Week 4 through-line project. Spark reads ~3 million claim events, works out how long each claim spent in every
# MAGIC status, joins your week 3 `claims_summary`, and boils it all down to a few thousand rows for Postgres and Streamlit.
# MAGIC
# MAGIC **Before you start:** in Catalog Explorer, create a volume (for example `workspace.default.insurecraft`) and upload
# MAGIC - the eight `claim_events_YYYY.parquet` files into a folder called `claim_events`
# MAGIC - your `claims_summary.csv` (from `data/processed/`)
# MAGIC
# MAGIC Reading the stages: a claim's time *in* a status lasts until the next status change.
# MAGIC `Notified` = waiting to be assessed. `Assessed` = waiting for a decision. `Approved` = waiting to be paid.
# MAGIC
# MAGIC **Three steps are yours to write, marked TODO.** Each one ends with a check cell. When the check prints ✓, move on.
# MAGIC
# MAGIC **Save your quota.** Free Edition has a daily usage limit. Build and test with **2019 only** (the `data` widget at the top),
# MAGIC re-run only the cell you changed, and switch to **all years** once for the final run.
# MAGIC 2019-only numbers are not the real answer: a claim whose next status change falls in 2020 looks as if it is still waiting.

# COMMAND ----------

dbutils.widgets.text("volume_path", "/Volumes/workspace/default/insurecraft")
dbutils.widgets.dropdown("data", "2019 only", ["2019 only", "all years"])
VOLUME = dbutils.widgets.get("volume_path")
DATA = dbutils.widgets.get("data")
AS_OF = "2026-10-31 23:59:59"

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Read the raw inputs

# COMMAND ----------

events_path = f"{VOLUME}/claim_events/claim_events_2019.parquet" if DATA == "2019 only" else f"{VOLUME}/claim_events/"
events = spark.read.parquet(events_path)
summary = spark.read.csv(f"{VOLUME}/claims_summary.csv", header=True, inferSchema=True)
print(f"Reading: {DATA}")
print(f"{events.count():,} events, {summary.count():,} claims in the summary")
display(events.limit(10))

# COMMAND ----------

# MAGIC %md
# MAGIC The summary should have the same number of claims that `python main.py` loaded this morning. Before you go on, look at the
# MAGIC events: which columns are there, what values does `event_type` take, and what does one claim's history look like?

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Clean the events (TODO 1)
# MAGIC The events log has two problems: some events appear more than once, and some have no timestamp.
# MAGIC
# MAGIC Write `clean_events` so that it returns the events with **each `event_id` only once** and **no missing `event_ts`**.
# MAGIC
# MAGIC *Hints:* duplicate events share an `event_id`. Which DataFrame method removes duplicates based on the columns you choose?
# MAGIC How do you keep only the rows where a column is not null?

# COMMAND ----------

def clean_events(events: DataFrame) -> DataFrame:
    """Drop duplicate events (same event_id) and events with no timestamp."""
    # TODO 1: replace the line below
    return events

# COMMAND ----------

clean = clean_events(events)
removed = events.count() - clean.count()
dupes = clean.count() - clean.select("event_id").distinct().count()
missing_ts = clean.filter(F.col("event_ts").isNull()).count()
assert dupes == 0, f"{dupes:,} duplicate event_ids are still in the data"
assert missing_ts == 0, f"{missing_ts:,} events still have no timestamp"
print(f"✓ Removed {removed:,} rows. Note the number from your all-years run for your presentation.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Time spent in each status
# MAGIC This step is written for you, because it uses a window function. Read it carefully: you will need to explain it on Thursday.
# MAGIC
# MAGIC - Why does it sort each claim's events by time before using `lead`?
# MAGIC - Why is `Closed` not measured?
# MAGIC - What happens to a claim that is still waiting, and why does the as-of date matter?

# COMMAND ----------

def stage_durations(events: DataFrame, as_of: str = AS_OF) -> DataFrame:
    """One row per claim per stage visit, with the days spent there.

    A stage ends when the next status change happens. A claim still sitting in a stage is
    measured up to the as-of date. Closed is terminal, so it is not measured.
    """
    status = events.filter(F.col("event_type") == "status_change")
    w = Window.partitionBy("claim_id").orderBy("event_ts", "event_id")
    status = status.withColumn("next_ts", F.lead("event_ts").over(w)).filter(F.col("status") != "Closed")
    end = F.coalesce(F.col("next_ts"), F.to_timestamp(F.lit(as_of)))
    return status.select(
        "claim_id",
        F.col("status").alias("stage"),
        F.col("event_ts").alias("stage_start"),
        ((F.unix_timestamp(end) - F.unix_timestamp("event_ts")) / 86400).alias("days_in_stage"),
        F.col("next_ts").isNull().alias("still_in_stage"),
    )


durations = stage_durations(clean, AS_OF)
display(durations.limit(20))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4a. Join your claims summary (TODO 2)
# MAGIC Add each claim's `region` and `peril` from `claims_summary` to `durations`.
# MAGIC
# MAGIC - Keep only claims that are in your summary. Week 3 removed invalid claims, and their events should not count.
# MAGIC - Some valid claims have no region, because their postcode could not be found. **Do not drop them:** label their region `Unknown`.
# MAGIC
# MAGIC *Hints:* which two columns do you need from `summary`, apart from `claim_id`? Which join type keeps only the rows that match
# MAGIC on both sides? Which function in `F` replaces a null with a value you choose?

# COMMAND ----------

def join_summary(durations: DataFrame, summary: DataFrame) -> DataFrame:
    """Add region and peril from claims_summary to every stage visit."""
    # TODO 2: replace the line below
    return durations

# COMMAND ----------

joined = join_summary(durations, summary)
needed = {"claim_id", "stage", "stage_start", "days_in_stage", "still_in_stage", "region", "peril"}
missing_cols = needed - set(joined.columns)
assert not missing_cols, f"Missing columns: {sorted(missing_cols)}"
no_peril = joined.filter(F.col("peril").isNull()).count()
assert no_peril == 0, f"{no_peril:,} rows have no peril. Are you keeping claims that are not in claims_summary?"
no_region = joined.filter(F.col("region").isNull()).count()
assert no_region == 0, f"{no_region:,} rows have no region. Label them 'Unknown' instead"
expected_claims = durations.join(summary.select("claim_id"), "claim_id", "left_semi").select("claim_id").distinct().count()
got_claims = joined.select("claim_id").distinct().count()
assert got_claims == expected_claims, f"{got_claims:,} claims after the join, expected {expected_claims:,}. Are you dropping any?"
print(f"✓ {got_claims:,} claims joined")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4b. Aggregate the bottlenecks (TODO 3)
# MAGIC Boil the stage visits down to one row per **region, peril, stage and year the stage started**, with these columns in this order.
# MAGIC `load_aggregate.py` and your dashboard depend on these exact names.
# MAGIC
# MAGIC | Column | Meaning |
# MAGIC | --- | --- |
# MAGIC | `region`, `peril`, `stage` | From the join |
# MAGIC | `year` | The year the stage started |
# MAGIC | `claims` | The number of **different** claims (a claim can enter the same stage more than once) |
# MAGIC | `avg_days` | Average `days_in_stage`, rounded to 1 decimal place |
# MAGIC | `median_days` | Median `days_in_stage`, rounded to 1 decimal place |
# MAGIC | `p90_days` | 90th percentile of `days_in_stage`, rounded to 1 decimal place |
# MAGIC | `still_in_stage` | How many of these stage visits are still open |
# MAGIC
# MAGIC Sort by `region`, `peril`, `stage`, `year`.
# MAGIC
# MAGIC *Hints:* `F.year()` gets the year from a timestamp. `F.percentile_approx("days_in_stage", 0.5)` gives a median.
# MAGIC `still_in_stage` is true or false: how can you add those up?

# COMMAND ----------

def aggregate_bottlenecks(joined: DataFrame) -> DataFrame:
    """One row per region, peril, stage and year, with claim counts and days in stage."""
    # TODO 3: replace the line below
    return joined

# COMMAND ----------

bottlenecks = aggregate_bottlenecks(joined)
EXPECTED_COLUMNS = ["region", "peril", "stage", "year", "claims", "avg_days", "median_days", "p90_days", "still_in_stage"]
assert bottlenecks.columns == EXPECTED_COLUMNS, f"Columns should be {EXPECTED_COLUMNS}, got {bottlenecks.columns}"
keys = ["region", "peril", "stage", "year"]
repeated = bottlenecks.count() - bottlenecks.select(*keys).distinct().count()
assert repeated == 0, f"{repeated:,} region/peril/stage/year combinations appear more than once"
print(f"✓ {bottlenecks.count():,} rows")
display(bottlenecks)

# COMMAND ----------

# MAGIC %md
# MAGIC Before you export, look for the story. Which stages are slowest? Does one region, peril or year stand out?
# MAGIC Does everything that looks slow reflect the business, or could some of it come from the data?

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Export for Postgres
# MAGIC Switch the `data` widget to **all years**, then run all cells once more. The cell below writes one small CSV to your volume.
# MAGIC Download it from Catalog Explorer into your repo's `data/processed/` folder, then run `python load_aggregate.py`.

# COMMAND ----------

assert DATA == "all years", "Switch the 'data' widget to 'all years' and run all cells before exporting"
bottlenecks.toPandas().to_csv(f"{VOLUME}/stage_bottlenecks.csv", index=False)
print("Written", f"{VOLUME}/stage_bottlenecks.csv")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Stretch: handler activity per status
# MAGIC Forward-fill the latest status onto every activity row, then count.

# COMMAND ----------

def activity_by_stage(events: DataFrame) -> DataFrame:
    """Count handler activity (notes, calls, documents...) in each stage.

    Forward-fills the latest status onto every activity row with a window, then counts.
    """
    w = (Window.partitionBy("claim_id").orderBy("event_ts", "event_id")
         .rowsBetween(Window.unboundedPreceding, 0))
    latest = F.last(F.when(F.col("event_type") == "status_change", F.col("status")), ignorenulls=True)
    tagged = events.withColumn("stage", latest.over(w))
    return (tagged.filter(F.col("event_type") != "status_change")
            .groupBy("claim_id", "stage").agg(F.count("*").alias("activities")))


display(activity_by_stage(clean).groupBy("stage").agg(F.avg("activities").alias("avg_activities")))
