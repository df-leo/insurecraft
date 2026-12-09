"""Week 4 PySpark job: where do InsureCraft claims get stuck?

The claim events log (~3 million rows) is too big to be comfortable in pandas. Spark cleans it,
works out how long every claim spent in each stage, joins the claims summary from week 3, and
aggregates down to a few thousand rows that Postgres and Streamlit can serve easily.

The same functions run locally (tests) and in the Databricks notebook (notebooks/), which is
generated from this file by build_notebook.py so the two never drift apart.
"""
from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

AS_OF = "2026-10-31 23:59:59"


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
