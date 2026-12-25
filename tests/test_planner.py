"""Unit tests for certdeals_kit.planner and CLI."""

import json
from pathlib import Path

import pytest

from certdeals_kit.cli import main
from certdeals_kit.planner import CertOption, optimize_cert_budget


def test_optimize_cert_budget_selects_free_and_best_value() -> None:
    opts = [
        CertOption("AWS-FREE", "AWS", retail_usd=150, discounted_usd=0),
        CertOption("CKA", "CNCF", retail_usd=395, discounted_usd=200),
        CertOption("RHCSA", "RedHat", retail_usd=500, discounted_usd=350),
        CertOption("AZ-104", "Azure", retail_usd=165, discounted_usd=80),
    ]
    plan = optimize_cert_budget(opts, budget_usd=300)
    assert "AWS-FREE" in plan.selected_codes
    assert "CKA" in plan.selected_codes
    assert "AZ-104" in plan.selected_codes
    assert "RHCSA" not in plan.selected_codes
    assert plan.total_cost_usd == 280
    assert plan.total_savings_usd == (150 + 395 + 165) - 280


def test_cli_audit_and_optimize(capsys: pytest.CaptureFixture[str]) -> None:
    deals_path = Path(__file__).resolve().parents[1] / "data" / "deals.json"
    assert main(["audit", str(deals_path), "--as-of", "2026-12-25"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["total_deals"] >= 1

    opts_json = json.dumps([{"code": "SAA", "vendor": "AWS", "retail_usd": 150, "discounted_usd": 75}])
    assert main(["optimize", "--budget", "100", "--options-json", opts_json]) == 0
    opt_out = json.loads(capsys.readouterr().out)
    assert opt_out["selected_codes"] == ["SAA"]
