"""Load: write DataFrames to the group's analytics schema. Safe to rerun (tables are replaced)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from sqlalchemy.engine import Engine


def load_table(df: pd.DataFrame, table: str, engine: Engine, schema: str | None = None,
               if_exists: str = "replace") -> int:
    """Write df to schema.table inside one transaction and return the row count written."""
    with engine.begin() as conn:
        df.to_sql(table, conn, schema=schema, if_exists=if_exists, index=False, chunksize=10_000)
    return len(df)


def save_processed(df: pd.DataFrame, name: str, processed_dir: str | Path) -> Path:
    """CSV copy of a final table (week 4 uploads claims_summary.csv to Databricks)."""
    path = Path(processed_dir) / f"{name}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return path
