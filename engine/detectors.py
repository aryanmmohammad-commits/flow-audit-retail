"""
Detectors
=========

Each detector is an independent function that takes the staged connection and
returns a single structured Finding. A detector reports what is *sound* as
readily as what is *broken* — an audit that only ever finds problems is not
trustworthy.

Severity:
    HIGH    a priced misstatement or loss
    MEDIUM  a visibility / control gap (no direct cash impact)
    PASS    checked and clean
"""

from __future__ import annotations
import duckdb


def _finding(key, title, severity, headline, detail, value_usd=None):
    return {
        "key": key,
        "title": title,
        "severity": severity,
        "value_usd": value_usd,
        "headline": headline,
        "detail": detail,
    }


def currency_timing(con: duckdb.DuckDBPyConnection) -> dict:
    """The seam between the moment of sale and the moment of reporting.

    Consolidating foreign revenue at a single year-end rate, instead of the
    transaction-date spot rate, misstates reported revenue. We price the gap.
    """
    total, foreign, pct = con.execute("""
        SELECT round(sum(rev_usd_list)),
               round(sum(CASE WHEN currency <> 'USD' THEN rev_usd_list END)),
               round(100 * sum(CASE WHEN currency <> 'USD' THEN rev_usd_list END)
                         / sum(rev_usd_list), 1)
        FROM recon;
    """).fetchone()

    net = con.execute("SELECT round(sum(misstatement)) FROM recon;").fetchone()[0]
    gross = con.execute("SELECT round(sum(abs(misstatement))) FROM recon;").fetchone()[0]

    per_currency = con.execute("""
        SELECT currency,
               round(sum(rev_usd_list)) AS true_usd,
               round(sum(misstatement)) AS misstatement_usd
        FROM recon
        WHERE currency <> 'USD'
        GROUP BY currency
        ORDER BY abs(sum(misstatement)) DESC, currency;
    """).fetchall()

    return _finding(
        key="currency_timing",
        title="Currency consolidation timing",
        severity="HIGH",
        value_usd=net,
        headline=(
            f"${net:,.0f} revenue misstatement from consolidating foreign sales "
            f"at a year-end rate instead of transaction-date rates."
        ),
        detail={
            "total_revenue_usd": total,
            "foreign_revenue_usd": foreign,
            "pct_foreign": pct,
            "net_misstatement_usd": net,
            "gross_movement_usd": gross,
            "per_currency": [
                {"currency": c, "true_usd": t, "misstatement_usd": m}
                for c, t, m in per_currency
            ],
            "fix": "Recognise revenue at the transaction-date spot rate.",
        },
    )


def margin_integrity(con: duckdb.DuckDBPyConnection) -> dict:
    """Is anything sold at or below cost? Are gross margins in a sane band?"""
    total_products = con.execute(
        "SELECT count(*) FROM products WHERE unit_price_usd IS NOT NULL;"
    ).fetchone()[0]

    below_cost = con.execute("""
        SELECT count(*) FROM products
        WHERE unit_price_usd IS NOT NULL
          AND unit_cost_usd  IS NOT NULL
          AND unit_price_usd <= unit_cost_usd;
    """).fetchone()[0]

    mn, mx = con.execute("""
        SELECT round(100 * min((unit_price_usd - unit_cost_usd) / unit_price_usd), 1),
               round(100 * max((unit_price_usd - unit_cost_usd) / unit_price_usd), 1)
        FROM products
        WHERE unit_price_usd > 0 AND unit_cost_usd IS NOT NULL;
    """).fetchone()

    clean = below_cost == 0
    return _finding(
        key="margin_integrity",
        title="Margin integrity",
        severity="PASS" if clean else "HIGH",
        headline=(
            f"Margins healthy: every product carries a {mn:.0f}\u2013{mx:.0f}% gross "
            f"margin; none sold at or below cost."
            if clean else
            f"{below_cost} product(s) priced at or below cost \u2014 margin leakage."
        ),
        detail={
            "products_checked": total_products,
            "products_at_or_below_cost": below_cost,
            "gross_margin_min_pct": mn,
            "gross_margin_max_pct": mx,
        },
    )


def delivery_visibility(con: duckdb.DuckDBPyConnection) -> dict:
    """How much of the order book can we measure delivery performance on?"""
    total, missing, pct = con.execute("""
        SELECT count(*),
               sum(CASE WHEN delivery_date IS NULL THEN 1 ELSE 0 END),
               round(100.0 * sum(CASE WHEN delivery_date IS NULL THEN 1 ELSE 0 END)
                          / count(*), 1)
        FROM sales;
    """).fetchone()

    return _finding(
        key="delivery_visibility",
        title="Delivery / SLA visibility",
        severity="MEDIUM",
        headline=(
            f"{pct:.0f}% of order lines carry no delivery date \u2014 delivery-SLA "
            f"performance is unmeasurable on the majority of orders."
        ),
        detail={
            "total_lines": total,
            "lines_missing_delivery_date": missing,
            "pct_missing_delivery_date": pct,
        },
    )


def referential_integrity(con: duckdb.DuckDBPyConnection) -> dict:
    """Orphaned keys and duplicate line items \u2014 the structural basics."""
    orphan_products = con.execute("""
        SELECT count(*) FROM sales s
        LEFT JOIN products p USING (product_key)
        WHERE p.product_key IS NULL;
    """).fetchone()[0]

    orphan_stores = con.execute("""
        SELECT count(*) FROM sales s
        LEFT JOIN stores st USING (store_key)
        WHERE st.store_key IS NULL;
    """).fetchone()[0]

    duplicate_lines = con.execute("""
        SELECT count(*) FROM (
            SELECT order_number, line_item, count(*) c
            FROM sales GROUP BY 1, 2 HAVING c > 1
        );
    """).fetchone()[0]

    clean = (orphan_products == 0 and orphan_stores == 0 and duplicate_lines == 0)
    return _finding(
        key="referential_integrity",
        title="Referential integrity",
        severity="PASS" if clean else "HIGH",
        headline=(
            "Clean: no orphaned product or store keys, no duplicate line items."
            if clean else
            f"{orphan_products} orphan product keys, {orphan_stores} orphan store "
            f"keys, {duplicate_lines} duplicate line items."
        ),
        detail={
            "orphan_product_keys": orphan_products,
            "orphan_store_keys": orphan_stores,
            "duplicate_line_items": duplicate_lines,
        },
    )


def revenue_recognition_cutoff(con: duckdb.DuckDBPyConnection) -> dict:
    """Revenue ordered in one fiscal year but delivered in the next.

    Under a delivery-based (control-transfer) recognition policy, this revenue
    belongs to the delivery year, not the order year. Year-crossing orders are
    the classic cutoff risk. We can only test the orders that *have* a delivery
    date \u2014 and that is itself the sharpest part of the finding.
    """
    crossing, rev_at_risk = con.execute("""
        SELECT count(*), round(sum(rev_usd_list))
        FROM recon
        WHERE delivery_date IS NOT NULL
          AND EXTRACT(year FROM order_date) <> EXTRACT(year FROM delivery_date);
    """).fetchone()
    rev_at_risk = rev_at_risk or 0

    by_year = con.execute("""
        SELECT EXTRACT(year FROM order_date)::INT    AS order_year,
               EXTRACT(year FROM delivery_date)::INT AS delivery_year,
               count(*)                              AS orders,
               round(sum(rev_usd_list))              AS revenue_usd
        FROM recon
        WHERE delivery_date IS NOT NULL
          AND EXTRACT(year FROM order_date) <> EXTRACT(year FROM delivery_date)
        GROUP BY 1, 2
        ORDER BY 1, 2;
    """).fetchall()

    # The blind spot: December (calendar year-end) orders with no delivery date
    dec_total, dec_blind, dec_pct = con.execute("""
        SELECT count(*),
               sum(CASE WHEN delivery_date IS NULL THEN 1 ELSE 0 END),
               round(100.0 * sum(CASE WHEN delivery_date IS NULL THEN 1 ELSE 0 END)
                          / count(*), 1)
        FROM sales
        WHERE EXTRACT(month FROM order_date) = 12;
    """).fetchone()

    return _finding(
        key="revenue_recognition_cutoff",
        title="Revenue-recognition cutoff",
        severity="MEDIUM",
        value_usd=rev_at_risk,
        headline=(
            f"${rev_at_risk:,.0f} of revenue ({crossing:,} orders) is ordered in "
            f"one fiscal year but delivered in the next \u2014 at risk of period "
            f"misclassification. And {dec_pct:.0f}% of December orders have no "
            f"delivery date, so the year-end cutoff is untestable on most of them."
        ),
        detail={
            "year_crossing_orders": crossing,
            "revenue_at_risk_usd": rev_at_risk,
            "by_year": [
                {"order_year": oy, "delivery_year": dy,
                 "orders": n, "revenue_usd": rv}
                for oy, dy, n, rv in by_year
            ],
            "december_orders": dec_total,
            "december_orders_without_delivery_date": dec_blind,
            "december_pct_untestable": dec_pct,
            "note": "Crossing detected on a calendar year-end; only orders with a "
                    "delivery date can be tested.",
        },
    )


def transaction_sanity(con: duckdb.DuckDBPyConnection) -> dict:
    """Generic, dataset-agnostic integrity assertions on the order book."""
    negative_lead_time = con.execute("""
        SELECT count(*) FROM sales
        WHERE delivery_date IS NOT NULL AND delivery_date < order_date;
    """).fetchone()[0]

    nonpositive_quantity = con.execute(
        "SELECT count(*) FROM sales WHERE quantity IS NULL OR quantity <= 0;"
    ).fetchone()[0]

    missing_currency = con.execute(
        "SELECT count(*) FROM sales WHERE currency IS NULL OR currency = '';"
    ).fetchone()[0]

    orders_before_store_open = con.execute("""
        SELECT count(*) FROM sales s
        JOIN stores st USING (store_key)
        WHERE st.open_date IS NOT NULL AND s.order_date < st.open_date;
    """).fetchone()[0]

    total = (negative_lead_time + nonpositive_quantity
             + missing_currency + orders_before_store_open)
    clean = total == 0
    return _finding(
        key="transaction_sanity",
        title="Transaction sanity",
        severity="PASS" if clean else "HIGH",
        headline=(
            "Clean: no impossible lead times, non-positive quantities, missing "
            "currencies, or orders predating their store's opening."
            if clean else
            f"{total} sanity violation(s) found across the order book."
        ),
        detail={
            "delivery_before_order": negative_lead_time,
            "nonpositive_quantity": nonpositive_quantity,
            "missing_currency": missing_currency,
            "orders_before_store_open": orders_before_store_open,
        },
    )


# The ordered registry of detectors the engine runs (HIGH -> MEDIUM -> PASS).
DETECTORS = [
    currency_timing,
    revenue_recognition_cutoff,
    delivery_visibility,
    margin_integrity,
    transaction_sanity,
    referential_integrity,
]
