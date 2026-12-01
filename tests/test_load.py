import pandas as pd
from sqlalchemy import create_engine, text

from insurecraft_etl.load import load_table


def test_load_is_safe_to_rerun():
    engine = create_engine("sqlite://")
    df = pd.DataFrame({"claim_id": ["C1", "C2"], "total_paid": [10.0, 0.0]})
    load_table(df, "claims_summary", engine)
    load_table(df, "claims_summary", engine)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM claims_summary")).scalar() == 2
