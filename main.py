"""Run the InsureCraft ETL end to end: python main.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from sqlalchemy import create_engine  # noqa: E402

from insurecraft_etl import extract, load, transform  # noqa: E402
from insurecraft_etl.config import get_settings  # noqa: E402


def run() -> None:
    s = get_settings()
    source = create_engine(s.source_db_url)
    target = create_engine(s.target_db_url)

    # Extract
    claims_raw = extract.extract_claims(source)
    payments_raw = extract.extract_claim_payments(source)
    policyholders_raw = extract.extract_policyholders(s.policyholders_csv)
    for name, df in [("claims", claims_raw), ("claim_payments", payments_raw), ("policyholders", policyholders_raw)]:
        extract.save_raw(df, name, s.raw_dir)
    print(f"Extracted {len(claims_raw):,} claims, {len(payments_raw):,} payments, {len(policyholders_raw):,} policyholders")

    # Transform (postcodes are looked up after cleaning, so we only ask the API about valid ones)
    claims = transform.clean_claims(claims_raw)
    payments = transform.clean_payments(payments_raw)
    policyholders = transform.clean_policyholders(policyholders_raw)
    postcodes_raw = extract.lookup_postcodes(policyholders["postcode"].dropna().tolist(),
                                             offline_file=s.postcodes_offline_file)
    extract.save_raw(postcodes_raw, "postcodes", s.raw_dir)
    postcodes = transform.clean_postcodes(postcodes_raw)
    summary = transform.build_claims_summary(claims, payments, policyholders, postcodes, s.as_of_date, s.pseudonym_salt)

    # Load
    for name, df in [("raw_claims", claims_raw), ("raw_claim_payments", payments_raw),
                     ("raw_policyholders", policyholders_raw), ("raw_postcodes", postcodes_raw),
                     ("claims_summary", summary)]:
        n = load.load_table(df, name, target, schema=s.target_schema)
        print(f"Loaded {n:,} rows into {s.target_schema}.{name}")
    load.save_processed(summary, "claims_summary", s.processed_dir)


if __name__ == "__main__":
    run()
