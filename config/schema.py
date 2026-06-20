"""
Alignment layer
===============

The engine never hard-codes a vendor's column names into its logic. Instead,
every raw file and field is declared here once, and the loader reads from this
map. Point the engine at a different retail export by editing this file only —
the detectors and SQL never change.

This is the same discipline behind everything Spatium Flow builds: separate the
*shape of the data you were given* from the *question you are asking of it*.

The defaults below match the Maven Analytics "Global Electronics Retailer"
dataset (free, public). See data/README.md for how to obtain it.
"""

# Files expected inside the data folder passed to the engine.
FILES = {
    "sales": "sales_2016_2020.csv",
    "products": "Products.csv",
    "exchange_rates": "Exchange_Rates.csv",
    "stores": "Stores.csv",
}

# Logical column name  ->  raw column name in the source CSV.
COLUMNS = {
    "sales": {
        "order_number": "Order Number",
        "line_item": "Line Item",
        "order_date": "Order Date",
        "delivery_date": "Delivery Date",
        "product_key": "ProductKey",
        "store_key": "StoreKey",
        "quantity": "Quantity",
        "currency": "Currency Code",
    },
    "products": {
        "product_key": "ProductKey",
        "unit_cost_usd": "Unit Cost USD",
        "unit_price_usd": "Unit Price USD",
        "category": "Category",
        "subcategory": "Subcategory",
        "brand": "Brand",
    },
    "exchange_rates": {
        "rate_date": "Date",
        "currency": "Currency",
        "rate": "Exchange",   # local currency units per 1 USD
    },
    "stores": {
        "store_key": "StoreKey",
        "country": "Country",
        "open_date": "Open Date",
    },
}

# How dates are written in the source files (strftime/strptime format).
DATE_FORMAT = "%m/%d/%Y"

# The currency every other currency is consolidated back into for reporting.
REPORTING_CURRENCY = "USD"
