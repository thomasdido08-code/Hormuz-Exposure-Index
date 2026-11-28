# Hormuz Exposure Index (v4.1)

**Did pre-crisis dependence on Gulf oil predict which EU member states paid most when the Strait of Hormuz closed on 28 February 2026?**

**Short answer:** no detectable association at this sample size. The composite exposure score against the € rise in pre-tax diesel prices (March–June 2026 vs 23 February) gives Spearman ρ = 0.17, p = 0.40, n = 26. Only |ρ| ≥ 0.53 is reliably detectable. Slovakia and Hungary, both mainly supplied by Russian pipeline crude, are clear low outliers.

- One-page research note: [`docs/hormuz_note.pdf`](docs/hormuz_note.pdf)
- Plain-English summary: [`results/SUMMARY.md`](results/SUMMARY.md)
- Method and every analytical decision, including post-hoc ones: [`METHOD.md`](METHOD.md)

Author: Thomas Di Domenico (Sciences Po Nancy / LUISS).

---

## Details

**Question:** Did pre-crisis exposure to Gulf oil supply predict which EU member states were hit hardest by the 2026 Strait of Hormuz closure (from 28 Feb 2026)?

v4 rebuilt the index at **product level** (crude, diesel, kerosene-type jet fuel) on a **2025 baseline**, adding product-specific emergency-stock cover and a refining buffer, and tested it against the Weekly Oil Bulletin diesel price shock. **v4.1** changes the validation:
- the primary outcome is now the € rise in pre-tax diesel prices, because % rises are confounded with the baseline price (a post-hoc decision; see METHOD.md section 5);
- every test carries a family, a post-hoc flag and a Holm-adjusted p across the full table;
- minimum detectable effects are reported;
- it adds **exploratory** supply-route checks and a price-regulation screen, in `results/exploratory/`.

**Versions:** v4.0 is preserved as git tag `v4.0`, and v4.1 is on branch `v4.1`. An earlier v3 (crude plus an all-products aggregate, 2024 baseline) is not included in this repository.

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
| `00_audit.py` | Phase 1 audit: dataset codes, coverage, gaps → `data/processed/audit_results.json` (see `AUDIT.md`) |
| `01_fetch.py` | Downloads every raw input to `data/raw/` (never modified afterwards); logs URL and time |
| `02_build_index.py` | Builds 2025 components and composites → `results/index.csv`, `data/processed/*.csv` |
| `03_validate.py` | Price rises, all tests (primary / robustness / exploratory), supply-route variables, price-regulation screen → `results/validation.csv`, `results/price_changes.csv`, `results/exploratory/*` |
| `04_charts.py` | `results/chart_scatter_price_eur.png` (+ half-page `_note.png`), `results/chart_refining_eur.png` (exploratory); the v4 rank chart only with `outputs.composite_rank_chart: true` |

All analytical choices (Gulf suppliers, products, weights, thresholds, crisis date, validation window, flag thresholds, `price_regulation` entries) are in `config.yaml`. To record verified price regulation, fill in an entry and set `verified: true`; the "excluding verified regulation" test then runs automatically.

## Outputs
- `results/SUMMARY.md`: plain-English finding (v4.1).
- `results/validation.csv`: every test, with family, role, n, statistic, raw and Holm-adjusted p, minimum detectable |ρ| and the post-hoc flag.
- `results/index.csv`: one row per member state, with components, composites, ranks and flags.
- `results/price_changes.csv`: base, peak and average pre-tax diesel price, and € and % rises.
- `results/exploratory/`: `EXPLORATORY.md`, `supply_routes.csv`, `price_regulation_screen.csv`, `mann_whitney_non_seaborne.csv`, `rank_regression.csv`, `power.csv`. All post-hoc.
- `METHOD.md`, `SOURCES.md`, `AUDIT.md`.

## Headline
There is no detectable association at this sample size between pre-crisis Gulf exposure and the € rise in pre-tax diesel prices (Spearman ρ = 0.17, p = 0.40, n = 26; minimum detectable |ρ| ≈ 0.53). See `results/SUMMARY.md`.
