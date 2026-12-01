import pandas as pd
import pytest

from insurecraft_etl import transform as t


@pytest.mark.parametrize("raw, expected", [
    ("nr1 3ju", "NR1 3JU"),
    ("  NR13JU ", "NR1 3JU"),
    ("sw1a1aa", "SW1A 1AA"),
    ("NR1", None),
    ("UNKNOWN", None),
    ("", None),
    (None, None),
])
def test_normalise_postcode(raw, expected):
    assert t.normalise_postcode(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("2021-03-04", "2021-03-04"),
    ("04/03/2021", "2021-03-04"),
    ("04-Mar-2021", "2021-03-04"),
    ("March 4th", None),
])
def test_parse_mixed_date(raw, expected):
    got = t.parse_mixed_date(raw)
    assert (got.strftime("%Y-%m-%d") if got is not None else None) == expected


def test_map_value_is_case_and_space_insensitive():
    assert t.map_value("  ESCAPE   of water ", t.PERIL_MAP) == "Escape of water"
    assert t.map_value("CLSD", t.STATUS_MAP) == "Closed"
    assert t.map_value("?", t.STATUS_MAP) is None


def claims_frame(rows):
    cols = ["claim_id", "policy_id", "loss_date", "reported_date", "closed_date", "peril", "claim_type", "status", "description"]
    return pd.DataFrame(rows, columns=cols)


def test_clean_claims_removes_bad_rows():
    df = claims_frame([
        ["C1", "P1", "2024-01-01", "2024-01-03", "2024-02-01", "storm ", "Buildings", "SETTLED", "x"],
        ["C1", "P1", "2024-01-01", "2024-01-03", "2024-02-01", "storm ", "Buildings", "SETTLED", "x"],  # exact duplicate
        ["C2", "P1", None, "2024-01-03", None, "Fire", "Buildings", "Open", "x"],                       # no loss date
        ["C3", "P1", "2024-01-10", "2024-01-03", None, "Fire", "Buildings", "Open", "x"],               # reported before loss
        ["C4", "P1", "2024-01-01", "2024-01-03", None, "Fire", "Buildings", "?", "x"],                  # invalid status
    ])
    out = t.clean_claims(df)
    assert out["claim_id"].tolist() == ["C1"]
    assert out.loc[0, "peril"] == "Storm" and out.loc[0, "status"] == "Settled"


def test_clean_payments_drops_nulls_keeps_recoveries():
    df = pd.DataFrame({"payment_id": ["A", "A", "B", "C"], "claim_id": ["C1"] * 4,
                       "amount": [100.0, 100.0, None, -20.0], "payment_date": ["2024-01-05"] * 4,
                       "payment_type": ["Indemnity", "Indemnity", "Fees", "Recovery"]})
    out = t.clean_payments(df)
    assert out["amount"].tolist() == [100.0, -20.0]


def test_clean_policyholders_dedupes_and_drops_names():
    df = pd.DataFrame({"policy_id": ["ic-p1", "IC-P1 "], "first_name": ["Ann", "ANN"], "last_name": ["Lee", "Lee"],
                       "date_of_birth": ["01/02/1980", "01/02/1980"], "postcode": ["nr13ju", " NR1 3JU"],
                       "product": ["buildings & contents", "Buildings & Contents  "], "start_date": ["2020-01-01"] * 2,
                       "policy_status": ["Active", "Active"]})
    out = t.clean_policyholders(df)
    assert len(out) == 1
    assert out.loc[0, "postcode"] == "NR1 3JU" and out.loc[0, "product"] == "Buildings & Contents"
    assert "first_name" not in out.columns and "date_of_birth" not in out.columns


def test_build_claims_summary_metrics():
    claims = t.clean_claims(claims_frame([
        ["C1", "P1", "2024-01-01", "2024-01-03", "2024-01-31", "Storm", "Buildings", "Settled", "x"],
        ["C2", "P1", "2024-01-01", "2024-01-02", None, "Fire", "Buildings", "Open", "x"],
        ["C3", "PX", "2024-01-01", "2024-01-02", None, "Fire", "Buildings", "Open", "x"],  # orphan policy
    ]))
    payments = t.clean_payments(pd.DataFrame({"payment_id": ["A", "B"], "claim_id": ["C1", "C1"],
                                              "amount": [100.0, 50.5], "payment_date": ["2024-01-20"] * 2,
                                              "payment_type": ["Indemnity"] * 2}))
    pols = pd.DataFrame({"policy_id": ["P1"], "product": ["Buildings"], "postcode": ["NR1 3JU"], "start_date": [None]})
    pcs = pd.DataFrame({"postcode": ["NR1 3JU"], "region": ["East of England"], "local_authority": ["Norwich"],
                        "latitude": [52.6], "longitude": [1.3]})
    out = t.build_claims_summary(claims, payments, pols, pcs, as_of="2024-02-01", salt="s")
    assert out["claim_id"].tolist() == ["C1", "C2"]
    c1, c2 = out.iloc[0], out.iloc[1]
    assert (c1.total_paid, c1.payment_count, c1.days_to_report, c1.days_open) == (150.5, 2, 2, 28)
    assert (c2.total_paid, c2.payment_count, c2.days_open) == (0, 0, 30)
    assert c1.region == "East of England"
    assert c1.policy_ref == t.pseudonymise("P1", "s") and "policy_id" not in out.columns
