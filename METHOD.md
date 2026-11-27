# Method — Hormuz Exposure Index v4

**Research question.** Did pre-crisis exposure to Gulf oil supply predict which EU member states were hit hardest by the 2026 Strait of Hormuz closure (from 28 Feb 2026)?

**Baseline.** Calendar year **2025**, the last full year before the closure. Eurostat's annual import table (`nrg_ti_oil`) ends in 2024, so every 2025 figure is built from **monthly** tables. Months that are missing or confidential are left out and flagged, never filled in. All sources, with download dates, are in `SOURCES.md`; the data audit is in `AUDIT.md`.

## 1. Variables

| Variable (results/index.csv) | Definition | Why | Source |
|---|---|---|---|
| `gulf_share_{crude,diesel,jet}` | Imports from Gulf suppliers ÷ total imports of that product, summed over the 2025 months with a reported total | Direct dependence on Hormuz-origin supply, by product | Eurostat `nrg_ti_oilm`; siec `O4100_TOT`, `O4671` (gas oil/diesel), `O4661` (kerosene-type jet fuel) |
| `gulf_share_*_ex_om`, `om_share_*` | Same, excluding Oman; Oman's own share | Per the brief, part of Oman's exports do not transit the Strait. Oman is kept in the main definition and flagged | as above |
| `cover_days_{p}` | Mean 2025 emergency stock of product p ÷ Gulf imports of p per day | Days that product-specific emergency stocks could replace lost Gulf supply of that product | Eurostat `nrg_stk_oilm`, `STKCL_EUE` (EU emergency closing stock, incl. stocks held abroad under agreement); imports as above |
| `gulf_draw_rate_{p}` | 1 / cover = Gulf imports per day ÷ stock | Same information, but defined (= 0) when Gulf imports are 0. Used in the composite | as above |
| `refining_ratio_{diesel,jet}` | 2025 refinery output of the product ÷ gross inland deliveries (calculated) | Domestic refining buffer relative to consumption | Eurostat `nrg_cb_oil`, `TO_RPI_RO` and `GID_CAL` |
| `stock_days_total` | Mean 2025 total emergency stocks, days equivalent (context only) | Shows how little the headline days measure varies | Eurostat `nrg_stk_oem`, `STK_EUE_DIR` |
| `gulf_share_{diesel,jet}_hub_adj` | Direct Gulf share + Σ over EU suppliers j of (share of imports from j × j's Gulf content). j's content = (j's Gulf imports of the product + j's refinery output × j's crude Gulf share) ÷ (j's imports + refinery output of the product) | Optional second-order adjustment for supply routed through EU hubs (e.g. ARA, or Lithuania's refinery for the Baltics) | Derived from the above |

**Gulf suppliers:** SA, IQ, KW, AE, QA, BH, OM, IR (`config.yaml`).

**Validation outcome** (`results/price_changes.csv`): the European Commission *Weekly Oil Bulletin* pre-tax automotive diesel price (€/1000 l).
- Base = the last weekly price before 28 Feb 2026 (23 Feb 2026).
- Peak = the highest weekly price between 1 Mar and 30 Jun 2026.
- Average = the mean weekly price over the same window (18 weeks).
- Rise = peak (or average) ÷ base − 1 (primary measure); the rise in €/1000 l is also reported.

## 2. Composite score and weighting

Each component is first oriented so that higher = more exposed (refining ratios are reversed). It is then converted to a **percentile rank across member states** (0–1, ties averaged). The composite is 100 × the weighted mean of those percentile ranks.

Why ranks rather than min-max scaling:
- cover and draw rates are extremely skewed (cover ranges from 0 days (SI jet: Gulf imports, zero stock) to more than 12,000 days), and one zero-stock case (SI jet) makes the draw rate infinite;
- with n = 27 and a rank-based validation (Spearman), ranks are the consistent choice.

The cost is that magnitudes are lost, and tied zeros (e.g. the 12 states with no Gulf diesel) receive the average rank of the tie, not 0. So no state scores 0 overall.

| Component | Weight | Reason |
|---|---|---|
| Gulf share, diesel | 0.25 | Diesel is the largest product consumed in the EU and the validation outcome |
| Refining ratio, diesel | 0.20 | A domestic refining buffer can replace lost diesel imports |
| Gulf share, crude | 0.15 | Gulf crude feeds domestic refineries, so it reaches diesel indirectly |
| Gulf draw rate, diesel | 0.15 | Product-specific stock buffer against a Gulf-only loss |
| Gulf share, jet | 0.10 | Jet is the most widely Gulf-sourced product, but less relevant to the diesel outcome |
| Gulf draw rate, crude | 0.05 | Crude stocks need refining before use |
| Gulf draw rate, jet | 0.05 | |
| Refining ratio, jet | 0.05 | |

These weights are a judgement, set before the validation was run. **Equal-weight version:** all eight components weighted 1/8 (`composite_equal`). It ranks member states almost identically (Spearman ρ = 0.88 with the weighted score; top 5 the same countries: FR, IT, ES, SI, MT). Seven states move more than 3 places, most of all BG (+10, because its crude data are missing and the equal weights put more on the remaining components).

**Pre-declared variants**, all reported in the validation:
- `composite_gulf_only`: drops the two refining components, which are not Gulf-specific (ρ = 0.84 with the main score);
- `composite_weighted_hub_adj`: uses hub-adjusted diesel and jet shares (ρ = 0.86).

**Missing components:**
- A state with no imports of a product has zero Gulf exposure on it: share = 0 and draw rate = 0 in the composite. The `gulf_share_*` and `cover_days_*` columns stay blank and flagged, as agreed.
- A component that is genuinely unknown (BG crude: 100% of partners unallocated; LT jet refinery output: confidential) is left out, and that state's composite is averaged over the components it has. The `flags` column records this.

## 3. Validation

- **Test.** Spearman rank correlation between each predictor (the three composites and the eight components, plus total stock days as context) and the average and peak percentage rises. Every test run is in `results/validation.csv`, 44 in total, with n, ρ, the raw p-value and a Holm-adjusted p-value over all 44. No test was dropped.
- **Primary specification.** Weighted composite vs average % rise, in the sample "EU27 excl. administered prices" (n = 26).
- **Administered prices (rule added after seeing the data).** Malta's pre-tax diesel price has not changed in any week since June 2020, so its "rise" is 0 by construction. The rule excludes any state whose Bulletin price did not change in any week of 2025; it catches only Malta. Results including Malta are reported alongside.
- **FX check.** Bulletin prices for the six non-euro states (CZ, DK, HU, PL, RO, SE) are in EUR, so currency moves enter their rises. The composites are also tested on the euro area only (n = 20).
- **Interpretation.** With n ≤ 27 the analysis is descriptive. A nominal p < 0.05 among 44 tests is expected by chance about twice.

## 4. Limitations

1. **Country of origin hides indirect Gulf exposure.** Eurostat's partner is the country where a product was produced. Diesel or jet refined in India, Turkey or elsewhere from Gulf crude is recorded as Indian or Turkish, so direct Gulf shares understate exposure. Tanker-tracking data or refinery crude-slate data would be needed to trace it.
2. **Hub re-exports understate exposure for landlocked and hub-supplied states.** Products refined in Amsterdam–Rotterdam–Antwerp (or Lithuania's refinery) from Gulf crude appear as intra-EU imports. The hub-adjusted variant is a one-step proportional approximation. It assumes a supplier's exports have the same Gulf content as its own supply, and it ignores stock changes, product yields and re-export chains longer than one step.
3. **Refining is throughput, not capacity.** Eurostat publishes no refining-capacity data, and no free official source was found (see AUDIT.md). The ratio measures what refineries actually produced in 2025, not spare capacity that could be ramped up.
4. **The refining components are not Gulf-specific.** States with no refineries (CY, EE, LU, LV, MT, SI) score as exposed on them, whatever their Gulf imports. The Gulf-only composite isolates this effect.
5. **Product cover ignores crude stocks.** Converting crude stocks into diesel or jet would need refinery-yield assumptions, which were not made. Product cover is therefore a lower bound for states with large crude stocks and refineries.
6. **Cover against a Gulf-only loss is an upper-bound concept.** It assumes stocks are fully drawable and that non-Gulf supply continues unchanged.
7. **Gaps in the data:**
   - HU: February 2025 imports missing;
   - FI: crude imports confidential Mar–Aug 2025, jet May–Aug 2025;
   - SE: December 2025 stocks missing;
   - BG: crude partners unknown (100% unallocated);
   - DE and NL: 9% and 7% of crude imports unallocated; PL: 10% of jet imports unallocated.
   Shares are computed over the months available and flagged.
8. **Price rise is one dimension of "hit hardest".** It doesn't capture physical shortages, rationing, retail tax changes, demand restraint or IEA stock releases. Pre-tax Bulletin prices are Monday reference prices.
9. **Single snapshot, small n.** One baseline year, 26–27 observations and many ties at zero exposure. Weak correlations cannot be distinguished from no correlation.
