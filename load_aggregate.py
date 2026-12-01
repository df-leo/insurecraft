"""Load the stage_bottlenecks.csv you downloaded from Databricks into your analytics schema.

    python load_aggregate.py                       # reads data/processed/stage_bottlenecks.csv
    python load_aggregate.py path/to/file.csv
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

import pandas as pd  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402

from insurecraft_etl.config import get_settings  # noqa: E402
from insurecraft_etl.load import load_table  # noqa: E402

if __name__ == "__main__":
    s = get_settings()
    path = sys.argv[1] if len(sys.argv) > 1 else f"{s.processed_dir}/stage_bottlenecks.csv"
    df = pd.read_csv(path)
    n = load_table(df, "stage_bottlenecks", create_engine(s.target_db_url), schema=s.target_schema)
    print(f"Loaded {n:,} rows into {s.target_schema}.stage_bottlenecks")
