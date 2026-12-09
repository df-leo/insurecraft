# Databricks notebook source
# MAGIC %md
# MAGIC # InsureCraft: where do claims get stuck?
# MAGIC Week 4 through-line project. Spark reads ~3 million claim events, works out how long each claim spent in every
# MAGIC status, joins your week 3 `claims_summary`, and boils it all down to a few thousand rows for Postgres and Streamlit.
# MAGIC
# MAGIC **Before you start:** in Catalog Explorer, create a volume (for example `workspace.default.insurecraft`) and upload
# MAGIC - the eight `claim_events_YYYY.parquet` files into a folder called `claim_events`
# MAGIC - your week 3 `claims_summary.csv` (from `data/processed/`)
# MAGIC
# MAGIC Reading the stages: a claim's time *in* a status lasts until the next status change.
# MAGIC `Notified` = waiting to be assessed. `Assessed` = waiting for a decision. `Approved` = waiting to be paid.

# COMMAND ----------

dbutils.widgets.text("volume_path", "/Volumes/workspace/default/insurecraft")
VOLUME = dbutils.widgets.get("volume_path")
AS_OF = "2026-10-31 23:59:59"

# COMMAND ----------

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

def clean_events(events: DataFrame) -> DataFrame:
    """Drop duplicate events (same event_id) and events with no timestamp."""
    return events.dropDuplicates(["event_id"]).filter(F.col("event_ts").isNotNull())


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


def activity_by_stage(events: DataFrame) -> DataFrame:
    """Stretch: count handler activity (notes, calls, documents...) in each stage.

    Forward-fills the latest status onto every activity row with a window, then counts.
    """
    w = (Window.partitionBy("claim_id").orderBy("event_ts", "event_id")
         .rowsBetween(Window.unboundedPreceding, 0))
    latest = F.last(F.when(F.col("event_type") == "status_change", F.col("status")), ignorenulls=True)
    tagged = events.withColumn("stage", latest.over(w))
    return (tagged.filter(F.col("event_type") != "status_change")
            .groupBy("claim_id", "stage").agg(F.count("*").alias("activities")))


def stage_bottlenecks(durations: DataFrame, summary: DataFrame) -> DataFrame:
    """Aggregate stage durations by region, peril, stage and the year the stage started."""
    joined = durations.join(summary.select("claim_id", "region", "peril"), on="claim_id", how="inner")
    joined = joined.withColumn("region", F.coalesce("region", F.lit("Unknown")))
    return (joined.groupBy("region", "peril", "stage", F.year("stage_start").alias("year"))
            .agg(F.countDistinct("claim_id").alias("claims"),
                 F.round(F.avg("days_in_stage"), 1).alias("avg_days"),
                 F.round(F.percentile_approx("days_in_stage", 0.5), 1).alias("median_days"),
                 F.round(F.percentile_approx("days_in_stage", 0.9), 1).alias("p90_days"),
                 F.sum(F.col("still_in_stage").cast("int")).alias("still_in_stage"))
            .orderBy("region", "peril", "stage", "year"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Read the raw inputs

# COMMAND ----------

events = spark.read.parquet(f"{VOLUME}/claim_events/claim_events_*.parquet")
summary = spark.read.csv(f"{VOLUME}/claims_summary.csv", header=True, inferSchema=True)
print(f"{events.count():,} events, {summary.count():,} claims in the summary")
display(events.limit(10))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Clean the events
# MAGIC How many duplicates and missing timestamps did you remove? Put the numbers in your presentation.

# COMMAND ----------

clean = clean_events(events)
print(f"Removed {events.count() - clean.count():,} rows")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Time spent in each status

# COMMAND ----------

durations = stage_durations(clean, AS_OF)
display(durations.limit(20))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Aggregate the bottlenecks

# COMMAND ----------

bottlenecks = stage_bottlenecks(durations, summary)
print(f"{bottlenecks.count():,} rows")
display(bottlenecks)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Export for Postgres
# MAGIC This writes one small CSV to your volume. Download it from Catalog Explorer into your repo's `data/processed/` folder, then run `python load_aggregate.py`.

# COMMAND ----------

bottlenecks.toPandas().to_csv(f"{VOLUME}/stage_bottlenecks.csv", index=False)
print("Written", f"{VOLUME}/stage_bottlenecks.csv")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Stretch: handler activity per status
# MAGIC Forward-fill the latest status onto every activity row, then count.

# COMMAND ----------

display(activity_by_stage(clean).groupBy("stage").agg(F.avg("activities").alias("avg_activities")))
