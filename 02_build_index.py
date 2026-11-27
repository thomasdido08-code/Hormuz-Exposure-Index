"""Step 2: build the pre-crisis exposure index (baseline = calendar 2025).

Reads only cached raw files (run 01_fetch.py first). Writes:
  data/processed/imports_<year>_by_product.csv   per country x product aggregates
  data/processed/stocks_<year>_by_product.csv    mean monthly emergency stocks
  data/processed/refining_<year>.csv             refinery output and GID_CAL
  results/index.csv                              one row per member state
"""
from __future__ import annotations

import calendar

import numpy as np
import pandas as pd

from src.common import PROC, RAW, RESULTS, cfg, read_jsonstat


def month_days(month: str) -> int:
    y, m = map(int, month.split("-"))
    return calendar.monthrange(y, m)[1]


def build_imports(c: dict, year: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Aggregates per (geo, product) over the months with a reported TOTAL, plus the
    intra-EU partner shares needed for the hub (ARA) variant."""
    prod_of = {v: k for k, v in c["products"].items()}
    df = read_jsonstat(RAW / "nrg_ti_oilm_2025_2026.json")
    df = df[df.time.str.startswith(str(year)) & df.geo.isin(c["eu27"])].copy()
    df["product"] = df.siec.map(prod_of)
    df = df[~df.partner.isin(c["partner_aggregates"])]
    unknown = set(df.partner) - {"TOTAL"} - set(c["unallocated_partners"]) - {p for p in df.partner if len(p) == 2}
    unknown -= {"CN_X_HK"}  # China excluding Hong Kong: a single country
    assert not unknown, f"Unclassified partner codes: {unknown}"

    rows, eu_shares = [], []
    for (geo, prod), g in df.groupby(["geo", "product"]):
        tot = g[(g.partner == "TOTAL") & g.value.notna()]
        months = sorted(tot.time)
        conf = sorted(g[(g.partner == "TOTAL") & g.status.str.contains("c", case=False)].time)
        parts = g[(g.partner != "TOTAL") & g.time.isin(months)]
        total = tot.value.sum()
        r = {"geo": geo, "product": prod, "months": len(months),
             "missing_months": ";".join(sorted({f"{year}-{m:02d}" for m in range(1, 13)} - set(months))),
             "confidential_months": ";".join(conf),
             "days": sum(month_days(m) for m in months),
             "imports_kt": total,
             "partner_sum_kt": parts.value.sum(),
             "gulf_kt": parts[parts.partner.isin(c["gulf_suppliers"])].value.sum(),
             "om_kt": parts[parts.partner == "OM"].value.sum(),
             "unallocated_kt": parts[parts.partner.isin(c["unallocated_partners"])].value.sum()}
        rows.append(r)
        for p, v in parts[parts.partner.isin(c["eu27"])].groupby("partner").value.sum().items():
            eu_shares.append({"geo": geo, "product": prod, "partner": p,
                              "share": v / total if total else np.nan})
    return pd.DataFrame(rows), pd.DataFrame(eu_shares)


def build_stocks(c: dict, year: int) -> pd.DataFrame:
    prod_of = {v: k for k, v in c["products"].items()}
    df = read_jsonstat(RAW / "nrg_stk_oilm_2024_2026.json")
    df = df[df.time.str.startswith(str(year)) & df.geo.isin(c["eu27"]) & df.siec.isin(prod_of)]
    df["product"] = df.siec.map(prod_of)
    out = []
    for (geo, prod), g in df.groupby(["geo", "product"]):
        tot = g[(g.stk_flow == c["stocks"]["flow"]) & g.value.notna()]
        ab = g[(g.stk_flow == c["stocks"]["abroad_flow"]) & g.value.notna()]
        out.append({"geo": geo, "product": prod, "stock_months": len(tot),
                    "stock_missing_months": ";".join(sorted({f"{year}-{m:02d}" for m in range(1, 13)} - set(tot.time))),
                    "stock_mean_kt": tot.value.mean() if len(tot) else np.nan,
                    "stock_abroad_mean_kt": ab.value.mean() if len(ab) else np.nan})
    return pd.DataFrame(out)


def build_refining(c: dict, year: int) -> pd.DataFrame:
    prod_of = {v: k for k, v in c["products"].items()}
    df = read_jsonstat(RAW / "nrg_cb_oil_refining_2024_2025.json")
    df = df[(df.time == str(year)) & df.geo.isin(c["eu27"])]
    df["product"] = df.siec.map(prod_of)
    out = df.pivot_table(index=["geo", "product"], columns="nrg_bal", values="value", aggfunc="first")
    st = df.pivot_table(index=["geo", "product"], columns="nrg_bal", values="status", aggfunc="first")
    out = out.join(st.add_suffix("_status")).reset_index()
    return out


def oriented_pct_rank(x: pd.Series, direction: int) -> pd.Series:
    """Percentile rank (0-1, average ties) of the exposure-oriented value; NaN stays NaN."""
    return (direction * x).rank(pct=True, method="average")


def composite(df: pd.DataFrame, comps: dict, equal: bool = False) -> tuple[pd.Series, pd.Series]:
    num = pd.Series(0.0, index=df.index)
    den = pd.Series(0.0, index=df.index)
    for name, spec in comps.items():
        w = 1.0 if equal else spec["weight"]
        pr = oriented_pct_rank(df[f"cmp_{name}"], spec["direction"])
        num += (w * pr).fillna(0)
        den += w * pr.notna()
    score = (100 * num / den).where(den > 0)
    return score, den


def main() -> None:
    c = cfg()
    year = c["baseline"]["year"]
    th = c["thresholds"]
    print(f"Baseline year: {year}")
    imp, eu_sh = build_imports(c, year)
    stk = build_stocks(c, year)
    ref = build_refining(c, year)
    PROC.mkdir(parents=True, exist_ok=True)
    imp.to_csv(PROC / f"imports_{year}_by_product.csv", index=False)
    eu_sh.to_csv(PROC / f"imports_{year}_intra_eu_partner_shares.csv", index=False)
    stk.to_csv(PROC / f"stocks_{year}_by_product.csv", index=False)
    ref.to_csv(PROC / f"refining_{year}.csv", index=False)

    assert (imp.partner_sum_kt - imp.imports_kt).abs().max() < 0.5, "partner sum != TOTAL"

    out = pd.DataFrame(index=pd.Index(c["eu27"], name="geo"))
    flags = {g: [] for g in out.index}
    m = imp.merge(stk, on=["geo", "product"], how="outer").set_index(["geo", "product"])

    for prod in c["products"]:
        sub = m.xs(prod, level="product").reindex(out.index)
        total, gulf, unal = sub.imports_kt, sub.gulf_kt, sub.unallocated_kt
        sh_un = (unal / total).where(total > 0)
        share = (gulf / total).where(total > 0)
        share_ex_om = ((gulf - sub.om_kt) / total).where(total > 0)
        unknown = sh_un >= th["unallocated_max"]
        share, share_ex_om = share.mask(unknown), share_ex_om.mask(unknown)
        gulf_per_day = (gulf / sub.days).where(sub.days > 0)
        stock = sub.stock_mean_kt
        cover = (stock / gulf_per_day).where((gulf_per_day > 0) & ~unknown)
        draw = (gulf_per_day / stock).where(~unknown)          # 0 when no Gulf imports
        draw = draw.mask((gulf_per_day > 0) & (stock == 0), np.inf)
        draw = draw.mask(total == 0, 0.0)                       # no imports of this product

        out[f"imports_{prod}_kt"] = total
        out[f"gulf_imports_{prod}_kt"] = gulf
        out[f"gulf_share_{prod}"] = share
        out[f"gulf_share_{prod}_ex_om"] = share_ex_om
        out[f"om_share_{prod}"] = (sub.om_kt / total).where(total > 0)
        out[f"unallocated_share_{prod}"] = sh_un
        out[f"import_months_{prod}"] = sub.months
        out[f"stock_{prod}_mean_kt"] = stock
        out[f"stock_{prod}_abroad_share"] = (sub.stock_abroad_mean_kt / stock).where(stock > 0)
        out[f"cover_days_{prod}"] = cover
        out[f"gulf_draw_rate_{prod}"] = draw
        # Composite inputs: no imports of a product => zero Gulf exposure on it.
        out[f"cmp_gulf_share_{prod}"] = share.mask(total == 0, 0.0)
        out[f"cmp_gulf_draw_rate_{prod}"] = draw

        for g in out.index:
            if total[g] == 0:
                flags[g].append(f"no_{prod}_imports")
            elif unknown[g]:
                flags[g].append(f"{prod}_partner_unallocated_{sh_un[g]:.0%}")
            else:
                if sh_un[g] > th["unallocated_warn"]:
                    flags[g].append(f"{prod}_share_lower_bound_unallocated_{sh_un[g]:.0%}")
                if gulf[g] == 0:
                    flags[g].append(f"no_gulf_{prod}_imports")
                elif stock[g] == 0:
                    flags[g].append(f"zero_{prod}_emergency_stock")
                if out.at[g, f"om_share_{prod}"] > 0:
                    flags[g].append(f"oman_in_{prod}")
            if sub.months[g] < 12:
                conf = sub.confidential_months[g]
                flags[g].append(f"{prod}_imports_{int(sub.months[g])}_of_12_months"
                                + ("_rest_confidential" if conf else "_rest_missing"))
            if sub.stock_months[g] < 12:
                flags[g].append(f"{prod}_stock_{int(sub.stock_months[g])}_of_12_months")

    r = ref.set_index(["geo", "product"])
    oc, gc = c["refining"]["output"], c["refining"]["consumption"]
    for prod in c["refining"]["products"]:
        sub = r.xs(prod, level="product").reindex(out.index)
        ratio = (sub[oc] / sub[gc]).where(sub[gc] > 0)
        out[f"refinery_output_{prod}_kt"] = sub[oc]
        out[f"gid_{prod}_kt"] = sub[gc]
        out[f"refining_ratio_{prod}"] = ratio
        out[f"cmp_refining_ratio_{prod}"] = ratio
        for g in out.index[ratio.isna()]:
            st = sub.get(f"{oc}_status", pd.Series(dtype=str)).get(g, "")
            flags[g].append(f"refining_ratio_{prod}_missing" + ("_confidential" if "C" in str(st) else ""))

    # Total emergency stock days (context: shows the low cross-country variation).
    oem = read_jsonstat(RAW / "nrg_stk_oem_2024_2026.json")
    oem = oem[oem.time.str.startswith(str(year)) & oem.value.notna()]
    out["stock_days_total"] = oem.groupby("geo").value.mean().reindex(out.index)

    # Second-order (hub / ARA) variant for products: add Gulf content of intra-EU supply.
    # Supplier j's Gulf content for product p = (Gulf imports of p + refinery output of p x
    # j's crude Gulf share) / (imports of p + refinery output of p). One pass, proportional.
    for prod in c["refining"]["products"]:
        sup = pd.DataFrame(index=out.index)
        refout = out[f"refinery_output_{prod}_kt"].fillna(0)
        crude_share = out["gulf_share_crude"].where(out["imports_crude_kt"] > 0, 0.0)
        sup["content"] = ((out[f"gulf_imports_{prod}_kt"] + refout * crude_share)
                          / (out[f"imports_{prod}_kt"] + refout))
        e = eu_sh[eu_sh["product"] == prod].copy()
        e["content"] = e.partner.map(sup["content"])
        indirect = e.assign(x=e.share * e.content).groupby("geo").x.sum(min_count=1).reindex(out.index).fillna(0)
        unknown_part = e[e.content.isna() & (e.share > 0)].groupby("geo").share.sum().reindex(out.index).fillna(0)
        out[f"gulf_share_{prod}_hub_adj"] = out[f"cmp_gulf_share_{prod}"] + indirect
        out[f"hub_indirect_{prod}"] = indirect
        for g in out.index[unknown_part >= 0.001]:
            flags[g].append(f"{prod}_hub_adj_excludes_{unknown_part[g]:.1%}_from_suppliers_with_unknown_content")

    comps = c["composite"]["components"]
    out["composite_weighted"], den = composite(out, comps)
    out["composite_equal"], _ = composite(out, comps, equal=True)
    hub = out.copy()
    for prod in c["refining"]["products"]:
        hub[f"cmp_gulf_share_{prod}"] = hub[f"gulf_share_{prod}_hub_adj"]
    out["composite_weighted_hub_adj"], _ = composite(hub, comps)
    # Variant: Gulf-specific components only (drops the refining ratios, which are not
    # Gulf-specific). Weights of the remaining components are used as they stand.
    gulf_only = {k: v for k, v in comps.items() if not k.startswith("refining_")}
    out["composite_gulf_only"], _ = composite(out, gulf_only)
    total_w = sum(s["weight"] for s in comps.values())
    for g in out.index[den < total_w - 1e-9]:
        missing = [n for n in comps if pd.isna(out.at[g, f"cmp_{n}"])]
        flags[g].append("composite_missing_" + "+".join(missing))
    for col in ["composite_weighted", "composite_equal", "composite_weighted_hub_adj", "composite_gulf_only"]:
        out[f"rank_{col}"] = out[col].rank(ascending=False, method="min")
    out["data_year"] = year
    out["flags"] = [";".join(flags[g]) for g in out.index]

    # Checks
    for col in [x for x in out.columns if x.startswith(("gulf_share_", "om_share_", "unallocated_share_"))
                and not x.endswith("hub_adj")]:
        s = out[col].dropna()
        assert ((s >= 0) & (s <= 1 + 1e-9)).all(), col
    for col in ["composite_weighted", "composite_equal", "composite_weighted_hub_adj"]:
        s = out[col].dropna()
        assert ((s >= 0) & (s <= 100)).all(), col

    lead = ["data_year", "composite_weighted", "rank_composite_weighted", "composite_equal",
            "rank_composite_equal", "composite_weighted_hub_adj", "rank_composite_weighted_hub_adj",
            "gulf_share_crude", "gulf_share_diesel", "gulf_share_jet",
            "cover_days_crude", "cover_days_diesel", "cover_days_jet",
            "refining_ratio_diesel", "refining_ratio_jet", "stock_days_total", "flags"]
    cols = lead + [x for x in out.columns if x not in lead and not x.startswith("cmp_")]
    RESULTS.mkdir(exist_ok=True)
    out.sort_values("rank_composite_weighted")[cols].to_csv(RESULTS / "index.csv", float_format="%.6g")

    pd.set_option("display.width", 220)
    print(out.sort_values("rank_composite_weighted")[
        ["composite_weighted", "rank_composite_weighted", "composite_equal", "rank_composite_equal",
         "rank_composite_weighted_hub_adj", "rank_composite_gulf_only", "gulf_share_crude", "gulf_share_diesel", "gulf_share_jet",
         "cover_days_diesel", "refining_ratio_diesel"]].round(3).to_string())
    print("Written results/index.csv")


if __name__ == "__main__":
    main()
