#!/usr/bin/env python3
"""
daily_cert_deals.py
-------------------
Scrapes RSS/Atom feeds from major IT certification and cloud vendors and
produces a daily Markdown report saved to cert-deals-update.md.

Sources:
  - AWS Training & Certification Blog RSS
  - Microsoft TechCommunity Blog RSS (strictly filtered for certs/exams)
  - Google Cloud Blog RSS (strictly filtered for certs/skills)
  - Cisco Learning & Developer Blog RSS
  - CNCF & Linux.com RSS (strictly filtered for certs/training discounts)
  - GitHub Blog RSS (strictly filtered for certs/student offers)
"""

from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import json
import os
import re
import time
import warnings

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
import requests

try:
    from dateutil import parser as dateutil_parser
except ImportError:  # pragma: no cover - optional fallback
    dateutil_parser = None

# ---------------------------------------------------------------------------
# Relevance keywords
# ---------------------------------------------------------------------------
# Broad vendor blogs (Microsoft TechCommunity, Google Cloud, Linux.com, CNCF,
# GitHub) cover many non-certification topics and MUST match CERT_CONTEXT_KEYWORDS.
CERT_CONTEXT_KEYWORDS = [
    'certification', 'certifications', 'exam', 'exams',
    'voucher', 'vouchers', 'beta exam', 'skill badge', 'digital badge',
    'applied skills', 'training day', 'skills challenge',
    'get certified', 'pearson vue', 'webassessor',
    'clf-c02', 'aif-c01', 'saa-c03', 'dva-c02', 'soa-c02',
    'az-900', 'az-104', 'ai-900', 'dp-900', 'sc-900',
    'kcna', 'ckad', 'cka', 'cks', 'lfcs', 'ccna', 'ccnp', 'devnet',
    'comptia', 'cissp', 'oci foundations', 'cloud practitioner',
    'solutions architect', 'developer associate', 'cloud engineer',
    'student developer pack',
]

# Dedicated training/cert feeds (AWS Training & Certification, Cisco Learning)
# also match high-signal exam/deal terms.
DEAL_KEYWORDS = [
    'exam', 'certification', 'certified', 'beta', 'free', 'discount',
    'voucher', 'retake', 'new cert', 'associate', 'practitioner',
    'challenge', 'promo', 'no cost', 'waived', 'complimentary',
    'badge', 'coupon', 'register now', 'skill builder', 'training',
    'updated', 'retired', 'retiring',
]

# Compiled word-boundary patterns so "exam" does not match "example" and
# "cks" does not match "attacks" or "picks".
_CERT_CONTEXT_RE = re.compile(
    r'\b(?:' + '|'.join(re.escape(kw) for kw in CERT_CONTEXT_KEYWORDS) + r')\b',
    re.IGNORECASE,
)
_DEAL_KEYWORD_RE = re.compile(
    r'\b(?:' + '|'.join(re.escape(kw) for kw in DEAL_KEYWORDS) + r')\b',
    re.IGNORECASE,
)

LOOKBACK_DAYS = 14


def fetch_rss(url, timeout=15):
    """Fetch raw bytes from an RSS/Atom feed URL. Returns None on failure."""
    headers = {
        'User-Agent': (
            'Mozilla/5.0 (compatible; CertDealsBot/1.0; '
            '+https://github.com/nbajpai-code/latest-it-cert-deals)'
        )
    }
    try:
        response = requests.get(url, timeout=timeout, headers=headers)
        response.raise_for_status()
        return response.content
    except Exception as e:
        print(f"  ⚠️  Error fetching {url}: {e}")
        return None


def parse_feed_date(date_str):
    """Parse RSS (RFC 2822) or Atom (ISO 8601) timestamps into naive UTC datetime."""
    if not date_str:
        return None
    cleaned = date_str.strip()

    try:
        dt = parsedate_to_datetime(cleaned)
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    except (TypeError, ValueError):
        pass

    if dateutil_parser is not None:
        try:
            dt = dateutil_parser.parse(cleaned)
            if dt.tzinfo is not None:
                dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
            return dt
        except (TypeError, ValueError, OverflowError):
            pass

    for fmt in (
        '%Y-%m-%dT%H:%M:%SZ',
        '%Y-%m-%dT%H:%M:%S',
        '%Y-%m-%d',
    ):
        try:
            return datetime.strptime(cleaned[:len(fmt)], fmt)
        except ValueError:
            continue

    return None


def extract_link(entry):
    """Extract URL from RSS <link>text</link> or Atom <link href='...'/>."""
    links = entry.find_all('link')
    for link_tag in links:
        href = link_tag.get('href')
        if href and link_tag.get('rel') in (None, 'alternate', ['alternate']):
            return href.strip()
    for link_tag in links:
        href = link_tag.get('href')
        if href:
            return href.strip()
        text = link_tag.get_text(strip=True)
        if text:
            return text
        # In html.parser fallback, <link> is treated as a void element and the URL
        # follows immediately as a NavigableString sibling.
        sibling = link_tag.next_sibling
        if isinstance(sibling, str) and sibling.strip().startswith(('http://', 'https://')):
            return sibling.strip()
    return ''


def parse_rss_content(
    content,
    source_label,
    strict_cert_filter=False,
    lookback_days=LOOKBACK_DAYS,
    now=None,
):
    """Parse RSS/Atom XML bytes and filter for recent, relevant items."""
    if not content:
        return []

    try:
        soup = BeautifulSoup(content, 'xml')
    except Exception:
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore', category=XMLParsedAsHTMLWarning)
            soup = BeautifulSoup(content, 'html.parser')

    entries = soup.find_all('item') or soup.find_all('entry')
    deals = []
    ref_now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    cutoff = ref_now - timedelta(days=lookback_days)

    for entry in entries:
        title_tag = entry.find('title')
        date_tag = (
            entry.find('pubDate')
            or entry.find('pubdate')
            or entry.find('published')
            or entry.find('updated')
            or entry.find('dc:date')
        )
        desc_tag = (
            entry.find('description')
            or entry.find('summary')
            or entry.find('content')
        )

        title = title_tag.get_text(strip=True) if title_tag else ''
        link = extract_link(entry)
        description = desc_tag.get_text(strip=True) if desc_tag else ''
        date_str = date_tag.get_text(strip=True) if date_tag else ''

        if not title or not link:
            continue

        pub_date = parse_feed_date(date_str)
        if pub_date is not None and pub_date < cutoff:
            continue

        haystack = f"{title} {description}"

        if strict_cert_filter:
            # General vendor blogs must mention a certification/exam term in the title
            # to avoid false positives from long article bodies (e.g. driver certs or API credentials).
            if not _CERT_CONTEXT_RE.search(title):
                continue
        else:
            if not _DEAL_KEYWORD_RE.search(haystack):
                continue

        deals.append({
            'source': source_label,
            'title': title,
            'link': link,
            'date': pub_date.strftime('%Y-%m-%d') if pub_date else 'Unknown',
        })

    return deals


def parse_rss_feed(url, source_label, strict_cert_filter=False):
    """Fetch and parse an RSS/Atom feed URL."""
    content = fetch_rss(url)
    return parse_rss_content(
        content,
        source_label,
        strict_cert_filter=strict_cert_filter,
    )


# ---------------------------------------------------------------------------
# Per-provider parsers
# ---------------------------------------------------------------------------

def parse_aws_training():
    """AWS Training & Certification blog RSS (dedicated cert/training feed)."""
    print("  🔍 AWS Training & Certification...")
    deals = parse_rss_feed(
        'https://aws.amazon.com/blogs/training-and-certification/feed/',
        'AWS Training',
        strict_cert_filter=False,
    )
    print(f"     → {len(deals)} item(s) found")
    return deals


def parse_microsoft_learn():
    """Microsoft TechCommunity blog RSS — strictly filtered for cert/exam posts."""
    print("  🔍 Microsoft Learn...")
    deals = parse_rss_feed(
        'https://techcommunity.microsoft.com/t5/s/gxcuf89792/rss/Community?interaction.style=blog',
        'Microsoft Learn',
        strict_cert_filter=True,
    )
    print(f"     → {len(deals)} item(s) found")
    return deals


def parse_google_cloud():
    """Google Cloud blog — strictly filtered for certification/skills posts."""
    print("  🔍 Google Cloud Blog...")
    deals = parse_rss_feed(
        'https://cloudblog.withgoogle.com/rss/',
        'Google Cloud',
        strict_cert_filter=True,
    )
    print(f"     → {len(deals)} item(s) found")
    return deals


def parse_cisco_learning():
    """Cisco Learning & Developer blogs."""
    print("  🔍 Cisco Learning Network...")
    deals = parse_rss_feed(
        'https://blogs.cisco.com/learning/feed',
        'Cisco Learning',
        strict_cert_filter=False,
    )
    deals.extend(
        parse_rss_feed(
            'https://blogs.cisco.com/developer/feed',
            'Cisco DevNet',
            strict_cert_filter=True,
        )
    )
    print(f"     → {len(deals)} item(s) found")
    return deals


def parse_linux_cncf():
    """CNCF & Linux.com blogs — strictly filtered for Kubernetes/Linux certs."""
    print("  🔍 CNCF & Linux Foundation...")
    deals = parse_rss_feed(
        'https://www.cncf.io/blog/feed/',
        'CNCF',
        strict_cert_filter=True,
    )
    deals.extend(
        parse_rss_feed(
            'https://www.linux.com/feed/',
            'Linux.com',
            strict_cert_filter=True,
        )
    )
    print(f"     → {len(deals)} item(s) found")
    return deals


def parse_github_blog():
    """GitHub Blog — strictly filtered for certifications & student offers."""
    print("  🔍 GitHub Blog...")
    deals = parse_rss_feed(
        'https://github.blog/feed/',
        'GitHub',
        strict_cert_filter=True,
    )
    print(f"     → {len(deals)} item(s) found")
    return deals


# ---------------------------------------------------------------------------
# Report generation
# ---------------------------------------------------------------------------

def load_active_deals(deals_path=None, today=None):
    """Load currently active deals from data/deals.json for the report header."""
    path = deals_path or os.path.join(os.path.dirname(__file__), '..', 'data', 'deals.json')
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        ref_today = today or datetime.now(timezone.utc).date()
        active = []
        for d in data.get('deals', []):
            if str(d.get('status', '')).lower() != 'active':
                continue
            if d.get('ongoing'):
                active.append(d)
                continue
            end_date_str = d.get('end_date') or d.get('expiration_date')
            if end_date_str:
                try:
                    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
                    if end_date >= ref_today:
                        active.append(d)
                except ValueError:
                    active.append(d)
            else:
                active.append(d)
        return active
    except Exception as e:
        print(f"  ⚠️  Could not load deals.json: {e}")
        return []


def generate_report(news_items, active_deals=None, today=None):
    ref_today = today or datetime.now(timezone.utc).date()
    today_str = ref_today.strftime('%Y-%m-%d')
    deals_list = load_active_deals(today=ref_today) if active_deals is None else active_deals

    md = f"""# 📊 Daily IT Certification Deal Tracker
**Last Updated:** {today_str}  
**Status:** Automated check completed ✅

---

## 🎯 Currently Active Free / Discounted Programs ({len(deals_list)} active)

"""
    if deals_list:
        for d in deals_list:
            label = f"{d.get('provider', '')} — {d.get('title', '')}"
            value = d.get('value', '')
            links = d.get('links', {})
            url = links.get('main', links.get('cert', '#'))
            expiry = 'Ongoing' if d.get('ongoing') else (
                d.get('end_date') or d.get('expiration_date') or 'Check source'
            )
            md += f"- **[{label}]({url})** — {value} _(Expires: {expiry})_\n"
    else:
        md += "_No active deals found in deals.json at this time._\n"

    md += f"""
---

## 📰 Latest Certification News (Last {LOOKBACK_DAYS} Days)

"""
    if news_items:
        seen = set()
        unique_items = []
        for item in news_items:
            key = item['title'].lower().strip()
            if key not in seen:
                seen.add(key)
                unique_items.append(item)

        unique_items.sort(key=lambda x: x.get('date', ''), reverse=True)
        for item in unique_items:
            md += f"- **[{item['source']}]** [{item['title']}]({item['link']}) _({item['date']})_\n"
    else:
        md += (
            "_No new certification deal announcements detected in the last "
            f"{LOOKBACK_DAYS} days. Check the quick links below for manual verification._\n"
        )

    md += """
---

## 🔗 Quick Links for Manual Checks

| Vendor | Direct Link |
|--------|-------------|
| Microsoft Learn Credentials | [learn.microsoft.com/credentials](https://learn.microsoft.com/en-us/credentials/) |
| Microsoft Virtual Training Days | [microsoft.com/events](https://www.microsoft.com/en-us/events) |
| AWS Training & Cert Blog | [aws.amazon.com/blogs/training-and-certification](https://aws.amazon.com/blogs/training-and-certification/) |
| AWS Builder Center | [builder.aws.com](https://builder.aws.com/) |
| Google Cloud Certs | [cloud.google.com/learn/certification](https://cloud.google.com/learn/certification) |
| Google Skills | [skills.google](https://www.skills.google/) |
| CompTIA Network of Experts | [comptia.org/network-of-experts](https://www.comptia.org/how-to-shape-the-future/network-of-experts) |
| (ISC)² Exams | [isc2.org/exams](https://www.isc2.org/exams) |
| Oracle MyLearn | [mylearn.oracle.com](https://mylearn.oracle.com/) |
| Cisco Learning Network | [learningnetwork.cisco.com](https://learningnetwork.cisco.com/s/) |
| Linux Foundation Training | [training.linuxfoundation.org](https://training.linuxfoundation.org/) |
| Fortinet Training Institute | [training.fortinet.com](https://training.fortinet.com/) |
| r/certifications | [reddit.com/r/certifications](https://reddit.com/r/certifications) |
"""
    return md


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print('\n🔍 Scanning certification feeds...\n')

    news_items = []
    parsers = [
        parse_aws_training,
        parse_microsoft_learn,
        parse_google_cloud,
        parse_cisco_learning,
        parse_linux_cncf,
        parse_github_blog,
    ]

    for parser in parsers:
        try:
            news_items.extend(parser())
        except Exception as e:
            print(f"  ❌ Parser {parser.__name__} failed: {e}")
        time.sleep(0.5)

    # Deduplicate count
    unique_titles = {item['title'].lower().strip() for item in news_items}
    print(f'\n✅ Total unique items found across all sources: {len(unique_titles)}')

    report = generate_report(news_items)

    output_path = os.path.join(os.path.dirname(__file__), '..', 'cert-deals-update.md')
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(report)
    print(f'📄 Report written to: {output_path}')

    if 'GITHUB_OUTPUT' in os.environ:
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as fh:
            print(f"update_date={datetime.now(timezone.utc).strftime('%Y-%m-%d')}", file=fh)
            print(f"deals_found={len(unique_titles)}", file=fh)


if __name__ == '__main__':
    main()
