"""Schema validator, expiry watchdog, and ROI scorer for IT certification deals."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any, Dict, List, Optional

_REQUIRED_KEYS = ("id", "provider", "title", "status")
_DOLLAR_RE = re.compile(r"\$\s*([0-9][0-9,]*(?:\.[0-9]+)?)")
_ISO_DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")


@dataclass(frozen=True)
class DealScore:
    """Normalized deal scoring record with savings estimate and expiry urgency."""

    deal_id: str
    provider: str
    title: str
    status: str
    cert_count: int
    estimated_max_savings_usd: float
    urgency_tier: str
    days_remaining: Optional[int]
    roi_score: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DealAuditReport:
    """Aggregate audit summary across a certification deals dataset."""

    total_deals: int
    active_deals: int
    duplicate_ids: List[str]
    schema_errors: List[str]
    providers: Dict[str, int]
    total_estimated_savings_usd: float
    ranked_deals: List[DealScore]
    digest_sha256: str

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["ranked_deals"] = [d.to_dict() for d in self.ranked_deals]
        return data


def parse_value_usd(value_text: str) -> float:
    """Extract the maximum USD savings figure from a free-text value string."""
    if not value_text:
        return 0.0
    matches = _DOLLAR_RE.findall(str(value_text))
    if not matches:
        return 0.0
    return round(max(float(m.replace(",", "")) for m in matches), 2)


def _classify_expiry(raw_expiry: str, reference_date: date) -> tuple[str, Optional[int]]:
    match = _ISO_DATE_RE.search(str(raw_expiry or ""))
    if not match:
        return ("ONGOING", None)
    exp = date.fromisoformat(match.group(1))
    delta = (exp - reference_date).days
    if delta < 0:
        return ("EXPIRED", delta)
    if delta <= 14:
        return ("CRITICAL", delta)
    if delta <= 45:
        return ("SOON", delta)
    return ("ACTIVE", delta)


def audit_deals_payload(
    payload: Dict[str, Any],
    reference_date: Optional[date] = None,
) -> DealAuditReport:
    """Validate deal schema, flag duplicates/expiries, and rank deals by ROI."""
    today = reference_date or date.today()
    deals = payload.get("deals")
    if not isinstance(deals, list):
        raise ValueError("Payload must contain a 'deals' list.")

    seen_ids: set[str] = set()
    duplicates: List[str] = []
    errors: List[str] = []
    providers: Dict[str, int] = {}
    ranked: List[DealScore] = []
    active_count = 0
    total_savings = 0.0

    for idx, deal in enumerate(deals):
        if not isinstance(deal, dict):
            errors.append(f"deals[{idx}] is not an object")
            continue
        missing = [k for k in _REQUIRED_KEYS if k not in deal]
        if missing:
            errors.append(f"deals[{idx}] missing required keys: {missing}")
            continue

        deal_id = str(deal["id"])
        if deal_id in seen_ids:
            duplicates.append(deal_id)
        seen_ids.add(deal_id)

        provider = str(deal["provider"])
        providers[provider] = providers.get(provider, 0) + 1

        status = str(deal["status"]).lower()
        certs = deal.get("certifications")
        if isinstance(certs, list):
            cert_count = len(certs)
        elif deal.get("certification"):
            cert_count = 1
        else:
            cert_count = 0
        savings = parse_value_usd(str(deal.get("value", "")))
        urgency, days_left = _classify_expiry(
            str(
                deal.get("end_date")
                or deal.get("expiration_date")
                or deal.get("voucher_expiration")
                or ""
            ),
            today,
        )
        if status == "expired" and urgency == "ONGOING":
            urgency = "EXPIRED"

        is_active = status == "active" and urgency != "EXPIRED"
        if is_active:
            active_count += 1
            total_savings += savings

        urgency_bonus = {"CRITICAL": 25.0, "SOON": 12.0, "ACTIVE": 5.0, "ONGOING": 8.0}.get(urgency, -50.0)
        roi = round(savings * 0.4 + cert_count * 15.0 + urgency_bonus, 2) if is_active else 0.0

        ranked.append(
            DealScore(
                deal_id=deal_id,
                provider=provider,
                title=str(deal["title"]),
                status=status,
                cert_count=cert_count,
                estimated_max_savings_usd=savings,
                urgency_tier=urgency,
                days_remaining=days_left,
                roi_score=roi,
            )
        )

    ranked.sort(key=lambda d: (-d.roi_score, d.deal_id))
    digest_body = json.dumps(
        {"total": len(deals), "active": active_count, "top": [d.deal_id for d in ranked[:5]]},
        sort_keys=True,
    )
    digest = hashlib.sha256(digest_body.encode("utf-8")).hexdigest()

    return DealAuditReport(
        total_deals=len(deals),
        active_deals=active_count,
        duplicate_ids=sorted(set(duplicates)),
        schema_errors=errors,
        providers=dict(sorted(providers.items())),
        total_estimated_savings_usd=round(total_savings, 2),
        ranked_deals=ranked,
        digest_sha256=digest,
    )
