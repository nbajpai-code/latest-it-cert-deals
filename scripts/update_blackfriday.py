#!/usr/bin/env python3
"""Fetch and format seasonal Black Friday deals into archive/blackfriday.md."""

from datetime import datetime, timezone
import os
import re
import requests

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUTPUT_FILE = os.path.join(REPO_ROOT, "archive", "blackfriday.md")
SOURCE_URL = "https://raw.githubusercontent.com/mRs-/Black-Friday-Deals/master/README.md"


def get_deals(timeout=15):
    try:
        response = requests.get(SOURCE_URL, timeout=timeout)
        response.raise_for_status()
        return response.text
    except Exception as e:
        print(f"Error fetching deals: {e}")
        return None


def parse_deals(content):
    deals = []
    lines = content.split("\n")
    current_category = "General"
    in_toc = False

    for line in lines:
        line = line.strip()

        if line.startswith("##"):
            header = line.lstrip("#").strip()
            if "Table of Contents" in header:
                in_toc = True
                continue
            in_toc = False
            current_category = header
            continue

        if in_toc:
            continue

        if line.startswith("|"):
            if "---" in line:
                continue

            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 5:
                link_col = parts[2]
                description = parts[3]
                match = re.search(r"\[(.*?)\]\((.*?)\)", link_col)
                if match:
                    deals.append({
                        "category": current_category,
                        "title": match.group(1).strip(),
                        "link": match.group(2).strip(),
                        "description": description,
                    })

    return deals


def slugify_heading(text):
    """Create a GitHub-compatible markdown anchor slug."""
    slug = re.sub(r"[^\w\s-]", "", text.lower(), flags=re.ASCII)
    slug = re.sub(r"\s+", "-", slug.strip())
    slug = re.sub(r"-+", "-", slug)
    return slug


def generate_markdown(deals):
    now_dt = datetime.now(timezone.utc)
    now = now_dt.strftime("%Y-%m-%d %H:%M:%S UTC")

    md = f"""# 🛍️ Black Friday & Cyber Monday Deals {now_dt.year}

> **Auto-updated every 6 hours** from Nov 1 to Dec 15.
> Last updated: `{now}`

[![Awesome](https://awesome.re/badge.svg)](https://awesome.re)
[![Maintenance](https://img.shields.io/badge/Maintained%3F-yes-green.svg)](https://github.com/nbajpai-code/latest-it-cert-deals/graphs/commit-activity)

Here is a curated list of the best Black Friday deals for developers, macOS/iOS software, and books.

> **✨ Interactive Version:** [View Interactive Version with Filters →](https://nbajpai-code.github.io/latest-it-cert-deals/archive/blackfriday.html)

## 🏷️ Active Deals

**Table of Contents**

"""
    grouped_deals = {}
    for deal in deals:
        grouped_deals.setdefault(deal["category"], []).append(deal)

    sorted_categories = sorted(grouped_deals.keys())

    for cat in sorted_categories:
        anchor = slugify_heading(cat)
        md += f"- [{cat}](#{anchor})\n"

    md += "\n"

    for cat in sorted_categories:
        md += f"### {cat}\n\n"
        md += "| Deal | Description | Link |\n"
        md += "|:---|:---|:---:|\n"

        for deal in grouped_deals[cat]:
            link_btn = f"[👉 Get Deal]({deal['link']})"
            desc = deal["description"].replace("|", r"\|")
            title = deal["title"].replace("|", r"\|")
            md += f"| **{title}** | {desc} | {link_btn} |\n"

        md += "\n"

    md += "---\n*Deals sourced from community repositories.*\n"
    return md


def main():
    print("Fetching deals...")
    content = get_deals()
    if not content:
        print("No content found.")
        return

    print("Parsing deals...")
    deals = parse_deals(content)
    print(f"Found {len(deals)} deals.")

    print("Generating markdown...")
    md_content = generate_markdown(deals)

    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(md_content)

    print(f"Successfully updated {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
