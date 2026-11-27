"""Shared helpers: paths, config, cached downloads, JSON-stat decoding, Bulletin parsing."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import openpyxl
import pandas as pd
import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
RAW, PROC, RESULTS = ROOT / "data/raw", ROOT / "data/processed", ROOT / "results"
API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
WOB_HISTORY_URL = ("https://energy.ec.europa.eu/document/download/906e60ca-8b6a-44e7-8589-652854d2fd3f_en"
                   "?filename=Weekly_Oil_Bulletin_Prices_History_maticni_4web.xlsx")
WOB_CODES = {"EL": "GR"}  # Bulletin uses GR for Greece


def cfg() -> dict:
    return yaml.safe_load((ROOT / "config.yaml").read_text())


def download(url: str, path: Path, refresh: bool = False, params=None) -> Path:
    """Fetch url to path unless cached. Logs each real download."""
    if path.exists() and not refresh:
        print(f"  [cache] {path.name}")
        return path
    r = requests.get(url, params=params, timeout=300)
    r.raise_for_status()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(r.content)
    PROC.mkdir(parents=True, exist_ok=True)
    log = PROC / "download_log.json"
    entries = json.loads(log.read_text()) if log.exists() else []
    entries.append({"file": str(path.relative_to(ROOT)), "url": r.url,
                    "downloaded": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")})
    log.write_text(json.dumps(entries, indent=2))
    print(f"  [download] {path.name}")
    return path


def eurostat_params(**filters) -> list[tuple[str, str]]:
    params = [("format", "JSON"), ("lang", "EN")]
    for k, v in filters.items():
        for x in (v if isinstance(v, (list, tuple)) else [v]):
            params.append((k, str(x)))
    return params


def read_jsonstat(path: Path) -> pd.DataFrame:
    """Decode a cached Eurostat JSON-stat file into a tidy frame (value + status)."""
    doc = json.loads(path.read_text())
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
    return df


def read_wob_pretax(path: Path, product: str = "diesel") -> pd.DataFrame:
    """Weekly Oil Bulletin 'Prices wo taxes' sheet -> long frame (date, geo, price EUR/1000 l)."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = list(wb["Prices wo taxes"].iter_rows(values_only=True))
    hdr = rows[0]
    cols = {i: h.split("_")[0] for i, h in enumerate(hdr)
            if isinstance(h, str) and h.endswith(f"_price_wo_tax_{product}")}
    data = [r for r in rows[3:] if isinstance(r[0], dt.datetime)]
    wide = pd.DataFrame([[r[0]] + [r[i] for i in cols] for r in data], columns=["date"] + list(cols.values()))
    inv = {v: k for k, v in WOB_CODES.items()}
    long = wide.melt(id_vars="date", var_name="wob_code", value_name="price")
    long["geo"] = long.wob_code.map(lambda c: inv.get(c, c))
    long["price"] = pd.to_numeric(long.price, errors="coerce")
    return long.sort_values(["geo", "date"])[["date", "geo", "price"]]
