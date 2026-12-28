"""Unit tests for certdeals_kit.analyzer."""

import json
from datetime import date
from pathlib import Path

from certdeals_kit.analyzer import audit_deals_payload, parse_value_usd


def test_parse_value_usd_extracts_max() -> None:
    assert parse_value_usd("$150–$300 per exam saved") == 300.0
    assert parse_value_usd("Up to $1,200 discount") == 1200.0
    assert parse_value_usd("Free badge") == 0.0


def test_audit_deals_payload_ranks_and_flags_expiry() -> None:
    payload = {
        "deals": [
            {
                "id": "aws-1",
                "provider": "AWS",
                "title": "AWS Voucher",
                "status": "active",
                "certifications": ["CLF-C02", "SAA-C03"],
                "value": "$150-$300",
                "expiration_date": "2026-12-30",
            },
            {
                "id": "old-1",
                "provider": "Azure",
                "title": "Expired Deal",
                "status": "active",
                "certifications": ["AZ-900"],
                "value": "$99",
                "expiration_date": "2026-01-01",
            },
        ]
    }
    report = audit_deals_payload(payload, reference_date=date(2026, 12, 25))
    assert report.total_deals == 2
    assert report.active_deals == 1
    assert report.ranked_deals[0].deal_id == "aws-1"
    assert report.ranked_deals[0].urgency_tier == "CRITICAL"
    assert report.ranked_deals[1].urgency_tier == "EXPIRED"
    assert len(report.digest_sha256) == 64


def test_audit_deals_payload_handles_end_date_and_expired_status() -> None:
    payload = {
        "deals": [
            {
                "id": "ending-soon",
                "provider": "AWS",
                "title": "Farewell Voucher",
                "status": "active",
                "ongoing": False,
                "end_date": "2026-12-31",
                "certifications": ["CLF-C02"],
                "value": "$100 saved",
            },
            {
                "id": "explicit-expired",
                "provider": "ISC2",
                "title": "Closed Program",
                "status": "expired",
                "ongoing": False,
                "certifications": ["CC"],
                "value": "$199 saved",
            },
        ]
    }
    report = audit_deals_payload(payload, reference_date=date(2026, 12, 28))
    assert report.active_deals == 1
    by_id = {d.deal_id: d for d in report.ranked_deals}
    assert by_id["ending-soon"].urgency_tier == "CRITICAL"
    assert by_id["ending-soon"].days_remaining == 3
    assert by_id["explicit-expired"].urgency_tier == "EXPIRED"
    assert by_id["explicit-expired"].roi_score == 0.0


def test_real_repo_deals_json_validates() -> None:
    deals_path = Path(__file__).resolve().parents[1] / "data" / "deals.json"
    data = json.loads(deals_path.read_text(encoding="utf-8"))
    report = audit_deals_payload(data, reference_date=date(2026, 12, 28))
    assert report.total_deals >= 1
    assert report.schema_errors == []
    assert report.duplicate_ids == []
