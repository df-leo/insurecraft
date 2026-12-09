"""InsureCraft claims dashboard.  Run:  streamlit run app/streamlit_app.py

Reads claims_summary (week 3, or the dbt version in week 5) and stage_bottlenecks (week 4 Spark)
from your analytics schema. Runs locally only: never deploy it with database credentials inside.
"""
import os

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv()
st.set_page_config(page_title="InsureCraft claims", layout="wide")
STAGE_LABELS = {"Notified": "Waiting for assessment", "Assessed": "Waiting for decision",
                "Approved": "Waiting for payment", "Declined": "Declined, closing", "Paid": "Paid, closing",
                "Reopened": "Reopened"}


@st.cache_data(ttl=600)
def load(table: str) -> pd.DataFrame:
    engine = create_engine(os.environ["TARGET_DB_URL"])
    return pd.read_sql(f'SELECT * FROM {os.environ["TARGET_SCHEMA"]}.{table}', engine)


summary = load("claims_summary")
stages = load("stage_bottlenecks")
summary["loss_date"] = pd.to_datetime(summary["loss_date"])

st.title("InsureCraft claims")
st.caption(f"Schema `{os.environ['TARGET_SCHEMA']}` · data as of 31 October 2026")

with st.sidebar:
    st.header("Filters")
    perils = st.multiselect("Peril", sorted(summary["peril"].unique()))
    regions = st.multiselect("Region", sorted(summary["region"].dropna().unique()))
    years = st.slider("Loss year", int(summary["loss_date"].dt.year.min()), int(summary["loss_date"].dt.year.max()),
                      (int(summary["loss_date"].dt.year.min()), int(summary["loss_date"].dt.year.max())))

f = summary[summary["loss_date"].dt.year.between(*years)]
s = stages[stages["year"].between(*years)]
if perils:
    f, s = f[f["peril"].isin(perils)], s[s["peril"].isin(perils)]
if regions:
    f, s = f[f["region"].isin(regions)], s[s["region"].isin(regions)]

closed = f[f["status"].isin(["Settled", "Declined", "Closed"])]
k1, k2, k3, k4 = st.columns(4)
k1.metric("Claims", f"{len(f):,}")
k2.metric("Total paid", f"£{f['total_paid'].sum() / 1e6:,.1f}m")
k3.metric("Average days to report", f"{f['days_to_report'].mean():.1f}" if len(f) else "–")
k4.metric("Average days to close", f"{closed['days_open'].mean():.1f}" if len(closed) else "–")

left, right = st.columns(2)
with left:
    st.subheader("Where claims get stuck")
    st.caption("Average days in each status, weighted by number of claims")
    if len(s):
        s = s.assign(weighted=s["avg_days"] * s["claims"])
        by_stage = s.groupby("stage")[["weighted", "claims"]].sum()
        by_stage = (by_stage["weighted"] / by_stage["claims"]).rename("Average days").round(1)
        by_stage.index = by_stage.index.map(lambda x: STAGE_LABELS.get(x, x))
        st.bar_chart(by_stage, horizontal=True)
with right:
    st.subheader("Claims by month of loss")
    st.caption("Spikes are worth explaining")
    monthly = f.set_index("loss_date").resample("MS")["claim_id"].count().rename("Claims")
    st.line_chart(monthly)

st.subheader("Where the claims are")
points = f.dropna(subset=["latitude", "longitude"])
st.map(points.sample(min(len(points), 5000), random_state=1)[["latitude", "longitude"]])

st.subheader("Slowest region and status combinations")
if len(s):
    top = (s.groupby(["region", "stage"])[["weighted", "claims"]].sum()
           .assign(avg_days=lambda d: (d["weighted"] / d["claims"]).round(1))
           .query("claims >= 50").sort_values("avg_days", ascending=False).head(10).reset_index())
    top["stage"] = top["stage"].map(lambda x: STAGE_LABELS.get(x, x))
    st.dataframe(top[["region", "stage", "avg_days", "claims"]], hide_index=True, width="stretch")
