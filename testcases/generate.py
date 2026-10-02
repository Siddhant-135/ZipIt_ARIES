"""CLI for the testcase factory: python3 testcases/generate.py"""

from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from zipcomp.factory import generate_set  # noqa: E402
from zipcomp.paths import next_set_name  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Generate the next testcases/set_NN folder")
    ap.add_argument("--config", default=os.path.join(os.path.dirname(__file__), "config.json"))
    ap.add_argument("--name", help="force a set name (default: next unused set_NN)")
    ap.add_argument("--skip-baselines", action="store_true")
    args = ap.parse_args()
    name = args.name or next_set_name()
    generate_set(args.config, out_name=name, time_baselines=not args.skip_baselines)


if __name__ == "__main__":
    main()
