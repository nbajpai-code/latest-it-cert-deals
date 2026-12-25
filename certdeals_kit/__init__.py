"""IT Certification Deals Validator, ROI Scorer & Budget Optimizer."""

from certdeals_kit.__version__ import __version__
from certdeals_kit.analyzer import (
    DealAuditReport,
    DealScore,
    audit_deals_payload,
    parse_value_usd,
)

__all__ = [
    "__version__",
    "DealAuditReport",
    "DealScore",
    "audit_deals_payload",
    "parse_value_usd",
]
