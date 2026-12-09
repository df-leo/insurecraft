"""Runs the Spark job on a tiny hand-made event log. Skipped if PySpark or Java is not installed."""
import datetime as dt
import sys
from pathlib import Path

import pytest

pyspark = pytest.importorskip("pyspark")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from spark_jobs.stage_bottlenecks import clean_events, stage_bottlenecks, stage_durations  # noqa: E402


@pytest.fixture(scope="module")
def spark():
    from pyspark.sql import SparkSession
    s = SparkSession.builder.master("local[1]").config("spark.sql.session.timeZone", "UTC").getOrCreate()
    yield s
    s.stop()


def ts(day):
    return dt.datetime(2026, 1, day, 9, 0)


def test_stage_durations_and_aggregate(spark):
    rows = [
        ("E1", "C1", "status_change", "Notified", ts(1), "H1"),
        ("E2", "C1", "status_change", "Assessed", ts(4), "H1"),
        ("E2", "C1", "status_change", "Assessed", ts(4), "H1"),   # duplicate event
        ("E3", "C1", "note_added", None, ts(5), "H1"),
        ("E4", "C1", "status_change", "Approved", ts(6), "H1"),
        ("E5", "C1", "status_change", "Paid", ts(10), "H1"),
        ("E6", "C1", "status_change", "Closed", ts(11), "H1"),
        ("E7", "C2", "status_change", "Notified", None, "H2"),     # missing timestamp
    ]
    events = spark.createDataFrame(rows, "event_id string, claim_id string, event_type string, status string, event_ts timestamp, handler_id string")
    clean = clean_events(events)
    assert clean.count() == 6
    d = {r.stage: r.days_in_stage for r in stage_durations(clean).collect()}
    assert d == {"Notified": 3.0, "Assessed": 2.0, "Approved": 4.0, "Paid": 1.0}
    summary = spark.createDataFrame([("C1", "North West", "Storm")], "claim_id string, region string, peril string")
    agg = {r.stage: (r.claims, r.avg_days) for r in stage_bottlenecks(stage_durations(clean), summary).collect()}
    assert agg["Notified"] == (1, 3.0)
