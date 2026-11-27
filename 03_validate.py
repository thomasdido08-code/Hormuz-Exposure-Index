"""Step 3 (v4.1): validate the pre-crisis index against the 2026 diesel price shock.

Outcome: Weekly Oil Bulletin pre-tax automotive diesel price (EUR/1000 l), per member state.
  base   = last weekly observation before crisis_start (23 Feb 2026)
  peak   = maximum weekly price in the window; average = mean weekly price in the window
  rise_avg_eur  = average - base   (v4.1 PRIMARY outcome; chosen POST-HOC, see METHOD.md)
  rise_peak_eur = peak - base      (v4.1 secondary outcome)
  rise_*_pct    = (average or peak) / base - 1   (v4 primary; now robustness only)

Every test that is run is one row of results/validation.csv with family (primary /
robustness / exploratory), role, n, statistic, value, raw p, Holm-adjusted p over the
full table, minimum detectable |rho| (Spearman rows) and a post_hoc flag. Nothing is dropped.

Administered prices (v4 rule, post-hoc): a member state whose Bulletin price did not change
in any week of the baseline year is excluded from the main sample (Malta).
Exploratory supply-route and price-regulation tables go to results/exploratory/.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu, spearmanr

from src.common import RAW, RESULTS, cfg, read_wob_pretax
from src.exploratory import price_regulation_screen, supply_routes
from src.stats import holm, min_detectable_rho, rank_ols

# (column, exposure direction, label, kind)
PREDICTORS = [
    ("composite_weighted", +1, "Composite (weighted)", "composite"),
    ("composite_equal", +1, "Composite (equal weights)", "variant"),
    ("composite_gulf_only", +1, "Composite (Gulf components only)", "variant"),
    ("composite_weighted_hub_adj", +1, "Composite (hub-adjusted shares)", "variant"),
    ("gulf_share_crude", +1, "Gulf share, crude", "component"),
    ("gulf_share_diesel", +1, "Gulf share, diesel", "component"),
    ("gulf_share_jet", +1, "Gulf share, jet", "component"),
    ("gulf_draw_rate_crude", +1, "Gulf draw rate, crude (1/cover)", "component"),
    ("gulf_draw_rate_diesel", +1, "Gulf draw rate, diesel (1/cover)", "component"),
    ("gulf_draw_rate_jet", +1, "Gulf draw rate, jet (1/cover)", "component"),
    ("refining_ratio_diesel", -1, "Refining ratio, diesel (reversed)", "refining"),
    ("refining_ratio_jet", -1, "Refining ratio, jet (reversed)", "refining"),
    ("stock_days_total", -1, "Total stock days (reversed)", "context"),
]
PCT = ["rise_avg_pct", "rise_peak_pct"]
EUR = ["rise_avg_eur", "rise_peak_eur"]


def price_changes(c: dict, wob: pd.DataFrame) -> pd.DataFrame:
    start = pd.Timestamp(c["crisis_start"])
    w0, w1 = pd.Timestamp(c["validation"]["window_start"]), pd.Timestamp(c["validation"]["window_end"])
    rows = []
    for geo, g in wob.groupby("geo"):
        g = g.dropna(subset=["price"])
        base = g[g.date < start].iloc[-1]
        win = g[(g.date >= w0) & (g.date <= w1)]
        pk = win.loc[win.price.idxmax()]
        rows.append({"geo": geo, "base_week": base.date.date(), "base_price": base.price,
                     "peak_week": pk.date.date(), "peak_price": pk.price,
                     "avg_price_window": win.price.mean(), "weeks_in_window": len(win),
                     "rise_peak_pct": 100 * (pk.price / base.price - 1),
                     "rise_avg_pct": 100 * (win.price.mean() / base.price - 1),
                     "rise_peak_eur": pk.price - base.price,
                     "rise_avg_eur": win.price.mean() - base.price})
    out = pd.DataFrame(rows).set_index("geo")
    y = int(c["baseline"]["year"])
    changes = wob[wob.date.dt.year == y].dropna().groupby("geo").price.apply(
        lambda s: int((s.diff().dropna() != 0).sum()))
    out["price_changes_in_baseline_year"] = changes.reindex(out.index).fillna(0).astype(int)
    out["administered_price"] = out.price_changes_in_baseline_year == 0
    out["euro_area"] = ~out.index.isin(c["non_euro"])
    return out


class Registry:
    def __init__(self, df: pd.DataFrame, c: dict):
        self.df, self.c, self.rows = df, c, []
        self.alpha, self.power = c["validation"]["power"]["alpha"], c["validation"]["power"]["power"]

    def spearman(self, sample_name, sidx, col, direction, label, outcome, family, role, post_hoc, note=""):
        x = direction * self.df.loc[sidx, col].astype(float)
        y = self.df.loc[sidx, outcome].astype(float)
        ok = x.notna() & y.notna()            # inf (zero stock with Gulf imports) is kept: ranks top
        rho, p = spearmanr(x[ok], y[ok])
        n = int(ok.sum())
        self.rows.append(dict(family=family, role=role, predictor=col, label=label, outcome=outcome,
                              sample=sample_name, n=n, statistic="Spearman rho", value=rho, p_raw=p,
                              min_detectable_abs_rho=min_detectable_rho(n, self.alpha, self.power),
                              post_hoc=post_hoc, note=note))

    def other(self, **kw):
        self.rows.append(kw)

    def frame(self) -> pd.DataFrame:
        v = pd.DataFrame(self.rows)
        v["p_holm"] = holm(v["p_raw"])
        v.insert(0, "version", self.c["version"])
        cols = ["version", "family", "role", "predictor", "label", "outcome", "sample", "n", "statistic",
                "value", "p_raw", "p_holm", "min_detectable_abs_rho", "post_hoc", "note"]
        return v[cols]


def main() -> None:
    c = cfg()
    out_dir = RESULTS / "exploratory"
    out_dir.mkdir(parents=True, exist_ok=True)
    idx = pd.read_csv(RESULTS / "index.csv", index_col="geo")
    for p in c["products"]:   # composite convention: no imports of a product => zero Gulf share
        idx[f"gulf_share_{p}"] = idx[f"gulf_share_{p}"].mask(idx[f"imports_{p}_kt"] == 0, 0.0)
    wob = read_wob_pretax(RAW / "Weekly_Oil_Bulletin_Prices_History.xlsx", c["validation"]["outcome_product"])
    wob = wob[wob.geo.isin(c["eu27"])]
    pc = price_changes(c, wob)
    administered = list(pc.index[pc.administered_price])
    sr = supply_routes(c)
    scr = price_regulation_screen(wob, c, administered)
    df = idx.join(pc, how="inner").join(sr.drop(columns=["notes"])).join(scr)

    mkt = ~df.administered_price
    S = {"MKT": ("EU27 excl. administered prices", df.index[mkt]),
         "ALL": ("EU27 incl. administered prices", df.index),
         "EA": ("euro area excl. administered", df.index[mkt & df.euro_area])}
    R = Registry(df, c)

    # --- A. v4 tests, % outcomes, unchanged values, re-labelled --------------------------
    for col, d, label, kind in PREDICTORS:
        for o in PCT:
            if kind == "composite":
                fam, role = "robustness", "v4 pre-declared primary (% outcome)"
            elif kind == "variant":
                fam, role = "robustness", "v4 pre-declared variant (% outcome)"
            elif kind == "refining":
                fam, role = "exploratory", "component, refining (% outcome)"
            elif kind == "context":
                fam, role = "robustness", "context (% outcome)"
            else:
                fam, role = "robustness", "component (% outcome)"
            R.spearman(*S["MKT"], col, d, label, o, fam, role, True, "v4 row; MT exclusion post-hoc")
            if kind in ("composite", "variant"):
                R.spearman(*S["ALL"], col, d, label, o, "robustness", role + ", incl. MT", False, "v4 row")
                R.spearman(*S["EA"], col, d, label, o, "exploratory", role + ", euro area only", True,
                           "v4 row; FX check; labelled exploratory in v4.1")

    # --- B. EUR outcomes (v4.1) -------------------------------------------------------
    for col, d, label, kind in PREDICTORS:
        for o in EUR:
            if kind == "composite":
                fam = "primary"
                role = "primary" if o == c["validation"]["primary_outcome"] else "secondary outcome"
                note = "EUR outcome chosen after seeing v4 results"
            elif kind == "refining":
                fam, role, note = "exploratory", "component, refining (EUR)", "not pre-specified as a lead"
            elif kind == "context":
                fam, role, note = "robustness", "context (EUR)", ""
            else:
                fam, role, note = "robustness", f"{kind} (EUR)", ""
            R.spearman(*S["MKT"], col, d, label, o, fam, role, True, note)
            if kind in ("composite", "variant"):
                R.spearman(*S["ALL"], col, d, label, o, "robustness", role + ", incl. MT", True, "")
                R.spearman(*S["EA"], col, d, label, o, "exploratory", role + ", euro area only", True, "FX check")

    # --- C. Baseline confound (reason for the switch) ----------------------------------
    for o in PCT + EUR:
        R.spearman(*S["MKT"], "base_price", +1, "Base price (23 Feb 2026)", o, "robustness",
                   "baseline confound check", True, "motivates EUR outcome")

    # --- D. Price-regulation exclusions -----------------------------------------------
    po = c["validation"]["primary_outcome"]
    flagged = df.index[df.possible_price_regulation.astype(bool)]
    R.spearman("EU27 excl. administered and possible_price_regulation", df.index[mkt & ~df.index.isin(flagged)],
               "composite_weighted", +1, "Composite (weighted)", po, "robustness",
               "primary excl. screened price regulation", True,
               "excluded: " + ",".join(sorted(set(flagged) - set(administered))))
    verified = df.index[df.regulation_verified.astype(bool)]
    if len(verified):
        R.spearman("EU27 excl. administered and verified regulation", df.index[mkt & ~df.index.isin(verified)],
                   "composite_weighted", +1, "Composite (weighted)", po, "robustness",
                   "primary excl. verified price regulation", True, "excluded: " + ",".join(verified))
    else:
        R.other(family="robustness", role="primary excl. verified price regulation", predictor="composite_weighted",
                label="Composite (weighted)", outcome=po, sample="EU27 excl. administered and verified regulation",
                n=np.nan, statistic="Spearman rho", value=np.nan, p_raw=np.nan, min_detectable_abs_rho=np.nan,
                post_hoc=True, note="not run: 0 entries with verified: true in config.yaml")

    # --- E. Supply routes (exploratory, post-hoc) ---------------------------------------
    dz = df.druzhba_supplied.fillna(False).astype(bool)
    for o in EUR:
        R.spearman("EU27 excl. administered and druzhba_supplied", df.index[mkt & ~dz], "composite_weighted", +1,
                   "Composite (weighted)", o, "exploratory", "primary excl. druzhba_supplied", True,
                   "excluded: " + ",".join(df.index[dz]))
        for col, label in [("ru_share_crude_2025_for_flags", "Russian share of crude imports 2025"),
                           ("domestic_crude_ratio", "Domestic crude production / refinery intake"),
                           ("refining_surplus_diesel", "Diesel refining surplus (output-GID)/GID")]:
            R.spearman(*S["MKT"], col, +1, label, o, "exploratory", "supply route", True,
                       "association only; sign not oriented to exposure")
    grp = df.loc[S["MKT"][1]]
    known = grp[grp.non_seaborne_or_domestic.notna()]
    g1 = known[known.non_seaborne_or_domestic.astype(bool)]
    g0 = known[~known.non_seaborne_or_domestic.astype(bool)]
    u, p = mannwhitneyu(g1[po], g0[po], alternative="two-sided")
    mw = pd.DataFrame([{"group": "non_seaborne_or_domestic = 1", "n": len(g1), "median_rise_avg_eur": g1[po].median(),
                        "members": ",".join(g1.index)},
                       {"group": "non_seaborne_or_domestic = 0", "n": len(g0), "median_rise_avg_eur": g0[po].median(),
                        "members": ",".join(g0.index)}])
    mw["U"], mw["p_raw"] = u, p
    mw.to_csv(out_dir / "mann_whitney_non_seaborne.csv", index=False, float_format="%.6g")
    unknown = ",".join(grp.index[grp.non_seaborne_or_domestic.isna()])
    R.other(family="exploratory", role="supply route group test", predictor="non_seaborne_or_domestic",
            label="Mann-Whitney U: flag=1 vs 0", outcome=po, sample=S["MKT"][0] + (f" (flag unknown: {unknown})" if unknown else ""),
            n=len(known), statistic="Mann-Whitney U", value=u, p_raw=p, min_detectable_abs_rho=np.nan, post_hoc=True,
            note=f"medians: flag=1 {g1[po].median():.1f} (n={len(g1)}), flag=0 {g0[po].median():.1f} (n={len(g0)})")
    reg = rank_ols(grp[po], pd.DataFrame({"composite_weighted": grp.composite_weighted,
                                           "non_seaborne_or_domestic": grp.non_seaborne_or_domestic.astype(float)}),
                   rank_cols=["composite_weighted"])
    reg.insert(0, "outcome", f"rank({po})")
    reg.to_csv(out_dir / "rank_regression.csv", index=False, float_format="%.6g")
    for _, rr in reg[reg.term != "intercept"].iterrows():
        R.other(family="exploratory", role="rank regression (descriptive)", predictor=rr.term,
                label=f"OLS on ranks: rank({po}) ~ rank(composite) + non_seaborne flag", outcome=po,
                sample=S["MKT"][0], n=int(rr.n), statistic="OLS t", value=rr.t, p_raw=rr.p,
                min_detectable_abs_rho=np.nan, post_hoc=True,
                note=f"coef {rr.coef:.3f} (SE {rr.se:.3f}), R2 {rr.r2:.3f}; n too small beyond description")

    v = R.frame()
    v.to_csv(RESULTS / "validation.csv", index=False, float_format="%.4g")
    pc.insert(0, "version", c["version"])
    pc.to_csv(RESULTS / "price_changes.csv", float_format="%.6g")
    sr.insert(0, "version", c["version"])
    sr.to_csv(out_dir / "supply_routes.csv", float_format="%.6g")
    scr.insert(0, "version", c["version"])
    scr.to_csv(out_dir / "price_regulation_screen.csv", float_format="%.6g")
    a = c["validation"]["power"]
    pw = pd.DataFrame([{"n": n, "alpha_two_sided": a["alpha"], "power": a["power"],
                        "min_detectable_abs_rho": min_detectable_rho(n, a["alpha"], a["power"])} for n in (26, 20)])
    pw.to_csv(out_dir / "power.csv", index=False, float_format="%.4g")

    # ---- console report --------------------------------------------------------------
    pd.set_option("display.width", 220)
    pd.set_option("display.max_colwidth", 80)
    print(f"Version {c['version']}; administered prices excluded: {administered}")
    print("\nMinimum detectable |rho| (Fisher z, two-sided):"); print(pw.round(3).to_string(index=False))
    print("\nPrimary / secondary rows:")
    print(v[v.family == "primary"].round(4).to_string(index=False))
    sc = c["supply_routes"]
    print(f"\nFlags — druzhba_supplied: ru_share_crude_2025 >= {sc['druzhba_min_ru_share_crude']}; "
          f"non_seaborne_or_domestic: ru_share >= {sc['non_seaborne_min_ru_share_crude']} OR "
          f"domestic_crude_ratio >= {sc['non_seaborne_min_domestic_ratio']}")
    print(sr[["ru_share_crude_2025", "ru_share_crude_2026_window", "ru_share_diesel_2025", "domestic_crude_ratio",
              "refining_surplus_diesel", "druzhba_supplied", "non_seaborne_or_domestic", "notes"]].round(3).to_string())
    ps = c["price_regulation_screen"]
    print(f"\nPrice-regulation screen: flag if flat_weeks >= {ps['min_flat_weeks']} or "
          f"comovement_corr < {ps['min_comovement_corr']}")
    print(scr.round(3).to_string())
    print("\nMann-Whitney:"); print(mw.round(3).to_string(index=False))
    print("\nRank regression:"); print(reg.round(3).to_string(index=False))
    print(f"\nTests in validation.csv: {len(v)} ({v.p_raw.notna().sum()} with p-values, Holm over these)")
    print(v[v.p_raw < 0.05][["family", "role", "label", "outcome", "sample", "n", "value", "p_raw", "p_holm"]]
          .round(4).to_string(index=False))


if __name__ == "__main__":
    main()
