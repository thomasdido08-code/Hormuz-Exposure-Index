# Phase 1 data audit — Hormuz Exposure Index v4

Audit run 2026-11-26. All figures below come from `data/processed/audit_results.json`, written by `python 00_audit.py`, which reruns every check from the raw files in `data/raw/`. The v3 build in `../hormuz-index/` is untouched.

## 1. What the current build (v3) computes

| | v3 |
|---|---|
| Inputs | `nrg_ti_oil` (annual imports by partner), `nrg_stk_oem` (emergency stocks, days equivalent), `nrg_cb_oil` (cross-check), `nrg_stk_oam` (LV/DK outlier check only) |
| Products | **Crude** (`O4100_TOT`) and **all oil products as one aggregate** (`O4600`), reported separately and combined. No diesel or jet split. |
| Gulf suppliers | SA, IQ, KW, AE, QA, IR, BH. **Oman is not included.** |
| Year | 2024 (`nrg_ti_oil` annual ends in 2024) |
| Core metric | Gulf share = Gulf-origin imports ÷ total imports (crude, products, combined), with SA/AE bypass scenarios d = 0 / 0.5 / 1 |
| Stock metric | Total emergency stocks in days (`STK_EUE_DIR`, all products); "Gulf-loss cover" = days ÷ Gulf share |
| Score | Concentration-weighted score (Gulf share + HHI). Demoted in v3 and not used in the analysis |

**On your two stated weaknesses:**
1. *"It may only measure crude."* **Incorrect.** v3 already covers oil products, but only as one aggregate (`O4600`). The real gap is that diesel and jet are not separated. The 2025 data also don't support "Gulf exposure is in products, *not* crude". Crude Gulf shares are high for PL (47.4%), LT (46.9%) and EL (43.6%). Diesel exposure is concentrated in a few states (IT 57.1%, FR 33.2%, RO 23.1%). Jet exposure is the most widespread (FR 61.3%, NL 53.0%, EL 52.6%, PT 51.3%, ES 45.6%, DK 45.7%). All three products matter, for different countries. These are audit-stage shares including Oman, from 2025 monthly data.
2. *"Total stock cover sits near the 90-day floor everywhere."* **Mostly correct, but not literally.** Mean 2025 days range from 74.8 (DK) to 150.8 (FI). Half the member states lie between 91.3 and 98.3 days (interquartile range), with median 93.5. So the cross-country variation is small but not zero. Product-specific cover is a reasonable fix.

## 2. Source-by-source audit

### (a) Imports by partner, by product — **AVAILABLE (monthly), with gaps**
- **Annual `nrg_ti_oil` ends in 2024** (catalogue: 1990–2024), so it cannot provide a 2025 baseline.
- **Use monthly `nrg_ti_oilm`** (catalogue: 2008-01 to 2026-10). It has `O4100_TOT` crude, `O4671` gas oil and diesel oil, and `O4661` kerosene-type jet fuel, with 174 partner codes. **All eight Gulf suppliers are present as partners, including Oman (OM).**
- 2025 coverage (12 monthly TOTALs): crude 25/27, diesel 26/27, jet 25/27.
  - **HU:** Feb 2025 missing for all three products.
  - **FI:** crude TOTAL confidential Mar–Aug 2025, jet TOTAL confidential May–Aug 2025.
- **Partner rows sum exactly to TOTAL** for every country and product, once the EU27/EU28 partner aggregates are excluded. No partner-level confidential cells in 2025.
- More than 5% of imports unallocated (`NSP` / "Other…"):
  - crude: **BG 100%** (same problem as v3), DE 8.7%, NL 6.5%;
  - jet: PL 9.7%;
  - diesel: none.
- No crude imports in 2025: EE, CY, LV, LU, MT, SI (crude share undefined, not 0).
- Latest month by country: 2026-08 to 2026-10. The series therefore also covers the closure period, if you want it later.
- **Concern for Phase 2/3:** about half the member states have a 0% Gulf share of diesel imports (CZ, DK, EE, IE, HR, CY, LT, LU, AT, PL, PT, SK). That means many tied zeros in rankings and correlations, and an undefined product cover for those states (see (b)).
- Comext HS 2710 fallback: **not needed and not probed.**

### (b) Emergency stocks by product, incl. held abroad — **AVAILABLE**
- **`nrg_stk_oilm`** (Oil products stock levels, monthly; catalogue 2013-01 to 2026-10) has **EU emergency stocks by product**:
  - `STKCL_EUE` (closing stock, EU emergency, total);
  - `STKCL_EUE_NAT` (on national territory);
  - `STKCL_EUE_ABR_EU_OTH_OA` (held abroad in other member states under official agreement);
  - further holder splits (CSE, economic operators).
  It reports crude, diesel (`O4671`) and jet (`O4661`) separately, in kt.
- **Data now runs well past May 2025:** latest month 2026-08 to 2026-10 depending on country.
- 2025 coverage: 26/27 complete for every product. **SE is missing Dec 2025.** No status flags.
- `nrg_stk_oem` (total days equivalent) also runs to 2026-08..10. It has no product split, which is why `nrg_stk_oilm` is needed.
- **Caveats:**
  - Eurostat reports stocks by SIEC product, not by the Directive's product categories (I/II/III). Diesel and jet map directly to SIEC codes.
  - Crude stocks are not product cover. Counting them toward diesel/jet would need refinery-yield assumptions, which the ground rules exclude unless sourced.
  - The "stocks ÷ Gulf imports" ratio is undefined where Gulf imports of that product are 0. A rule is needed (my recommendation: blank and flag).
  - "Held abroad" volumes are included in `STKCL_EUE`; the split is available separately.

### (c) Refining capacity — **PARTIAL (no capacity data in Eurostat; throughput proxy available)**
- **Eurostat has no refining-capacity dataset.** A catalogue search for "refin" returns no dataset.
- **Proxy available from Eurostat:** `nrg_cb_oil` 2025 (annual, catalogue to 2025) has:
  - refinery output by product (`TO_RPI_RO`): diesel 27/27; jet 26/27 (LT confidential);
  - refinery intake (`RI_OBS`, crude): 27/27;
  - gross inland deliveries (`GID_CAL`): 27/27 for each product.
  The ratio **refinery output ÷ gross inland deliveries** measures domestic refining relative to consumption, by product. It is **throughput, not capacity**: it shows what refineries actually produced in 2025, not spare capacity.
- **Use `GID_CAL`, not `GID_OBS`.** `GID_OBS` for diesel is implausible for CZ (280 vs 5,546 kt calculated), EE (0 vs 825), SI (0 vs 1,606) and SK (0 vs 2,002).
- **Capacity proper:**
  - Energy Institute *Statistical Review*: the site returned HTTP 403 to an automated request, and it groups smaller member states into "Other Europe".
  - IEA: paid.
  - Concawe: industry body, not official.
  None was verified as usable.

### (d) Weekly Oil Bulletin price history — **AVAILABLE**
- Source: European Commission, DG ENER, Weekly Oil Bulletin, "Prices History" workbook, linked from the Bulletin page (link verified in the downloaded page).
- Sheets include **"Prices wo taxes"** (pre-tax) and "Prices with taxes", with diesel (automotive gas oil) and Euro-super 95 per member state.
- Coverage: weekly from **2005-01-03 to 2026-11-23**. Since 1 Jan 2025 there are 99 consecutive weeks (all 7 days apart). **All 27 member states have pre-tax diesel with no missing values** (Greece is coded `GR`, not `EL`).
- **Last week before 28 Feb 2026: 2026-02-23.** March–June 2026 contains 18 weekly observations.
- **Caveats:**
  - Units are €/1000 l.
  - Prices for non-euro member states are expressed in EUR in this file, so exchange-rate moves enter the price change.
  - Bulletin prices are Monday reference prices.

## 3. Decisions needed before Phase 2
1. **Baseline period.** Recommended: **calendar 2025, built from monthly `nrg_ti_oilm` and `nrg_stk_oilm`**, because annual imports end in 2024. For HU, FI and SE, compute shares and averages from the months available and flag them. No months are filled in. Alternative: Mar 2025–Feb 2026 (the 12 months before closure), with the same gaps.
2. **Refining buffer.** Recommended: refinery output ÷ `GID_CAL`, by product, 2025, labelled as throughput. Otherwise, name a capacity source you can access.
3. **Product cover where Gulf imports are 0** (about 12 states for diesel). Recommended: leave blank and flag `no_gulf_imports`, with the composite handling it explicitly. The alternative is a cap, which would be an arbitrary number.
4. **Location.** The new version is in `../hormuz-index-v4/`, alongside v3. Neither folder is a git repository.

## Verdict: **GO**
(a) has a product-level partner breakdown for crude, diesel and jet, with all eight Gulf suppliers, for 2025. (b) is usable at product level, including stocks held abroad, through 2026-08..10. Neither NO-GO condition is met. The two weak spots, refining capacity (proxy only) and the many zero-Gulf-diesel states, constrain Phase 2 but don't block it.
