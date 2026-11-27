# Sources — Hormuz Exposure Index v4

Every raw file sits untouched in `data/raw/`. Exact request URLs and UTC download times are in `data/processed/download_log.json`, written by `00_audit.py`. Rerunning with `--refresh` downloads everything again.

| Raw file | Source | Downloaded (UTC) | Latest period | Caveats |
|---|---|---|---|---|
| `eurostat_toc.txt` | Eurostat catalogue, `https://ec.europa.eu/eurostat/api/dissemination/catalogue/toc/txt?lang=EN` | 2026-11-26 | — | Used to verify dataset codes and periods |
| `nrg_ti_oilm_2025_2026.json` | Eurostat `nrg_ti_oilm`, Oil and petroleum products imports, monthly; EU27; siec `O4100_TOT`, `O4671`, `O4661`; all partners; from 2025-01 | 2026-11-26 | 2026-10 (2026-08 for most countries) | Partner = country of origin. HU Feb 2025 missing; FI crude TOTAL confidential Mar–Aug 2025, jet May–Aug 2025; BG crude 100% unallocated |
| `nrg_stk_oilm_2024_2026.json` | Eurostat `nrg_stk_oilm`, Oil products stock levels, monthly; EU27; `STKCL_EUE`, `STKCL_EUE_NAT`, `STKCL_EUE_ABR_EU_OTH_OA`; siec `O4100_TOT`, `O4671`, `O4661`, `O4000`; from 2024-01 | 2026-11-26 | 2026-10 (2026-08 for some countries) | SE Dec 2025 missing; product SIEC codes, not Directive categories |
| `nrg_stk_oem_2024_2026.json` | Eurostat `nrg_stk_oem`, Emergency oil stocks in days equivalent, monthly; `STK_EUE_DIR`, unit `NR`; from 2024-01 | 2026-11-26 | 2026-10 (2026-08 for some countries) | Total across products only |
| `nrg_cb_oil_refining_2024_2025.json` | Eurostat `nrg_cb_oil`, Oil supply, transformation and consumption, annual; `TO_RPI_RO`, `GID_CAL`, `GID_OBS`, `RI_OBS`; siec `O4100_TOT`, `O4671`, `O4661`; 2024–2025 | 2026-11-26 | 2025 | Throughput, not capacity. LT jet refinery output 2025 confidential. `GID_OBS` implausible for CZ/EE/SI/SK diesel; use `GID_CAL` |
| `nrg_cb_oil_crude_supply_2024_2025.json` | Eurostat `nrg_cb_oil`, annual; EU27; nrg_bal `IPRD` (indigenous production) and `RI_OBS` (refinery intake, observed); siec `O4100_TOT`; 2024–2025. **Added in v4.1** for `domestic_crude_ratio`; codes verified against the API | 2026-11-27 | 2025 | BG 2025 `IPRD` confidential. 2025 values partly provisional (status `p`) |
| `wob_page.html` | European Commission, Weekly Oil Bulletin page, `https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en` | 2026-11-26 | — | Kept to document the history-file link |
| `Weekly_Oil_Bulletin_Prices_History.xlsx` | EC Weekly Oil Bulletin, Prices History workbook (link on the page above, document id `906e60ca-8b6a-44e7-8589-652854d2fd3f`) | 2026-11-26 | week of 2026-11-23 | €/1000 l; non-euro states in EUR (FX enters changes); Greece coded `GR` |

**Checked and not used:**
- Eurostat `nrg_ti_oil` (annual imports): ends in 2024, so it can't serve a 2025 baseline.
- Energy Institute *Statistical Review* downloads page: HTTP 403 to an automated request.
- Comext HS 2710: not needed, not probed.

**Phase 2/3 use:** `01_fetch.py` requests the same files (same names and filters) as the audit, so the raw cache is shared. Processed tables go to `data/processed/` and outputs to `results/`. No other source is used.

**v4.1:** one new raw file (above). The supply-route shares (Russian partner `RU`, 2025 and Mar–Jun 2026) come from the cached `nrg_ti_oilm` file. The refining surplus comes from the cached `nrg_cb_oil_refining_2024_2025.json`. The price-regulation screen uses the cached Weekly Oil Bulletin workbook. No policy source or URL has been added; `price_regulation` entries in `config.yaml` are empty templates to be filled in and verified by hand.
