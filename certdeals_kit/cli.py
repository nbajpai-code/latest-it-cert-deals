"""Zero-dependency CLI for certdeals-kit."""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from typing import List, Optional

from certdeals_kit.__version__ import __version__
from certdeals_kit.analyzer import audit_deals_payload
from certdeals_kit.planner import CertOption, optimize_cert_budget


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="certdeals-cli", description="IT Certification Deals Audit & Budget CLI")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    au = sub.add_parser("audit", help="Validate and rank deals from a deals.json file")
    au.add_argument("path", default="data/deals.json", nargs="?", help="Path to deals.json")
    au.add_argument("--as-of", default="", help="Reference ISO date YYYY-MM-DD")

    opt = sub.add_parser("optimize", help="Optimize certification purchases within a USD budget")
    opt.add_argument("--budget", type=int, required=True, help="Budget in USD")
    opt.add_argument("--options-json", required=True, help="JSON list of {code, vendor, retail_usd, discounted_usd}")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "audit":
        payload = json.loads(Path(args.path).read_text(encoding="utf-8"))
        ref = date.fromisoformat(args.as_of) if args.as_of else date.today()
        print(json.dumps(audit_deals_payload(payload, reference_date=ref).to_dict(), indent=2))
    elif args.command == "optimize":
        raw = json.loads(args.options_json)
        opts = [CertOption(**item) for item in raw]
        print(json.dumps(optimize_cert_budget(opts, budget_usd=args.budget).to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
