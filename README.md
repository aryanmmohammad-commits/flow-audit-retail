# Retail Revenue Integrity

**A Spatium Flow engine.** Reconcile a retail sales export against itself, find
the unexplained variance, and price it — one reproducible command.

> On the reference dataset, the engine surfaces a **$252,477 revenue
> misstatement** hiding in currency-consolidation timing — a number nothing in
> a normal reporting stack would ever flag.

This is the *third engine* in the Spatium Flow line. It applies the same method
as [Flow Audit](https://github.com/aryanmmohammad-commits/flow_audit_v2) —
*reconcile → variance → price* — but to **retail sales data** rather than
CRM/billing. The detectors here are retail-specific; see **Scope** below.

---

## The method

Most revenue loss is not theft and not a bug. It lives in the **seams between
systems**, where each system is doing exactly what it was told and no one owns
the gap. The engine works the seams:

1. **Align** the raw files into clean, typed tables (the alignment layer).
2. **Build** line-level revenue from quantity × list price.
3. **Reconcile** the same revenue under a correct policy and a common shortcut.
4. **Price** the difference, and report it honestly — including what is *clean*.

## What it checks

| Detector | Question | Result on reference data |
|---|---|---|
| **Currency consolidation timing** | Does converting foreign revenue at a year-end rate (vs the transaction-date rate) misstate the books? | **$252,477** misstated · **HIGH** |
| **Revenue-recognition cutoff** | Is revenue ordered in one fiscal year but delivered in the next — sitting in the wrong period? | **$355,340** at risk (389 orders) · **MEDIUM** |
| **Delivery / SLA visibility** | What share of the order book can we measure delivery on? | 79% of lines have no delivery date · **MEDIUM** |
| **Margin integrity** | Is anything sold at or below cost? Are gross margins sane? | 49–67% margins, none below cost · **PASS** |
| **Transaction sanity** | Impossible lead times, non-positive quantities, orders predating their store? | none · **PASS** |
| **Referential integrity** | Orphaned keys? Duplicate line items? | none · **PASS** |

An audit that only ever finds problems is not trustworthy. This one reports the
clean bills as plainly as the findings, and separates a **definitive**
misstatement (the FX timing) from revenue merely **at risk** of period
misclassification (the cutoff) — never adding the two together.

## Quickstart

```bash
# 1. install (one dependency)
pip install -r requirements.txt

# 2. get the dataset (free, public) into data/raw/  — see data/README.md
#    Maven Analytics "Global Electronics Retailer"

# 3. run
python run_audit.py data/raw
```

Output goes to `outputs/`:

- `findings.json` — the full structured result (sorted, byte-stable)
- `currency_misstatement_by_line.csv` — every foreign line's FX misstatement, for audit

## Architecture

```
run_audit.py            CLI entrypoint
config/schema.py        alignment layer — file & column map (edit this to retarget)
engine/
  loader.py             staging: clean, type, build the reconciliation base (DuckDB)
  detectors.py          six independent, pluggable checks
  report.py             console report + deterministic artifacts
tests/test_engine.py    synthetic-fixture math proof + canonical integration test
docs/case-study.md      the write-up
```

Three principles hold throughout:

- **Config-driven.** No vendor column name is hard-coded in logic. Point the
  engine at a different retail export by editing `config/schema.py` only.
- **Deterministic.** Every cast is explicit and every written row is ordered, so
  repeated runs are byte-identical. *A finding you cannot reproduce to the byte
  is a finding you cannot defend.*
- **Tested.** `tests/` proves the FX math on a hand-computed fixture (runs
  anywhere) and locks the published figures against the real dataset.

```bash
python -m pytest tests/ -v      # or:  python tests/test_engine.py
```

## Scope

This is a **currency-consolidation** finding on **retail** data — not a
CRM-to-billing reconciliation. It demonstrates the Spatium Flow method on real,
messy, multi-currency data you can download and check yourself. The same
discipline, pointed at CRM, contracts, billing, and commissions, is what Flow
Audit does. The dataset is public and free but carries its own license, so it
is intentionally **not** committed here.

Full write-up: [`docs/case-study.md`](docs/case-study.md).

---

*— By Aryan Mohammaddoost. Wishing you clarity and sustained focus.*
