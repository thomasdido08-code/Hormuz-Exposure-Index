"""Phase 1 data audit for the Hormuz Exposure Index v4.

Rerunnable: downloads (or reuses) raw files in data/raw/, checks coverage of each
candidate source for EU27, and writes data/processed/audit_results.json.
Nothing here is estimated; it only reports what the sources contain.

    python 00_audit.py            # reuse cached raw files
    python 00_audit.py --refresh  # re-download
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

import openpyxl
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"
API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
TOC = "https://ec.europa.eu/eurostat/api/dissemination/catalogue/toc/txt?lang=EN"
WOB_PAGE = "https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en"
WOB_HISTORY = ("https://energy.ec.europa.eu/document/download/906e60ca-8b6a-44e7-8589-652854d2fd3f_en"
               "?filename=Weekly_Oil_Bulletin_Prices_History_maticni_4web.xlsx")

EU27 = ["BE", "BG", "CZ", "DK", "DE", "EE", "IE", "EL", "ES", "FR", "HR", "IT", "CY", "LV", "LT",
        "LU", "HU", "MT", "NL", "AT", "PL", "PT", "RO", "SI", "SK", "FI", "SE"]
GULF = ["SA", "IQ", "KW", "AE", "QA", "BH", "OM", "IR"]
PRODUCTS = {"O4100_TOT": "crude", "O4671": "gas oil/diesel", "O4661": "kerosene-type jet fuel"}
EU_AGGREGATES = ["EU27_2020", "EU28"]  # partner aggregates that duplicate member-state rows
LOG: list[dict] = []


def get(url: str, path: Path, refresh: bool, params=None) -> Path:
    if refresh or not path.exists():
        r = requests.get(url, params=params, timeout=300)
        r.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.content)
        LOG.append({"file": str(path.relative_to(ROOT)), "url": r.url,
                    "downloaded": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")})
    return path


def eurostat(code: str, name: str, refresh: bool, **filters) -> tuple[dict, pd.DataFrame]:
    params = [("format", "JSON"), ("lang", "EN")]
    for k, v in filters.items():
        for x in (v if isinstance(v, list) else [v]):
            params.append((k, str(x)))
    p = get(f"{API}/{code}", RAW / f"{name}.json", refresh, params)
    doc = json.loads(p.read_text())
    ids, size = doc["id"], doc["size"]
    inv = [{i: c for c, i in doc["dimension"][k]["category"]["index"].items()} for k in ids]
    rows = []
    for k in sorted(set(doc.get("value", {})) | set(doc.get("status", {})), key=int):
        n, codes = int(k), []
        for s, iv in zip(reversed(size), reversed(inv)):
            codes.append(iv[n % s])
            n //= s
        r = dict(zip(ids, reversed(codes)))
        r["value"] = doc.get("value", {}).get(k)
        r["status"] = doc.get("status", {}).get(k, "")
        rows.append(r)
    df = pd.DataFrame(rows)
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return doc, df


def catalogue(refresh: bool) -> dict:
    lines = get(TOC, RAW / "eurostat_toc.txt", refresh).read_text().splitlines()
    out = {}
    for ln in lines:
        f = [x.strip().strip('"') for x in ln.split("\t")]
        if len(f) >= 7 and f[2] == "dataset":
            out[f[1]] = {"title": f[0], "updated": f[3], "start": f[5], "end": f[6]}
    return out


def audit_imports(refresh: bool) -> dict:
    doc, df = eurostat("nrg_ti_oilm", "nrg_ti_oilm_2025_2026", refresh, geo=EU27,
                       siec=list(PRODUCTS), sinceTimePeriod="2025-01")
    partners = doc["dimension"]["partner"]["category"]["label"]
    res = {"gulf_partner_codes_present": [g for g in GULF if g in partners],
           "latest_month_overall": df[df.value.notna()].time.max(), "by_product": {}}
    y = df[df.time.str.startswith("2025")]
    for s, label in PRODUCTS.items():
        t = y[y.siec == s]
        tot_rows = t[(t.partner == "TOTAL") & t.value.notna()]
        months = tot_rows.groupby("geo").size().reindex(EU27).fillna(0).astype(int)
        missing = {g: sorted({f"2025-{m:02d}" for m in range(1, 13)} - set(tot_rows[tot_rows.geo == g].time))
                   for g in EU27 if months[g] < 12}
        per = {}
        for g in EU27:
            tg = t[t.geo == g]
            total = tg[tg.partner == "TOTAL"].value.sum()
            parts = tg[(tg.partner != "TOTAL") & ~tg.partner.isin(EU_AGGREGATES)].value.sum()
            unal = tg[(tg.partner == "NSP") | tg.partner.str.endswith("_OTH")].value.sum()
            gulf = tg[tg.partner.isin(GULF)].value.sum()
            per[g] = {"total_kt_2025": round(total, 1), "partner_sum_minus_total": round(parts - total, 3),
                      "unallocated_share": round(unal / total, 3) if total else None,
                      "gulf_share_incl_OM": round(gulf / total, 3) if total else None}
        latest = df[(df.siec == s) & (df.partner == "TOTAL") & df.value.notna()].groupby("geo").time.max()
        res["by_product"][label] = {
            "siec": s, "countries_with_12_months_2025": int((months == 12).sum()),
            "missing_months_2025": missing,
            "confidential_cells_2025": {f"{g}/{p}": sorted(x.time) for (g, p), x in
                                        t[t.status.str.contains("c", case=False)].groupby(["geo", "partner"])},
            "latest_month_min": latest.min(), "latest_month_max": latest.max(), "per_country": per}
    return res


def audit_stocks(refresh: bool) -> dict:
    flows = ["STKCL_EUE", "STKCL_EUE_NAT", "STKCL_EUE_ABR_EU_OTH_OA"]
    doc, df = eurostat("nrg_stk_oilm", "nrg_stk_oilm_2024_2026", refresh, geo=EU27, stk_flow=flows,
                       siec=list(PRODUCTS) + ["O4000"], sinceTimePeriod="2024-01")
    v = df[df.value.notna()]
    res = {"stk_flows_used": flows, "latest_month_overall": v.time.max(), "by_product": {}}
    e = v[v.stk_flow == "STKCL_EUE"]
    for s in list(PRODUCTS) + ["O4000"]:
        t = e[e.siec == s]
        n25 = t[t.time.str.startswith("2025")].groupby("geo").size().reindex(EU27).fillna(0).astype(int)
        last = t.groupby("geo").time.max().reindex(EU27)
        res["by_product"][s] = {
            "countries_with_12_months_2025": int((n25 == 12).sum()),
            "missing_months_2025": {g: sorted({f"2025-{m:02d}" for m in range(1, 13)}
                                              - set(t[(t.geo == g) & t.time.str.startswith("2025")].time))
                                    for g in EU27 if n25[g] < 12},
            "latest_month_min": last.min(), "latest_month_max": last.max(),
            "dec_2025_kt": t[t.time == "2025-12"].set_index("geo").value.reindex(EU27).round(0).to_dict()}
    res["status_flags"] = sorted(set(df.status) - {""})
    _, o = eurostat("nrg_stk_oem", "nrg_stk_oem_2024_2026", refresh, geo=EU27, stk_flow="STK_EUE_DIR",
                    unit="NR", sinceTimePeriod="2024-01")
    o = o[o.value.notna()]
    d25 = o[o.time.str.startswith("2025")].groupby("geo").value.mean().reindex(EU27)
    res["total_days_2025_mean"] = {"min": round(d25.min(), 1), "min_geo": d25.idxmin(),
                                   "q1": round(d25.quantile(0.25), 1), "median": round(d25.median(), 1),
                                   "q3": round(d25.quantile(0.75), 1), "max": round(d25.max(), 1),
                                   "max_geo": d25.idxmax(),
                                   "latest_month_min": o.groupby("geo").time.max().min(),
                                   "latest_month_max": o.time.max()}
    return res


def audit_refining(refresh: bool, toc: dict) -> dict:
    hits = {k: v["title"] for k, v in toc.items() if "refin" in v["title"].lower()}
    _, df = eurostat("nrg_cb_oil", "nrg_cb_oil_refining_2024_2025", refresh, geo=EU27,
                     nrg_bal=["TO_RPI_RO", "GID_CAL", "GID_OBS", "RI_OBS"],
                     siec=list(PRODUCTS), time=[2024, 2025])
    v = df[df.value.notna() & (df.time == "2025")]
    cov = {}
    for s in PRODUCTS:
        for b in ["TO_RPI_RO", "GID_CAL", "GID_OBS", "RI_OBS"]:
            t = v[(v.siec == s) & (v.nrg_bal == b)].set_index("geo").value.reindex(EU27)
            if t.notna().any():
                cov[f"{s}/{b}"] = {"present": int(t.notna().sum()), "missing": list(t[t.isna()].index)}
    obs = v[(v.siec == "O4671") & (v.nrg_bal == "GID_OBS")].set_index("geo").value
    cal = v[(v.siec == "O4671") & (v.nrg_bal == "GID_CAL")].set_index("geo").value
    ratio = (obs / cal).dropna()
    suspect = {g: {"GID_OBS": round(obs[g], 1), "GID_CAL": round(cal[g], 1)} for g in ratio.index if ratio[g] < 0.5}
    conf = df[df.status.str.contains("C")][["geo", "time", "siec", "nrg_bal"]].to_dict("records")
    return {"eurostat_datasets_with_refin_in_title": hits, "nrg_cb_oil_2025_coverage": cov,
            "diesel_GID_OBS_below_half_of_GID_CAL": suspect,
            "confidential_cells": conf}


def audit_wob(refresh: bool) -> dict:
    page = get(WOB_PAGE, RAW / "wob_page.html", refresh).read_text(errors="ignore")
    path = get(WOB_HISTORY, RAW / "Weekly_Oil_Bulletin_Prices_History.xlsx", refresh)
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out = {"history_link_on_page": "906e60ca-8b6a-44e7-8589-652854d2fd3f" in page, "sheets": wb.sheetnames}
    rows = list(wb["Prices wo taxes"].iter_rows(values_only=True))
    hdr = rows[0]
    cols = {i: h.split("_")[0] for i, h in enumerate(hdr)
            if isinstance(h, str) and h.endswith("_price_wo_tax_diesel")}
    data = [r for r in rows[3:] if isinstance(r[0], dt.datetime)]
    df = pd.DataFrame([[r[0]] + [r[i] for i in cols] for r in data], columns=["date"] + list(cols.values()))
    df = df.sort_values("date")
    wob_codes = {"EL": "GR"}
    since = df[df.date >= "2025-01-01"]
    pre = df[df.date < "2026-02-28"].date.max()
    out.update({
        "unit_row": rows[2][2], "first_week": str(df.date.min().date()), "last_week": str(df.date.max().date()),
        "weeks_since_2025": int(len(since)),
        "week_spacing_days_since_2025": sorted(set(since.date.diff().dropna().dt.days.astype(int))),
        "eu27_columns_present": sum(wob_codes.get(g, g) in df.columns for g in EU27),
        "missing_values_since_2025": {g: int(since[wob_codes.get(g, g)].isna().sum()) for g in EU27
                                      if since[wob_codes.get(g, g)].isna().any()},
        "last_week_before_2026_02_28": str(pre.date()),
        "weeks_mar_jun_2026": int(((df.date >= "2026-03-01") & (df.date <= "2026-06-30")).sum()),
    })
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    refresh = ap.parse_args().refresh
    toc = catalogue(refresh)
    codes = ["nrg_ti_oil", "nrg_ti_oilm", "nrg_stk_oilm", "nrg_stk_oam", "nrg_stk_oem", "nrg_cb_oil", "nrg_cb_oilm"]
    res = {"catalogue": {c: toc.get(c, "NOT IN CATALOGUE") for c in codes},
           "a_imports": audit_imports(refresh), "b_stocks": audit_stocks(refresh),
           "c_refining": audit_refining(refresh, toc), "d_wob": audit_wob(refresh)}
    PROC.mkdir(parents=True, exist_ok=True)
    (PROC / "audit_results.json").write_text(json.dumps(res, indent=2, default=str))
    if LOG:
        log = PROC / "download_log.json"
        prev = json.loads(log.read_text()) if log.exists() else []
        log.write_text(json.dumps(prev + LOG, indent=2))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
