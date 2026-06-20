"""
Loader / staging layer
======================

Reads the raw CSV exports, cleans and types them, and builds the reconciliation
base on which every detector runs. Two design rules:

1. Read everything as text first, then cast explicitly. Vendor exports are messy
   (prices like "$6.62 ", dates as M/D/Y, blank delivery dates). Letting the
   parser guess types is how silent errors get in. We make every cast explicit
   so the result is deterministic and auditable.

2. Build USD revenue two ways so the reconciliation is honest:
     - at the transaction-date spot rate  (correct under revenue recognition)
     - at a single year-end rate           (the common shortcut)
   The gap between them is the misstatement we price.
"""

from __future__ import annotations
import duckdb

from config.schema import FILES, COLUMNS, DATE_FORMAT, REPORTING_CURRENCY


def _col(table: str, logical: str) -> str:
    """Return the raw source column name for a logical field, quoted for SQL."""
    return '"' + COLUMNS[table][logical] + '"'


def _money(expr: str) -> str:
    """Clean a money string like '$1,299.00 ' into a DOUBLE."""
    return f"TRY_CAST(replace(replace(trim({expr}), '$', ''), ',', '') AS DOUBLE)"


def _date(expr: str) -> str:
    """Parse a date string in the configured format; blanks become NULL."""
    return (
        f"CASE WHEN {expr} IS NULL OR {expr} = '' THEN NULL "
        f"ELSE strptime({expr}, '{DATE_FORMAT}') END"
    )


def load(data_dir: str) -> duckdb.DuckDBPyConnection:
    """Stage all raw files and build the reconciliation base. Returns a live
    in-memory DuckDB connection with these objects available:

        sales, products, fx, stores   -- cleaned, typed source tables
        recon                          -- line-level revenue + FX reconciliation
    """
    data_dir = data_dir.rstrip("/")
    con = duckdb.connect()

    def read(table: str) -> str:
        path = f"{data_dir}/{FILES[table]}"
        return f"read_csv_auto('{path}', header=true, all_varchar=true)"

    # ---- sales -----------------------------------------------------------
    con.execute(f"""
        CREATE TABLE sales AS SELECT
            {_col('sales','order_number')}::BIGINT          AS order_number,
            {_col('sales','line_item')}::INT                AS line_item,
            {_date(_col('sales','order_date'))}             AS order_date,
            {_date(_col('sales','delivery_date'))}          AS delivery_date,
            {_col('sales','product_key')}::INT              AS product_key,
            {_col('sales','store_key')}::INT                AS store_key,
            {_col('sales','quantity')}::INT                 AS quantity,
            {_col('sales','currency')}                      AS currency
        FROM {read('sales')};
    """)

    # ---- products --------------------------------------------------------
    con.execute(f"""
        CREATE TABLE products AS SELECT
            {_col('products','product_key')}::INT           AS product_key,
            {_money(_col('products','unit_cost_usd'))}      AS unit_cost_usd,
            {_money(_col('products','unit_price_usd'))}     AS unit_price_usd,
            {_col('products','category')}                   AS category,
            {_col('products','subcategory')}                AS subcategory,
            {_col('products','brand')}                      AS brand
        FROM {read('products')};
    """)

    # ---- exchange rates (local units per 1 USD) --------------------------
    con.execute(f"""
        CREATE TABLE fx AS SELECT
            {_date(_col('exchange_rates','rate_date'))}     AS rate_date,
            {_col('exchange_rates','currency')}             AS currency,
            TRY_CAST({_col('exchange_rates','rate')} AS DOUBLE) AS rate
        FROM {read('exchange_rates')};
    """)

    # ---- stores ----------------------------------------------------------
    # open_date is only used by the transaction-sanity detector.
    con.execute(f"""
        CREATE TABLE stores AS SELECT
            {_col('stores','store_key')}::INT               AS store_key,
            {_col('stores','country')}                      AS country,
            {_date(_col('stores','open_date'))}             AS open_date
        FROM {read('stores')};
    """)

    # ---- line-level revenue at list (USD anchor of truth) ----------------
    con.execute("""
        CREATE TABLE line AS SELECT
            s.*,
            p.unit_price_usd,
            p.unit_cost_usd,
            s.quantity * p.unit_price_usd AS rev_usd_list
        FROM sales s
        LEFT JOIN products p USING (product_key);
    """)

    # ---- transaction-date spot rate (latest rate on/before order_date) ---
    con.execute("""
        CREATE TABLE line_txn AS SELECT
            l.*, f.rate AS rate_txn
        FROM line l
        ASOF LEFT JOIN fx f
          ON l.currency = f.currency
         AND l.order_date >= f.rate_date;
    """)

    # ---- year-end rate (last available rate per currency per year) -------
    con.execute("""
        CREATE TABLE year_end_rate AS SELECT
            currency,
            EXTRACT(year FROM rate_date)        AS yr,
            last(rate ORDER BY rate_date)       AS rate_yend
        FROM fx
        GROUP BY 1, 2;
    """)

    # ---- reconciliation base ---------------------------------------------
    # local_amount = rev_usd_list * rate_txn   (what the customer paid, local)
    # consolidate back to USD under each policy; the difference is the misstatement
    con.execute(f"""
        CREATE TABLE recon AS SELECT
            t.*,
            y.rate_yend,
            t.rev_usd_list                                        AS usd_correct,
            (t.rev_usd_list * t.rate_txn) / y.rate_yend           AS usd_shortcut,
            (t.rev_usd_list * t.rate_txn) / y.rate_yend
                - t.rev_usd_list                                  AS misstatement
        FROM line_txn t
        JOIN year_end_rate y
          ON t.currency = y.currency
         AND EXTRACT(year FROM t.order_date) = y.yr;
    """)

    con.execute(f"CREATE VIEW _meta AS SELECT '{REPORTING_CURRENCY}' AS reporting_currency;")
    return con
