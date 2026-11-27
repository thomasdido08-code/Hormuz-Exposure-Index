# Hormuz Exposure Index — v4 (product-level, validated)

**Question:** Did pre-crisis exposure to Gulf oil supply predict which EU member states were hit hardest by the 2026 Strait of Hormuz closure (from 28 Feb 2026)?

v4 rebuilds the index at **product level** (crude, diesel, kerosene-type jet fuel) on a **2025 baseline**. It adds product-specific emergency-stock cover and a refining buffer, then tests the index against the diesel price shock reported in the Weekly Oil Bulletin. v3 (crude plus all products as one aggregate, 2024, total stock days) is unchanged in `../hormuz-index/`.

## Run
```bash
pip install -r requirements.txt
python run_all.py            # 01_fetch -> 02_build_index -> 03_validate -> 04_charts (cached raw data)
python run_all.py --refresh  # re-download all raw data first
python 00_audit.py           # optional: rerun the Phase 1 data audit
```
Static PNG export uses kaleido, which needs Chrome/Chromium. If kaleido can't find one, set `BROWSER_PATH` to it.

## Scripts
| Script | Does |
|---|---|
| `00_audit.py` | Phase 1 audit: verifies dataset codes, coverage, gaps → `data/processed/audit_results.json` (see `AUDIT.md`) |
| `01_fetch.py` | Downloads every raw input to `data/raw/` (never modified afterwards); logs URL and time |
| `02_build_index.py` | Builds 2025 components and composites → `results/index.csv`, `data/processed/*.csv` |
| `03_validate.py` | Weekly Oil Bulletin price rises and Spearman tests → `results/price_changes.csv`, `results/validation.csv` |
| `04_charts.py` | `results/chart_composite_rank.png`, `results/chart_scatter_price.png` |

All analytical choices (Gulf suppliers, products, weights, thresholds, crisis date, validation window) are in `config.yaml`.

## Outputs
- `results/index.csv`: one row per member state. Columns:
  - components: Gulf shares, cover days, draw rates, refining ratios;
  - composites: weighted, equal-weight, Gulf-only and hub-adjusted, each with its rank;
  - Oman and ex-Oman shares; raw volumes; flags.
- `results/validation.csv`: all 44 Spearman tests, with n, ρ, p and Holm-adjusted p.
- `results/price_changes.csv`: base, peak and average pre-tax diesel price per member state.
- `results/SUMMARY.md`: one-paragraph plain-English finding.
- `METHOD.md` (variables, weighting, limitations), `SOURCES.md` (data log), `AUDIT.md` (data audit).

## Headline
Pre-crisis Gulf exposure did not measurably predict the size of member states' diesel price rises (weighted composite vs March–June average rise: Spearman ρ = 0.29, p = 0.15, n = 26). Details and caveats are in `results/SUMMARY.md` and `METHOD.md`.
