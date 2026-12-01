"""Extract: one function per source. Each returns a DataFrame; save_raw keeps an untouched copy."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import requests
from sqlalchemy.engine import Engine

POSTCODES_API = "https://api.postcodes.io/postcodes"
POSTCODE_FIELDS = ["postcode", "region", "country", "admin_district", "latitude", "longitude"]


def extract_claims(engine: Engine) -> pd.DataFrame:
    """All rows from the operational claims table, exactly as stored."""
    return pd.read_sql("SELECT * FROM claims_ops.claims", engine)


def extract_claim_payments(engine: Engine) -> pd.DataFrame:
    """All rows from the operational payments table, exactly as stored."""
    return pd.read_sql("SELECT * FROM claims_ops.claim_payments", engine)


def extract_policyholders(path: str | Path) -> pd.DataFrame:
    """The policyholder export. Read every column as text: the file has mixed formats we fix later."""
    return pd.read_csv(path, dtype=str)


def lookup_postcodes(postcodes: list[str], session: requests.Session | None = None,
                     offline_file: str | None = None, batch_size: int = 100) -> pd.DataFrame:
    """Look up postcodes on postcodes.io (bulk endpoint, max 100 per call).

    Postcodes the API cannot find come back with empty columns rather than being dropped.
    If offline_file is set (trainer fallback when the API is down), read a snapshot instead.
    """
    unique = sorted({p for p in postcodes if p})
    if offline_file:
        snap = pd.read_csv(offline_file)
        return pd.DataFrame({"postcode": unique}).merge(snap[POSTCODE_FIELDS], on="postcode", how="left")

    session = session or requests.Session()
    rows = []
    for i in range(0, len(unique), batch_size):
        batch = unique[i:i + batch_size]
        resp = session.post(POSTCODES_API, json={"postcodes": batch}, timeout=30)
        resp.raise_for_status()
        for item in resp.json()["result"]:
            found = item.get("result") or {}
            rows.append({"postcode": item["query"], **{k: found.get(k) for k in POSTCODE_FIELDS[1:]}})
    return pd.DataFrame(rows, columns=POSTCODE_FIELDS)


def save_raw(df: pd.DataFrame, name: str, raw_dir: str | Path) -> Path:
    """Keep an untouched copy of what was extracted, so any run can be audited or replayed."""
    path = Path(raw_dir) / f"{name}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return path
