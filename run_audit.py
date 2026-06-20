#!/usr/bin/env python3
"""
Spatium Flow — Retail Revenue Integrity
=======================================

Reconcile a retail sales export against itself, find the unexplained variance,
and price it. One command, fully reproducible.

    python run_audit.py <path-to-csv-folder> [--out OUTPUT_DIR]

The dataset is not bundled (vendor licensing). See data/README.md for the
one-time download. The headline finding on the reference dataset is a
$252,477 currency-consolidation misstatement.
"""

import argparse
import os
import sys

# Make the repo root importable regardless of where the script is invoked from.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config.schema import FILES                 # noqa: E402
from engine.loader import load                  # noqa: E402
from engine.report import run                   # noqa: E402


def _check_data_dir(data_dir: str) -> None:
    if not os.path.isdir(data_dir):
        sys.exit(
            f"\nData folder not found: {data_dir}\n"
            f"Download the Maven 'Global Electronics Retailer' dataset first.\n"
            f"See data/README.md for the link and expected files.\n"
        )
    missing = [name for name in FILES.values()
               if not os.path.isfile(os.path.join(data_dir, name))]
    if missing:
        sys.exit(
            f"\nMissing expected file(s) in {data_dir}:\n"
            + "".join(f"  - {m}\n" for m in missing)
            + "Check the folder, or update file names in config/schema.py.\n"
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Retail revenue-integrity audit (Spatium Flow)."
    )
    parser.add_argument("data_dir", help="Folder containing the retail CSV files.")
    parser.add_argument("--out", default="outputs",
                        help="Where to write findings (default: ./outputs).")
    args = parser.parse_args()

    _check_data_dir(args.data_dir)
    con = load(args.data_dir)
    run(con, args.out)


if __name__ == "__main__":
    main()
