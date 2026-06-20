"""
Tests for the Retail Revenue Integrity engine.

Two layers:

1. Fixture tests build a tiny synthetic dataset with hand-computed answers and
   prove the engine's logic is correct. These run anywhere, no download needed.

2. The canonical test runs against the real Maven dataset *if it is present*
   (env var RETAIL_DATA_DIR, or ./data/raw) and asserts the published figures.
   It is skipped otherwise, so the suite never fails just because the licensed
   data is not bundled.

Run with either:
    python -m pytest tests/ -v
    python tests/test_engine.py
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.loader import load            # noqa: E402
from engine.detectors import (            # noqa: E402
    currency_timing, margin_integrity,
    delivery_visibility, referential_integrity,
    revenue_recognition_cutoff, transaction_sanity,
)


# --------------------------------------------------------------------------- #
# Fixture: a 2-line book with known FX rates so the answer is computable by hand
# --------------------------------------------------------------------------- #
def _write_fixture(d: str) -> str:
    with open(os.path.join(d, "Products.csv"), "w") as f:
        f.write("ProductKey,Product Name,Brand,Color,Unit Cost USD,Unit Price USD,"
                "SubcategoryKey,Subcategory,CategoryKey,Category\n")
        f.write("1,Widget,TestBrand,Black,$50.00 ,$100.00 ,01,Sub,01,Cat\n")
    with open(os.path.join(d, "Stores.csv"), "w") as f:
        f.write("StoreKey,Country,State,Square Meters,Open Date\n")
        f.write("0,Online,NA,0,1/1/2010\n")
    with open(os.path.join(d, "Exchange_Rates.csv"), "w") as f:
        f.write("Date,Currency,Exchange\n")
        f.write("1/1/2020,USD,1\n12/31/2020,USD,1\n")
        f.write("1/1/2020,EUR,0.9\n12/31/2020,EUR,0.8\n")
    with open(os.path.join(d, "sales_2016_2020.csv"), "w") as f:
        f.write("Order Number,Line Item,Order Date,Delivery Date,CustomerKey,"
                "StoreKey,ProductKey,Quantity,Currency Code\n")
        # USD line: rev 100, no FX effect, same-year, has delivery date
        f.write("1,1,1/1/2020,1/5/2020,111,0,1,1,USD\n")
        # EUR line: rev_usd_list 100; paid 90 EUR; year-end re-conversion overstates
        #   90 / 0.8 = 112.5  ->  misstatement = +12.5 ; no delivery date
        f.write("2,1,1/1/2020,,222,0,1,1,EUR\n")
        # USD line crossing a year-end: ordered 2020, delivered 2021 -> cutoff risk
        f.write("3,1,12/30/2020,1/2/2021,333,0,1,1,USD\n")
    return d


def test_currency_math():
    with tempfile.TemporaryDirectory() as d:
        con = load(_write_fixture(d))
        raw = con.execute("SELECT sum(misstatement) FROM recon;").fetchone()[0]
        assert abs(raw - 12.5) < 1e-6, f"expected 12.5 misstatement, got {raw}"

        f = currency_timing(con)
        assert f["detail"]["total_revenue_usd"] == 300      # 3 lines x $100
        assert f["detail"]["foreign_revenue_usd"] == 100    # the one EUR line
        assert f["detail"]["pct_foreign"] == 33.3
        print("  test_currency_math: PASS")


def test_cutoff_and_sanity():
    with tempfile.TemporaryDirectory() as d:
        con = load(_write_fixture(d))
        cut = revenue_recognition_cutoff(con)
        assert cut["detail"]["year_crossing_orders"] == 1   # line 3 only
        assert cut["detail"]["revenue_at_risk_usd"] == 100
        assert transaction_sanity(con)["severity"] == "PASS"
        print("  test_cutoff_and_sanity: PASS")


def test_clean_bills():
    with tempfile.TemporaryDirectory() as d:
        con = load(_write_fixture(d))
        assert margin_integrity(con)["severity"] == "PASS"
        assert referential_integrity(con)["severity"] == "PASS"
        # one of three lines has no delivery date -> 33.3%
        assert delivery_visibility(con)["detail"]["pct_missing_delivery_date"] == 33.3
        print("  test_clean_bills: PASS")


# --------------------------------------------------------------------------- #
# Canonical integration test (real Maven data, skipped if absent)
# --------------------------------------------------------------------------- #
def _real_data_dir():
    for cand in (os.environ.get("RETAIL_DATA_DIR"), "data/raw", "../data/raw"):
        if cand and os.path.isfile(os.path.join(cand, "sales_2016_2020.csv")):
            return cand
    return None


def test_canonical_numbers():
    data_dir = _real_data_dir()
    if not data_dir:
        print("  test_canonical_numbers: SKIPPED (real dataset not present)")
        return
    con = load(data_dir)
    cur = currency_timing(con)["detail"]
    assert cur["total_revenue_usd"] == 54716191.0
    assert cur["pct_foreign"] == 46.6
    assert cur["net_misstatement_usd"] == 252477.0
    assert cur["gross_movement_usd"] == 1010863.0
    by = {r["currency"]: r["misstatement_usd"] for r in cur["per_currency"]}
    assert by == {"EUR": 126169.0, "GBP": 52237.0, "AUD": 45791.0, "CAD": 28280.0}

    cut = revenue_recognition_cutoff(con)["detail"]
    assert cut["year_crossing_orders"] == 389
    assert cut["revenue_at_risk_usd"] == 355340.0
    assert cut["december_pct_untestable"] == 78.3

    assert transaction_sanity(con)["severity"] == "PASS"
    assert referential_integrity(con)["severity"] == "PASS"
    assert margin_integrity(con)["severity"] == "PASS"
    assert delivery_visibility(con)["detail"]["pct_missing_delivery_date"] == 79.2
    print("  test_canonical_numbers: PASS (real dataset)")


if __name__ == "__main__":
    test_currency_math()
    test_cutoff_and_sanity()
    test_clean_bills()
    test_canonical_numbers()
    print("\nAll tests passed.")
