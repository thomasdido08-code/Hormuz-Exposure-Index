# Exploratory supply-route and price-regulation checks (v4.1, post-hoc)

**Why these are post-hoc.** All of the checks below were added after seeing the v4 results, in which the lowest price rises included Druzhba-connected states. They are not part of the pre-specified test. Thresholds were set in `config.yaml` before the first run and not changed afterwards. Every row is in `results/validation.csv` (family = exploratory, unless noted), with Holm adjustment across all 100 tests. **Nothing here survives Holm (all adjusted p = 1.0).** n ≈ 20–26, so everything is descriptive.

## What was tested (outcome: € rise, EU27 excl. Malta)

| Check | Result |
|---|---|
| Russian share of 2025 crude imports vs € rise (avg) | ρ = −0.36, p = 0.077, n = 25 |
| Domestic crude production ÷ refinery intake vs € rise | ρ = −0.48, p = 0.032, n = 20 (no refinery: undefined; BG production confidential) |
| Diesel refining surplus vs € rise | ρ = −0.05, p = 0.82, n = 26 |
| Primary test excluding `druzhba_supplied` (HU, SK) | ρ = 0.15, p = 0.49, n = 24 (avg); ρ = 0.07, p = 0.74 (peak) |
| Mann–Whitney, `non_seaborne_or_domestic` = 1 (HU, DK, SK) vs 0 (22 states) | medians €163 vs €329; U = 7, p = 0.027 |
| Rank regression: rank(€ rise) ~ rank(composite) + flag | flag −9.4 rank places (SE 4.4, p = 0.044); composite 0.06 (p = 0.75); R² = 0.20, n = 25 |
| Primary test excluding `possible_price_regulation` (IE, HR, SI, SK, FI) | ρ = 0.24, p = 0.30, n = 21 (robustness) |
| Primary test excluding verified regulation | not run: no entry has `verified: true` yet |

Flags (thresholds fixed before running):
- **`druzhba_supplied`** (Russian share of 2025 crude ≥ 0.20): HU 0.895, SK 0.826. BG is unknown: its crude partners are 100% unallocated.
- **`non_seaborne_or_domestic`** (Russian share ≥ 0.50 or domestic ratio ≥ 0.50): HU, SK, and DK (domestic ratio 0.508).
- **`possible_price_regulation`** (≥ 4 flat weeks or co-movement r < 0.50, Mar–Jun 2026): IE (r = 0.30), HR (0.36), SI (0.26), SK (0.48), FI (0.48), plus MT (18 flat weeks; already excluded).

## What weakens the supply-route reading
- **The group effect rests on two countries.** The "non-seaborne" group is 3 states. DK's € rise (€320) is close to the overall median (€325), so the low group median comes from HU and SK alone.
- **Two of the four lowest rises have no supply-route flag.** RO (€218) and EL (€248) are seaborne refiners with no Russian crude in 2025 and no regulation flag.
- **SK is confounded with possible price regulation.** It is both Druzhba-supplied and flagged by the regulation screen, so the two cannot be separated.
- **Russian supply was already falling.** HU's and SK's Russian crude shares fell to 0.56 and 0.50 in Mar–Jun 2026.
- **Removing HU and SK reveals nothing.** Without them, the composite still shows no detectable association (ρ = 0.15).
- **The domestic-crude result is a small subset.** It uses only the 20 states with refinery intake.

## Bottom line
The two Druzhba-supplied states, HU and SK, had among the smallest € price rises. Across the EU, a lower Russian or domestic share of crude supply is loosely associated with larger rises. But this pattern rests on two to three countries, one of which (SK) may also have regulated prices; it does not survive multiple-testing correction; and it does not explain the next-lowest rises (RO, EL). It is a hypothesis for a larger panel or for country case studies, not a finding, and nothing here shows that Russian crude caused lower price rises.
