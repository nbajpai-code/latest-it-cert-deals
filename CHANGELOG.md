# Changelog

All notable changes to **latest-it-cert-deals** (`certdeals-kit`) are documented in this file.
This project follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-25

### Added
- **Certification Deals Validator & ROI Scorer (`certdeals_kit/analyzer.py`, #6):** Validates `data/deals.json` schema, flags duplicate IDs and expiring deals (`CRITICAL`/`SOON`/`ACTIVE`/`EXPIRED`), extracts max USD savings, and ranks deals by ROI with a SHA-256 audit digest.
- **0/1 Knapsack Budget Optimizer & CLI (`certdeals_kit/planner.py`, `certdeals_kit/cli.py`, #7):** Selects optimal free + discounted certifications within a USD budget and exposes `certdeals-cli`.
- **CI, SAST & Automated Packaging (`.github/workflows/ci.yml`, `.github/workflows/release.yml`):** Ruff lint, Bandit SAST, pytest suite, and automated wheel/sdist/`SHA256SUMS.txt` GitHub Releases.
