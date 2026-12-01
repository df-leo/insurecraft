import pandas as pd

from insurecraft_etl import extract


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


class FakeSession:
    """Stands in for requests.Session so tests never call the real API."""

    def __init__(self):
        self.calls = []

    def post(self, url, json, timeout):
        self.calls.append(json["postcodes"])
        result = []
        for pc in json["postcodes"]:
            found = None if pc.startswith("ZZ") else {"region": "East of England", "country": "England",
                                                      "admin_district": "Norwich", "latitude": 52.6, "longitude": 1.3}
            result.append({"query": pc, "result": found})
        return FakeResponse({"status": 200, "result": result})


def test_lookup_postcodes_batches_and_dedupes():
    session = FakeSession()
    postcodes = [f"NR1 {i:03d}" for i in range(250)] + ["NR1 000"]  # one duplicate
    out = extract.lookup_postcodes(postcodes, session=session)
    assert [len(c) for c in session.calls] == [100, 100, 50]
    assert len(out) == 250


def test_lookup_postcodes_keeps_unknowns_as_empty():
    out = extract.lookup_postcodes(["NR1 3JU", "ZZ9 9ZZ"], session=FakeSession())
    unknown = out[out["postcode"] == "ZZ9 9ZZ"].iloc[0]
    assert pd.isna(unknown["region"])


def test_lookup_postcodes_offline(tmp_path):
    snap = tmp_path / "snap.csv"
    pd.DataFrame({"postcode": ["NR1 3JU"], "region": ["East of England"], "country": ["England"],
                  "admin_district": ["Norwich"], "latitude": [52.6], "longitude": [1.3]}).to_csv(snap, index=False)
    out = extract.lookup_postcodes(["NR1 3JU", "ZZ9 9ZZ"], offline_file=str(snap))
    assert out.set_index("postcode").loc["NR1 3JU", "admin_district"] == "Norwich"
