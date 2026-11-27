# Method — Hormuz Exposure Index v4.1

v4.1 changes are summarised in section 5, including the list of decisions made after seeing the data. v4.0 is preserved as git tag `v4.0`.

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
- **v4.1 primary outcome:** `rise_avg_eur` = average − base, in €/1000 l. **Secondary outcome:** `rise_peak_eur` = peak − base.
- The v4 % measures (`rise_*_pct` = peak or average ÷ base − 1) are kept as robustness checks; see section 5 for why they were demoted.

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

## 3. Validation (v4.1)

- **Test.** Spearman rank correlation between each predictor (the three composites, the eight components and total stock days as context) and each outcome. All tests are in `results/validation.csv`, 100 with p-values plus 1 "not run". Each row has a family (primary / robustness / exploratory), role, n, statistic, value, raw p, **Holm-adjusted p across the full table**, minimum detectable |ρ| and a post-hoc flag. No test was dropped.
- **Primary specification (post-hoc, see section 5).** Weighted composite vs `rise_avg_eur`, in the sample "EU27 excl. administered prices" (n = 26). Secondary: the same with `rise_peak_eur`.
- **Robustness:**
  - the v4 % rows, re-labelled; their values are identical to tag v4.0, which was checked for all 44;
  - the equal-weight, Gulf-only and hub-adjusted composites;
  - the Gulf components and total stock days;
  - the sample including Malta;
  - base price vs each outcome (the baseline-confound check);
  - excluding states flagged by the price-regulation screen, and excluding states with verified price regulation (that row reads "not run" until an entry in `config.yaml` has `verified: true`).
- **Exploratory:** the refining-ratio components, all euro-area-only tests and all supply-route tests (section 6).
- **Administered prices (rule added after seeing the data).** Malta's pre-tax diesel price has not changed in any week since June 2020. The rule excludes any state whose Bulletin price did not change in any week of 2025; it catches only Malta. Results including Malta are reported alongside.
- **FX.** Bulletin prices for the six non-euro states (CZ, DK, HU, PL, RO, SE) are in EUR, so currency moves enter their rises. The euro-area-only check (n = 20) is labelled exploratory in v4.1.
- **Power.** The minimum detectable |ρ| at two-sided α = 0.05 and 80% power, using the Fisher z approximation tanh((z₀.₉₇₅ + z₀.₈₀)/√(n−3)), is **0.53 at n = 26 and 0.59 at n = 20** (`results/exploratory/power.csv`). Results are therefore worded as "no detectable association at this sample size", not as evidence of no effect.
- **Interpretation.** Everything is descriptive. With 100 tests, about 5 nominal p < 0.05 are expected by chance.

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
10. **The price-regulation screen is not evidence of regulation.** Low co-movement or flat weeks can have other causes, such as reporting practice or local market structure. Policy details are to be verified by hand in `config.yaml` (`price_regulation`, all `verified: false` at present).

## 5. v4.1 changes

1. **Primary outcome: € rise instead of % rise.** In the 26 market-priced states, the % rise is strongly correlated with the baseline price: Spearman(base_price, rise_avg_pct) = −0.56, p = 0.003; the same for rise_peak_pct. For the € rises the correlations are −0.11 (p = 0.61) and −0.02 (p = 0.92). A % rise on a common absolute increase is mechanically smaller where the starting price is higher. **This switch was made after seeing the v4 results.** On the € outcome, the primary result is weaker than the v4 % headline (ρ = 0.17 vs 0.29).
2. **Exploratory supply-route variables** (section 6) and the **price-regulation screen**, both post-hoc.
3. **Re-labelled families, Holm over the full revised table**, a power column and a `post_hoc` column.
4. **Charts.** The default outputs are now:
   - `chart_scatter_price_eur.png`;
   - a half-page version, `chart_scatter_price_eur_note.png` (1600×1000 px, smallest font 19 px);
   - an exploratory `chart_refining_eur.png`.
   The v4 rank chart is produced only with `outputs.composite_rank_chart: true`, and the v4 % scatter only exists in tag v4.0.
5. **Wording.** "Did not predict" is replaced by "no detectable association at this sample size", with the minimum detectable effect stated.

**Decisions made after seeing the data (post-hoc):**
- excluding Malta as an administered price (v4);
- the Gulf-only composite variant (v4);
- the € outcome as primary;
- labelling the euro-area-only check and the refining components as exploratory;
- the whole supply-route analysis (section 6), prompted by HU and SK having low rises in v4;
- the price-regulation screen and its thresholds;
- the choice of the eight states pre-filled as empty `price_regulation` templates (as instructed).

Thresholds for the flags and the screen were written into `config.yaml` before their first computation and not changed afterwards.

## 6. Exploratory supply-route variables (v4.1, post-hoc)

Results are in `results/exploratory/` (`supply_routes.csv`, `price_regulation_screen.csv`, `mann_whitney_non_seaborne.csv`, `rank_regression.csv`, `EXPLORATORY.md`).

| Variable | Definition | Source |
|---|---|---|
| `ru_share_crude_2025` | Crude imports from partner RU ÷ total crude imports, 2025, over months with a reported total. Blank if there are no crude imports or partners are ≥ 50% unallocated (BG) | `nrg_ti_oilm` |
| `ru_share_crude_2026_window` | Same, for Mar–Jun 2026 (ES: 3 of 4 months) | `nrg_ti_oilm` |
| `ru_share_diesel_2025` | Same, for gas oil/diesel (context only) | `nrg_ti_oilm` |
| `domestic_crude_ratio` | Indigenous production (`IPRD`) ÷ refinery intake, observed (`RI_OBS`), crude, 2025. Undefined without refinery intake; BG's 2025 production is confidential | `nrg_cb_oil` (`IPRD` and `RI_OBS` verified against the API, 2026-11-27) |
| `refining_surplus_diesel` | (Refinery output `TO_RPI_RO` − gross inland deliveries `GID_CAL`) ÷ `GID_CAL`, diesel, 2025 | `nrg_cb_oil` |

**Flags** (`config.yaml: supply_routes`). In the Russian-share flags, states with no crude imports count as 0, and states with unknown partners (BG) are NA.
- `druzhba_supplied` = Russian crude share ≥ 0.20. Catches HU and SK.
- `non_seaborne_or_domestic` = Russian share ≥ 0.50 or domestic ratio ≥ 0.50. Catches HU, SK and DK.

**Price-regulation screen** (`config.yaml: price_regulation_screen`), over the 18 weekly changes from 23 Feb to 29 Jun 2026:
- flat weeks = weeks whose change is exactly 0;
- co-movement = the Pearson correlation of a state's weekly changes with the leave-one-out median change of the other market-priced states.
- `possible_price_regulation` if flat weeks ≥ 4 or co-movement < 0.50. Catches IE, HR, SI, SK, FI and MT.

**Tests** (all exploratory):
- the primary test excluding `druzhba_supplied`;
- Spearman of each supply-route variable with both € outcomes;
- Mann–Whitney U of `rise_avg_eur` by `non_seaborne_or_domestic` (BG excluded as unknown);
- OLS on ranks: rank(`rise_avg_eur`) ~ rank(composite) + flag. Its coefficients are descriptive; n is too small for inference.

All results are associations only and imply no causal claim.

