"""Transform: small, testable functions. Every rule here is mirrored in the week 5 dbt models."""
from __future__ import annotations

import hashlib
import re

import pandas as pd

PERIL_MAP = {
    "escape of water": "Escape of water", "storm": "Storm", "flood": "Flood", "theft": "Theft",
    "fire": "Fire", "accidental damage": "Accidental damage", "subsidence": "Subsidence",
}
STATUS_MAP = {
    "open": "Open", "settled": "Settled", "declined": "Declined", "closed": "Closed", "clsd": "Closed",
    "reopened": "Reopened",
}
PRODUCT_MAP = {
    "buildings": "Buildings", "contents": "Contents",
    "buildings & contents": "Buildings & Contents", "buildings and contents": "Buildings & Contents",
}
CLOSED_STATUSES = {"Settled", "Declined", "Closed"}
POSTCODE_RE = re.compile(r"^[A-Z]{1,2}[0-9][A-Z0-9]? [0-9][A-Z]{2}$")
DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y"]

SUMMARY_COLUMNS = [
    "claim_id", "policy_ref", "product", "claim_type", "peril", "region", "local_authority", "latitude",
    "longitude", "loss_date", "reported_date", "days_to_report", "status", "days_open", "total_paid",
    "payment_count",
]


def tidy(value) -> str | None:
    """Trim and collapse internal whitespace. Missing or blank becomes None."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = " ".join(str(value).split())
    return text or None


def map_value(value, mapping: dict[str, str]) -> str | None:
    """Case- and whitespace-insensitive lookup into a canonical mapping; unknown values become None."""
    text = tidy(value)
    return mapping.get(text.lower()) if text else None


def normalise_postcode(value) -> str | None:
    """Upper-case, remove spaces, re-insert the space before the last three characters, then validate."""
    text = tidy(value)
    if not text:
        return None
    compact = text.upper().replace(" ", "")
    if not 5 <= len(compact) <= 7:
        return None
    candidate = f"{compact[:-3]} {compact[-3:]}"
    return candidate if POSTCODE_RE.match(candidate) else None


def parse_mixed_date(value) -> pd.Timestamp | None:
    """Parse ISO, DD/MM/YYYY or DD-Mon-YYYY. Anything else becomes None (never guess day/month order)."""
    text = tidy(value)
    if not text:
        return None
    for fmt in DATE_FORMATS:
        try:
            return pd.to_datetime(text, format=fmt)
        except ValueError:
            continue
    return None


def pseudonymise(policy_id: str, salt: str) -> str:
    """Stable, non-reversible reference: the same policy always gets the same PH- code."""
    return "PH-" + hashlib.sha256(f"{salt}{policy_id}".encode("utf-8")).hexdigest()[:12]


def clean_claims(claims: pd.DataFrame) -> pd.DataFrame:
    """Remove exact duplicates, standardise peril and status, drop incomplete or impossible claims."""
    df = claims.drop_duplicates().copy()
    df["peril"] = df["peril"].map(lambda v: map_value(v, PERIL_MAP))
    df["status"] = df["status"].map(lambda v: map_value(v, STATUS_MAP))
    for col in ["loss_date", "reported_date", "closed_date"]:
        df[col] = pd.to_datetime(df[col])
    df = df[df["peril"].notna() & df["status"].notna()]
    df = df[df["loss_date"].notna() & df["reported_date"].notna()]
    df = df[df["reported_date"] >= df["loss_date"]]
    return df.drop_duplicates(subset="claim_id", keep="first").reset_index(drop=True)


def clean_payments(payments: pd.DataFrame) -> pd.DataFrame:
    """Remove exact duplicates and payments with no amount. Negative amounts are recoveries: keep them."""
    df = payments.drop_duplicates().copy()
    df["amount"] = pd.to_numeric(df["amount"])
    df = df[df["amount"].notna()]
    df["payment_date"] = pd.to_datetime(df["payment_date"])
    return df.reset_index(drop=True)


def clean_policyholders(policyholders: pd.DataFrame) -> pd.DataFrame:
    """Standardise ids, product, postcode and dates; keep the first row per policy. Names stay behind."""
    df = policyholders.copy()
    df["policy_id"] = df["policy_id"].map(tidy).str.upper()
    df["product"] = df["product"].map(lambda v: map_value(v, PRODUCT_MAP))
    df["postcode"] = df["postcode"].map(normalise_postcode)
    df["start_date"] = df["start_date"].map(parse_mixed_date)
    df = df.drop_duplicates(subset="policy_id", keep="first")
    return df[["policy_id", "product", "postcode", "start_date"]].reset_index(drop=True)


def clean_postcodes(lookup: pd.DataFrame) -> pd.DataFrame:
    """One row per postcode. English postcodes carry a region; elsewhere fall back to the country."""
    df = lookup.drop_duplicates(subset="postcode").copy()
    df["region"] = df["region"].fillna(df["country"])
    df = df.rename(columns={"admin_district": "local_authority"})
    return df[["postcode", "region", "local_authority", "latitude", "longitude"]].reset_index(drop=True)


def build_claims_summary(claims: pd.DataFrame, payments: pd.DataFrame, policyholders: pd.DataFrame,
                         postcodes: pd.DataFrame, as_of: str, salt: str) -> pd.DataFrame:
    """One row per valid claim, joined to its policy and location, with payment and timing metrics.

    Inputs are the CLEANED frames. Claims whose policy is missing from the export are excluded.
    """
    pay = (payments.groupby("claim_id")
           .agg(total_paid=("amount", "sum"), payment_count=("amount", "size"))
           .reset_index())
    df = (claims.merge(policyholders[["policy_id", "product", "postcode"]], on="policy_id", how="inner")
                .merge(pay, on="claim_id", how="left")
                .merge(postcodes, on="postcode", how="left"))
    df["total_paid"] = df["total_paid"].fillna(0).round(2)
    df["payment_count"] = df["payment_count"].fillna(0).astype(int)
    as_of_ts = pd.Timestamp(as_of)
    end = df["closed_date"].where(df["status"].isin(CLOSED_STATUSES) & df["closed_date"].notna(), as_of_ts)
    df["days_to_report"] = (df["reported_date"] - df["loss_date"]).dt.days
    df["days_open"] = (end - df["reported_date"]).dt.days
    df["policy_ref"] = df["policy_id"].map(lambda p: pseudonymise(p, salt))
    for col in ["loss_date", "reported_date"]:
        df[col] = df[col].dt.date
    return df[SUMMARY_COLUMNS].sort_values("claim_id").reset_index(drop=True)
