"""v4.1 exploratory (post-hoc) variables: supply routes and price-regulation screening.

Everything here is computed from cached raw files; gaps are flagged, never filled.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .common import RAW, read_jsonstat


def _share(df: pd.DataFrame, partner: str, months: list[str] | None, c: dict) -> pd.DataFrame:
    """Partner share of imports per geo, over months with a reported TOTAL (optionally
    restricted to `months`). Returns share, months used, unallocated share."""
    rows = []
    for geo, g in df.groupby("geo"):
        tot = g[(g.partner == "TOTAL") & g.value.notna()]
        if months is not None:
            tot = tot[tot.time.isin(months)]
        used = sorted(tot.time)
        parts = g[(g.partner != "TOTAL") & g.time.isin(used) & ~g.partner.isin(c["partner_aggregates"])]
        total = tot.value.sum()
        un = parts[parts.partner.isin(c["unallocated_partners"])].value.sum()
        rows.append({"geo": geo, "total_kt": total, "months": len(used),
                     "partner_kt": parts[parts.partner == partner].value.sum(),
                     "unallocated_share": un / total if total else np.nan})
    out = pd.DataFrame(rows).set_index("geo")
    out["share"] = (out.partner_kt / out.total_kt).where(out.total_kt > 0)
    out.loc[out.unallocated_share >= c["thresholds"]["unallocated_max"], "share"] = np.nan
    return out


def supply_routes(c: dict) -> pd.DataFrame:
    sr, year = c["supply_routes"], c["baseline"]["year"]
    ru = sr["russia_partner"]
    imp = read_jsonstat(RAW / "nrg_ti_oilm_2025_2026.json")
    imp = imp[imp.geo.isin(c["eu27"])]
    crude = imp[imp.siec == c["products"]["crude"]]
    diesel = imp[imp.siec == c["products"]["diesel"]]
    y25 = [f"{year}-{m:02d}" for m in range(1, 13)]
    a, b = sr["window_2026"]
    win = sorted({t for t in crude.time if a <= t <= b})

    c25 = _share(crude[crude.time.isin(y25)], ru, None, c)
    c26 = _share(crude, ru, win, c)
    d25 = _share(diesel[diesel.time.isin(y25)], ru, None, c)
    out = pd.DataFrame(index=pd.Index(c["eu27"], name="geo"))
    out["crude_imports_2025_kt"] = c25.total_kt
    out["ru_crude_2025_kt"] = c25.partner_kt
    out["ru_share_crude_2025"] = c25.share
    out["ru_share_crude_2026_window"] = c26.share
    out["crude_months_2026_window"] = c26.months
    out["ru_share_diesel_2025"] = d25.share

    cs = read_jsonstat(RAW / "nrg_cb_oil_crude_supply_2024_2025.json")
    cs = cs[(cs.time == str(year)) & cs.geo.isin(c["eu27"])]
    piv = cs.pivot_table(index="geo", columns="nrg_bal", values="value", aggfunc="first").reindex(out.index)
    pst = cs.pivot_table(index="geo", columns="nrg_bal", values="status", aggfunc="first").reindex(out.index)
    prod, ri = c["crude_supply"]["production"], c["crude_supply"]["refinery_intake"]
    out["crude_production_kt"] = piv[prod]
    out["refinery_crude_intake_kt"] = piv[ri]
    out["domestic_crude_ratio"] = (piv[prod] / piv[ri]).where(piv[ri] > 0)

    ref = read_jsonstat(RAW / "nrg_cb_oil_refining_2024_2025.json")
    ref = ref[(ref.time == str(year)) & (ref.siec == c["products"]["diesel"]) & ref.geo.isin(c["eu27"])]
    rp = ref.pivot_table(index="geo", columns="nrg_bal", values="value", aggfunc="first").reindex(out.index)
    oc, gc = c["refining"]["output"], c["refining"]["consumption"]
    out["refining_surplus_diesel"] = ((rp[oc] - rp[gc]) / rp[gc]).where(rp[gc] > 0)

    # Flags. A state with no crude imports has no Russian crude (0 for flag purposes);
    # a state whose crude partners are unknown (>= unallocated_max) gets an unknown (NA) flag.
    ru_known = out.ru_share_crude_2025.where(out.crude_imports_2025_kt > 0, 0.0)
    ru_known = ru_known.mask(c25.unallocated_share.reindex(out.index) >= c["thresholds"]["unallocated_max"])
    out["ru_share_crude_2025_for_flags"] = ru_known
    dz = ru_known >= sr["druzhba_min_ru_share_crude"]
    ns = (ru_known >= sr["non_seaborne_min_ru_share_crude"]) | \
         (out.domestic_crude_ratio.fillna(0) >= sr["non_seaborne_min_domestic_ratio"])
    out["druzhba_supplied"] = dz.astype("boolean").mask(ru_known.isna())
    # unknown Russian share: flag only decidable if the domestic condition already holds
    ns_b = ns.astype("boolean").mask(ru_known.isna() & ~(out.domestic_crude_ratio.fillna(0)
                                                       >= sr["non_seaborne_min_domestic_ratio"]))
    out["non_seaborne_or_domestic"] = ns_b

    notes = {g: [] for g in out.index}
    for g in out.index:
        if out.at[g, "crude_imports_2025_kt"] == 0:
            notes[g].append("no_crude_imports_2025")
        if pd.isna(ru_known[g]):
            notes[g].append("ru_share_unknown_crude_partners_unallocated")
        if out.at[g, "crude_months_2026_window"] < len(win):
            notes[g].append(f"crude_2026_window_{int(out.at[g, 'crude_months_2026_window'])}_of_{len(win)}_months")
        if pd.isna(out.at[g, "domestic_crude_ratio"]):
            if "C" in str(pst.at[g, prod]):
                notes[g].append("domestic_crude_ratio_missing_crude_production_confidential")
            elif not (piv.at[g, ri] > 0):
                notes[g].append("domestic_crude_ratio_undefined_no_refinery_intake")
            else:
                notes[g].append("domestic_crude_ratio_missing")
    out["notes"] = [";".join(notes[g]) for g in out.index]
    return out


def price_regulation_screen(wob: pd.DataFrame, c: dict, administered: list[str]) -> pd.DataFrame:
    """Per state, in the validation window: weeks with exactly zero pre-tax price change, and
    Pearson correlation of weekly changes with the leave-one-out EU median weekly change
    (administered-price states excluded from the median). Screening flag, not proof."""
    scr = c["price_regulation_screen"]
    start = pd.Timestamp(c["crisis_start"])
    w0, w1 = pd.Timestamp(c["validation"]["window_start"]), pd.Timestamp(c["validation"]["window_end"])
    wide = wob[wob.geo.isin(c["eu27"])].pivot_table(index="date", columns="geo", values="price")
    base_date = wide.index[wide.index < start].max()
    span = wide[(wide.index >= base_date) & (wide.index <= w1)]
    ch = span.diff().iloc[1:]                     # weekly changes for each week in the window
    ch = ch[(ch.index >= w0)]
    rows = []
    for g in c["eu27"]:
        others = [x for x in ch.columns if x != g and x not in administered]
        med = ch[others].median(axis=1)
        flat = int((ch[g].abs() < 1e-9).sum())
        corr = ch[g].corr(med) if ch[g].std() > 0 else np.nan
        rows.append({"geo": g, "weeks_of_changes": int(ch[g].notna().sum()), "flat_weeks": flat,
                     "comovement_corr": corr})
    out = pd.DataFrame(rows).set_index("geo")
    out["possible_price_regulation"] = (out.flat_weeks >= scr["min_flat_weeks"]) | \
                                       (out.comovement_corr.fillna(-np.inf) < scr["min_comovement_corr"])
    reg = {e["geo"]: e for e in c.get("price_regulation", [])}
    out["regulation_template"] = out.index.isin(list(reg))
    out["regulation_verified"] = [bool(reg.get(g, {}).get("verified", False)) for g in out.index]
    out["regulation_type"] = [reg.get(g, {}).get("type", "") for g in out.index]
    return out
