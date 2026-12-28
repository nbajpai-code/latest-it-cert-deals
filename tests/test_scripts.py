"""Unit tests for automation scripts (README generator, RSS scraper, Black Friday formatter)."""

from datetime import date, datetime
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import daily_cert_deals  # noqa: E402
import generate_readme  # noqa: E402
import update_blackfriday  # noqa: E402


def test_generate_readme_preserves_badges_and_formats_labels() -> None:
    sample = {
        "deals": [
            {
                "id": "expired-1",
                "provider": "OldVendor",
                "title": "Expired Offer",
                "status": "active",
                "ongoing": False,
                "end_date": "2026-01-01",
                "value": "$50 saved",
                "links": {"main": "https://example.com/old"},
            },
            {
                "id": "active-1",
                "provider": "Oracle",
                "title": "OCI Free",
                "status": "active",
                "ongoing": True,
                "value": "$190 saved",
                "links": {"main": "https://mylearn.oracle.com/", "cloud_free": "https://www.oracle.com/cloud/free/"},
            },
        ],
        "beta_sources": [],
    }
    md = generate_readme.generate_readme(sample, today=date(2026, 12, 28))
    assert "actions/workflows/ci.yml/badge.svg" in md
    assert "img.shields.io/github/v/release" in md
    assert "certdeals-cli audit data/deals.json" in md
    assert "[Cloud Free](https://www.oracle.com/cloud/free/)" in md
    assert "OldVendor" not in md
    assert "1 deal(s) have expired" in md


def test_parse_rss_and_atom_strict_filtering() -> None:
    rss_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel>
      <item>
        <title>Copilot in Outlook: New agentic experiences for email</title>
        <link>https://example.com/outlook</link>
        <pubDate>Sun, 27 Dec 2026 12:00:00 +0000</pubDate>
        <description>Free update announced with example code and cyberattacks defense picks.</description>
      </item>
      <item>
        <title>Register now: Free Azure AZ-900 Certification Exam Voucher</title>
        <link>https://example.com/az900</link>
        <pubDate>Sun, 27 Dec 2026 12:00:00 +0000</pubDate>
        <description>Earn a free certification voucher for AZ-900.</description>
      </item>
    </channel></rss>"""

    ref_now = datetime(2026, 12, 28, 12, 0, 0)
    items = daily_cert_deals.parse_rss_content(
        rss_xml,
        "Microsoft Learn",
        strict_cert_filter=True,
        lookback_days=14,
        now=ref_now,
    )
    assert len(items) == 1
    assert items[0]["link"] == "https://example.com/az900"
    assert items[0]["date"] == "2026-12-27"

    atom_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <title>New Beta Exam for Kubernetes CKA</title>
        <link href="https://example.com/cka-beta" />
        <updated>2026-12-26T10:00:00Z</updated>
        <summary>50% discount on beta exam registration.</summary>
      </entry>
    </feed>"""

    atom_items = daily_cert_deals.parse_rss_content(
        atom_xml,
        "CNCF",
        strict_cert_filter=True,
        lookback_days=14,
        now=ref_now,
    )
    assert len(atom_items) == 1
    assert atom_items[0]["link"] == "https://example.com/cka-beta"
    assert atom_items[0]["date"] == "2026-12-26"


def test_update_blackfriday_slugify_and_output_path() -> None:
    assert update_blackfriday.slugify_heading("🎓 Reference & Education") == "reference-education"
    assert update_blackfriday.OUTPUT_FILE.endswith(str(Path("archive") / "blackfriday.md"))


def test_github_workflows_are_valid_yaml() -> None:
    yaml = __import__("pytest").importorskip("yaml")
    workflows_dir = ROOT / ".github" / "workflows"
    workflow_files = sorted(workflows_dir.glob("*.yml"))
    assert len(workflow_files) >= 4
    for wf in workflow_files:
        parsed = yaml.safe_load(wf.read_text(encoding="utf-8"))
        assert isinstance(parsed, dict), f"{wf.name} did not parse to a YAML mapping"
        assert "jobs" in parsed, f"{wf.name} missing top-level 'jobs'"
