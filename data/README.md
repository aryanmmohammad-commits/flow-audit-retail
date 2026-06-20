# Data

This repository **does not** include the dataset, by design. The figures here
come from a public dataset that is free to download but carries its own license,
so it is kept out of version control (see `.gitignore`). This also keeps the
proof honest: you fetch the same raw data and confirm the number yourself.

## Dataset

**Maven Analytics — "Global Electronics Retailer"** (free, public)

A fictional multinational electronics retailer with ~62,000 order lines across
2016–2020, sold in five currencies (USD, EUR, GBP, CAD, AUD).

Download it from the Maven Analytics Data Playground:
<https://www.mavenanalytics.io/data-playground>
(search for *Global Electronics Retailer*).

## Where to put it

Unzip the CSVs into `data/raw/` so the folder looks like this:

```
data/raw/
├── sales_2016_2020.csv
├── Products.csv
├── Exchange_Rates.csv
├── Stores.csv
└── Data_Dictionary.csv
```

Then run from the repository root:

```bash
python run_audit.py data/raw
```

The engine expects those file names. If your copy uses different names or
columns, change them in one place: `config/schema.py`.
