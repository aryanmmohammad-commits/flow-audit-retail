"""
Report layer
============

Runs every detector against the staged connection, prints a clean console
report, and writes two artifacts to the output folder:

    findings.json                       -- the full structured result
    currency_misstatement_by_line.csv   -- every line's FX misstatement, for audit

All written output is explicitly ordered so successive runs are byte-identical.
A finding you cannot reproduce to the byte is a finding you cannot defend.
"""

from __future__ import annotations
import json
import os
import duckdb

from engine.detectors import DETECTORS

_RULE = "=" * 70
_SEV_MARK = {"HIGH": "[!]", "MEDIUM": "[~]", "PASS": "[\u2713]"}


def run(con: duckdb.DuckDBPyConnection, out_dir: str) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    findings = [d(con) for d in DETECTORS]

    priced = sum(f["value_usd"] or 0 for f in findings
                 if f["severity"] == "HIGH" and f["value_usd"])
    at_risk = sum(f["value_usd"] or 0 for f in findings
                  if f["severity"] == "MEDIUM" and f["value_usd"])
    result = {
        "engine": "Spatium Flow \u2014 Retail Revenue Integrity",
        "dataset": "Maven Analytics 'Global Electronics Retailer' (public)",
        "total_priced_misstatement_usd": round(priced),
        "total_revenue_at_risk_usd": round(at_risk),
        "findings": findings,
    }

    # --- structured artifact (sorted keys -> deterministic) ---
    with open(os.path.join(out_dir, "findings.json"), "w") as fh:
        json.dump(result, fh, indent=2, sort_keys=True)
        fh.write("\n")

    # --- per-line FX audit trail (explicitly ordered) ---
    con.execute(f"""
        COPY (
            SELECT order_number, line_item, order_date, currency,
                   round(rev_usd_list, 2)  AS usd_at_list,
                   round(rate_txn, 6)      AS rate_transaction_date,
                   round(rate_yend, 6)     AS rate_year_end,
                   round(misstatement, 2)  AS misstatement_usd
            FROM recon
            WHERE currency <> 'USD'
            ORDER BY order_number, line_item
        ) TO '{os.path.join(out_dir, "currency_misstatement_by_line.csv")}'
        (HEADER, DELIMITER ',');
    """)

    _print_console(result, out_dir)
    return result


def _print_console(result: dict, out_dir: str) -> None:
    print(_RULE)
    print(f"  {result['engine']}")
    print(f"  Dataset: {result['dataset']}")
    print(_RULE)

    for f in result["findings"]:
        mark = _SEV_MARK.get(f["severity"], "   ")
        print(f"\n  {mark} {f['title']}  ({f['severity']})")
        print(f"      {f['headline']}")

        if f["key"] == "currency_timing":
            d = f["detail"]
            print(f"      Total revenue (USD):      ${d['total_revenue_usd']:>14,.0f}")
            print(f"      Foreign-currency revenue: ${d['foreign_revenue_usd']:>14,.0f}"
                  f"   ({d['pct_foreign']}% of total)")
            print("      Misstatement by currency (year-end shortcut):")
            for row in d["per_currency"]:
                print(f"         {row['currency']}:  true ${row['true_usd']:>12,.0f}"
                      f"   ->  misstated by ${row['misstatement_usd']:>10,.0f}")
            print(f"      NET misstatement:         ${d['net_misstatement_usd']:>14,.0f}")
            print(f"      GROSS absolute movement:  ${d['gross_movement_usd']:>14,.0f}")
            print(f"      Fix: {d['fix']}")

        if f["key"] == "revenue_recognition_cutoff":
            d = f["detail"]
            print("      Year-crossing revenue (order year -> delivery year):")
            for row in d["by_year"]:
                print(f"         {row['order_year']} -> {row['delivery_year']}:  "
                      f"{row['orders']:>4,} orders   ${row['revenue_usd']:>10,.0f}")
            print(f"      Revenue at risk of period misclassification: "
                  f"${d['revenue_at_risk_usd']:>12,.0f}")
            print(f"      Blind spot: {d['december_orders_without_delivery_date']:,} "
                  f"of {d['december_orders']:,} December orders "
                  f"({d['december_pct_untestable']}%) have no delivery date.")

    print("\n" + _RULE)
    print(f"  TOTAL PRICED MISSTATEMENT:        "
          f"${result['total_priced_misstatement_usd']:>14,.0f}   (definitive)")
    print(f"  REVENUE AT RISK (period timing):  "
          f"${result['total_revenue_at_risk_usd']:>14,.0f}   (policy-dependent)")
    print(f"  Artifacts written to: {out_dir}/")
    print(f"    - findings.json")
    print(f"    - currency_misstatement_by_line.csv")
    print(_RULE)
