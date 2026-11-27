"""Step 1: download every raw input into data/raw/ (cached; --refresh to re-download).

Raw files are never modified after download. The request URL and UTC time of each
download are appended to data/processed/download_log.json.
"""
from __future__ import annotations

import argparse

from src.common import API, RAW, WOB_HISTORY_URL, cfg, download, eurostat_params


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    refresh = ap.parse_args().refresh
    c = cfg()
    eu, prods = c["eu27"], list(c["products"].values())
    y = c["baseline"]["year"]

    requests_ = {
        # Imports by partner, monthly, crude/diesel/jet, baseline year through latest.
        "nrg_ti_oilm_2025_2026.json": ("nrg_ti_oilm", dict(geo=eu, siec=prods, sinceTimePeriod=f"{y}-01")),
        # Emergency stocks by product (total, national, held abroad), monthly.
        "nrg_stk_oilm_2024_2026.json": ("nrg_stk_oilm", dict(
            geo=eu, stk_flow=["STKCL_EUE", "STKCL_EUE_NAT", "STKCL_EUE_ABR_EU_OTH_OA"],
            siec=prods + ["O4000"], sinceTimePeriod=f"{y - 1}-01")),
        # Total emergency stocks in days (context only).
        "nrg_stk_oem_2024_2026.json": ("nrg_stk_oem", dict(geo=eu, stk_flow="STK_EUE_DIR", unit="NR",
                                                            sinceTimePeriod=f"{y - 1}-01")),
        # Refinery output and gross inland deliveries by product, annual.
        "nrg_cb_oil_refining_2024_2025.json": ("nrg_cb_oil", dict(
            geo=eu, nrg_bal=["TO_RPI_RO", "GID_CAL", "GID_OBS", "RI_OBS"], siec=prods, time=[y - 1, y])),
        # v4.1: crude indigenous production and observed refinery intake (domestic_crude_ratio).
        "nrg_cb_oil_crude_supply_2024_2025.json": ("nrg_cb_oil", dict(
            geo=eu, nrg_bal=[c["crude_supply"]["production"], c["crude_supply"]["refinery_intake"]],
            siec=c["crude_supply"]["siec"], time=[y - 1, y])),
    }
    print("Eurostat:")
    for fname, (code, filters) in requests_.items():
        download(f"{API}/{code}", RAW / fname, refresh, eurostat_params(**filters))
    print("Weekly Oil Bulletin:")
    download(WOB_HISTORY_URL, RAW / "Weekly_Oil_Bulletin_Prices_History.xlsx", refresh)


if __name__ == "__main__":
    main()
