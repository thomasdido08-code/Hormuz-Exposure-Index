"""Step 3: validate the pre-crisis index against the 2026 diesel price shock.

Outcome: Weekly Oil Bulletin pre-tax automotive diesel price (EUR/1000 l), per member state.
  base     = last weekly observation before the crisis start (config: crisis_start)
  peak     = maximum weekly price within the window (config: window_start..window_end)
  average  = mean weekly price within the same window
  rise     = (peak or average) / base - 1   (primary, %); also EUR/1000 l (secondary)

Test: Spearman rank correlation, every predictor x outcome, reported with n and p.
All tests that were run are written to results/validation.csv, with a Holm-adjusted p
over the whole table. No test is dropped.

Administered prices: a member state whose Bulletin pre-tax diesel price did not change in
any week of the baseline year is treated as having an administered (non-market) price and
is excluded from the primary sample. This rule was added after inspecting the data: it
excludes Malta (price unchanged since June 2020). Results including it are also reported.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from src.common import RAW, RESULTS, cfg, read_wob_pretax

# (column in index.csv, exposure direction, label, family)
PREDICTORS = [
    ("composite_weighted", +1, "Composite (weighted)", "primary"),
    ("composite_equal", +1, "Composite (equal weights)", "pre-declared variant"),
    ("composite_gulf_only", +1, "Composite (Gulf components only)", "pre-declared variant"),
    ("composite_weighted_hub_adj", +1, "Composite (hub-adjusted shares)", "pre-declared variant"),
    ("gulf_share_crude", +1, "Gulf share, crude", "component"),
    ("gulf_share_diesel", +1, "Gulf share, diesel", "component"),
    ("gulf_share_jet", +1, "Gulf share, jet", "component"),
    ("gulf_draw_rate_crude", +1, "Gulf draw rate, crude (1/cover)", "component"),
    ("gulf_draw_rate_diesel", +1, "Gulf draw rate, diesel (1/cover)", "component"),
    ("gulf_draw_rate_jet", +1, "Gulf draw rate, jet (1/cover)", "component"),
    ("refining_ratio_diesel", -1, "Refining ratio, diesel (reversed)", "component"),
    ("refining_ratio_jet", -1, "Refining ratio, jet (reversed)", "component"),
    ("stock_days_total", -1, "Total stock days (reversed)", "context"),
]


def holm(p: pd.Series) -> pd.Series:
    order = p.sort_values().index
    m, run, out = len(p), 0.0, {}
    for i, k in enumerate(order):
        run = max(run, min(1.0, (m - i) * p[k]))
        out[k] = run
    return pd.Series(out).reindex(p.index)


def price_changes(c: dict) -> pd.DataFrame:
    wob = read_wob_pretax(RAW / "Weekly_Oil_Bulletin_Prices_History.xlsx", c["validation"]["outcome_product"])
    wob = wob[wob.geo.isin(c["eu27"])]
    start = pd.Timestamp(c["crisis_start"])
    w0, w1 = pd.Timestamp(c["validation"]["window_start"]), pd.Timestamp(c["validation"]["window_end"])
    rows = []
    for geo, g in wob.groupby("geo"):
        g = g.dropna(subset=["price"])
        pre = g[g.date < start]
        base = pre.iloc[-1]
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
    y = str(c["baseline"]["year"])
    changes = wob[wob.date.dt.year == int(y)].dropna().groupby("geo").price.apply(
        lambda s: int((s.diff().dropna() != 0).sum()))
    out["price_changes_in_baseline_year"] = changes.reindex(out.index).fillna(0).astype(int)
    out["administered_price"] = out.price_changes_in_baseline_year == 0
    out["euro_area"] = ~out.index.isin(c["non_euro"])
    return out


def main() -> None:
    c = cfg()
    idx = pd.read_csv(RESULTS / "index.csv", index_col="geo")
    # Composite convention: no imports of a product => zero Gulf share on it.
    for p in c["products"]:
        idx[f"gulf_share_{p}"] = idx[f"gulf_share_{p}"].mask(idx[f"imports_{p}_kt"] == 0, 0.0)
    pc = price_changes(c)
    pc.to_csv(RESULTS / "price_changes.csv", float_format="%.6g")
    df = idx.join(pc, how="inner")

    tests = []
    mkt = ~df.administered_price
    samples = {"EU27 excl. administered prices": df.index[mkt],
               "EU27 incl. administered prices": df.index,
               "euro area excl. administered (FX check)": df.index[mkt & df.euro_area]}
    PRIMARY_SAMPLE = "EU27 excl. administered prices"
    for col, direction, label, family in PREDICTORS:
        for outcome in ["rise_avg_pct", "rise_peak_pct"]:
            for sname, sidx in samples.items():
                if sname != PRIMARY_SAMPLE and not family.startswith(("primary", "pre-declared")):
                    continue
                x = (direction * df.loc[sidx, col]).replace([np.inf, -np.inf], np.nan)
                # inf draw rate (Gulf imports, zero stock) = most exposed: rank it top, not drop it
                x = x.fillna(np.inf) if df.loc[sidx, col].isin([np.inf]).any() else x
                ok = x.notna() & df.loc[sidx, outcome].notna()
                rho, p = spearmanr(x[ok], df.loc[sidx, outcome][ok])
                tests.append({"predictor": col, "label": label, "family": family, "outcome": outcome,
                              "sample": sname, "n": int(ok.sum()), "spearman_rho": rho, "p_value": p})
        if family == "primary":
            for outcome in ["rise_avg_eur", "rise_peak_eur"]:
                sidx = samples[PRIMARY_SAMPLE]
                x = direction * df.loc[sidx, col]
                ok = x.notna()
                rho, p = spearmanr(x[ok], df.loc[sidx, outcome][ok])
                tests.append({"predictor": col, "label": label, "family": "primary (EUR rise)",
                              "outcome": outcome, "sample": PRIMARY_SAMPLE, "n": int(ok.sum()),
                              "spearman_rho": rho, "p_value": p})
    v = pd.DataFrame(tests)
    v["p_holm_all_tests"] = holm(v.p_value)
    v.to_csv(RESULTS / "validation.csv", index=False, float_format="%.4g")

    pd.set_option("display.width", 200)
    print("Price changes (pre-tax diesel, EUR/1000 l):")
    print(pc.round(1).sort_values("rise_avg_pct", ascending=False).to_string())
    print("\nAdministered prices excluded from primary sample:", list(pc.index[pc.administered_price]))
    print("\nDispersion of % rises (excl. administered prices):")
    print(pc.loc[~pc.administered_price, ["rise_peak_pct", "rise_avg_pct"]].describe().round(2).to_string())
    print("\nSpearman tests:")
    print(v.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
