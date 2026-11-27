"""Step 4 (v4.1): publication charts (PNG, greyscale, print-safe) from results/*.csv.

  results/chart_scatter_price_eur.png        composite vs EUR diesel price rise (primary)
  results/chart_scatter_price_eur_note.png   same, 1600x1000 px for a half-page, all fonts >= 14 px
  results/chart_refining_eur.png             EXPLORATORY: diesel refining ratio vs EUR rise
  results/chart_composite_rank.png           only if outputs.composite_rank_chart: true
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from src.common import RESULTS, cfg

if "BROWSER_PATH" not in os.environ and Path("/opt/pw-browsers/chromium").exists():
    os.environ["BROWSER_PATH"] = "/opt/pw-browsers/chromium"

INK, MUTED, GRID, BAR = "#1a1a1a", "#6b6b6b", "#e3e3e3", "#4a4a4a"
FAMILY = "Helvetica, Arial, sans-serif"
NAMES = {"BE": "Belgium", "BG": "Bulgaria", "CZ": "Czechia", "DK": "Denmark", "DE": "Germany",
         "EE": "Estonia", "IE": "Ireland", "EL": "Greece", "ES": "Spain", "FR": "France", "HR": "Croatia",
         "IT": "Italy", "CY": "Cyprus", "LV": "Latvia", "LT": "Lithuania", "LU": "Luxembourg",
         "HU": "Hungary", "MT": "Malta", "NL": "Netherlands", "AT": "Austria", "PL": "Poland",
         "PT": "Portugal", "RO": "Romania", "SI": "Slovenia", "SK": "Slovakia", "FI": "Finland", "SE": "Sweden"}
FULL = dict(w=900, h=760, m=dict(l=85, r=30, t=100, b=215), base=14, label=12.5, small=11.5, title=18,
            subtitle=13, marker=11, scale=2)
NOTE = dict(w=1600, h=1000, m=dict(l=130, r=40, t=140, b=235), base=24, label=22, small=19, title=32,
            subtitle=22, marker=19, scale=1)


def layout(fig, title, subtitle, footer, st):
    fig.update_layout(template="plotly_white", font=dict(family=FAMILY, size=st["base"], color=INK),
                      width=st["w"], height=st["h"], margin=st["m"], showlegend=False,
                      paper_bgcolor="white", plot_bgcolor="white",
                      title=dict(text=f"<b>{title}</b><br><span style='font-size:{st['subtitle']}px;color:{MUTED}'>"
                                      f"{subtitle}</span>", x=0, xanchor="left", xref="paper", y=0.975,
                                 yref="container", yanchor="top", font=dict(size=st["title"])))
    fig.add_annotation(text=footer, xref="paper", yref="paper", x=0, y=0, yshift=-st["m"]["b"] + 10,
                       xanchor="left", yanchor="bottom", showarrow=False, align="left",
                       font=dict(size=st["small"], color=MUTED))


def seg_hits(x0, y0, x1, y1, x, y, r) -> bool:
    """True if point (x, y) lies within r of the segment (x0, y0)-(x1, y1)."""
    vx, vy = x1 - x0, y1 - y0
    L = vx * vx + vy * vy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((x - x0) * vx + (y - y0) * vy) / L))
    return (x0 + t * vx - x) ** 2 + (y0 + t * vy - y) ** 2 < r * r


def place_labels(px, py, codes, w, h, widths, r=8, lh=15):
    """Greedy collision-avoiding label placement in plot pixels (y up); far spots get a leader line."""
    dirs = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
    pts, boxes, out = list(zip(px, py)), [], {}
    ov = lambda a, b: not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])
    crowd = [sum(abs(x - px[i]) < 5 * r and abs(y - py[i]) < 3 * r for x, y in pts) for i in range(len(pts))]
    for i in sorted(range(len(pts)), key=lambda i: -crowd[i]):
        lw, best = widths[i], None
        for k, dist in enumerate([1.0, 2.2, 3.4, 4.6]):
            for j, (ux, uy) in enumerate(dirs):
                dx = ux * (r + 3 + lw / 2) * dist * (0.8 if uy else 1)
                dy = uy * (r + 2 + lh / 2) * dist * (0.9 if ux else 1)
                b = (px[i] + dx - lw / 2, py[i] + dy - lh / 2, px[i] + dx + lw / 2, py[i] + dy + lh / 2)
                cost = 10 * sum(ov(b, o) for o in boxes) + 10 * sum(ov(b, (x - r, y - r, x + r, y + r)) for x, y in pts)
                cost += 50 * (b[0] < 0 or b[2] > w or b[1] < 0 or b[3] > h) + k * 1.5 + j * 0.01
                if k > 0:   # leader line must not pass through other markers
                    cost += 8 * sum(seg_hits(px[i], py[i], px[i] + dx, py[i] + dy, x, y, r)
                                    for m, (x, y) in enumerate(pts) if m != i)
                if best is None or cost < best[0]:
                    best = (cost, dx, dy, k > 0, b)
        boxes.append(best[4])
        out[codes[i]] = best[1:4]
    return out


def scatter(d, xcol, ycol, xr, yr, st, title, subtitle, footer, corner, xtitle, ytitle, xfmt="{:.1f}"):
    pw, ph = st["w"] - st["m"]["l"] - st["m"]["r"], st["h"] - st["m"]["t"] - st["m"]["b"]
    px = ((d[xcol] - xr[0]) / (xr[1] - xr[0]) * pw).values
    py = ((d[ycol] - yr[0]) / (yr[1] - yr[0]) * ph).values
    text = [g + ("†" if f else "") for g, f in zip(d.index, d.possible_price_regulation)]
    r = st["marker"] / 2 + 2
    corner_box = (pw - len(corner) * st["label"] * 0.5, 0, pw, st["label"] * 1.6)
    pos = place_labels(px, py, text, pw, ph, [len(t) * st["label"] * 0.62 + 4 for t in text], r=r,
                       lh=st["label"] * 1.2)
    fig = go.Figure()
    for (dz, euro), sym in [((False, True), "circle"), ((False, False), "circle"),
                            ((True, True), "square"), ((True, False), "square")]:
        s = d[(d.druzhba_supplied.fillna(False).astype(bool) == dz) & (d.euro_area == euro)]
        if s.empty:
            continue
        fig.add_trace(go.Scatter(
            x=s[xcol], y=s[ycol], mode="markers",
            marker=dict(symbol=sym, size=st["marker"], color=INK if euro else "white", line=dict(width=1.8, color=INK)),
            hovertext=[f"{NAMES[g]}: x {xfmt.format(x)}, +€{y:.0f}/1000 l" for g, x, y in zip(s.index, s[xcol], s[ycol])],
            hoverinfo="text"))
    for t, g in zip(text, d.index):
        dx, dy, leader = pos[t]
        common = dict(x=d.at[g, xcol], y=d.at[g, ycol], text=t, font=dict(size=st["label"], color=INK),
                      bgcolor="rgba(255,255,255,0.85)", borderpad=1)
        if leader:
            fig.add_annotation(**common, showarrow=True, ax=dx, ay=-dy, arrowhead=0, arrowwidth=1.1,
                               arrowcolor=INK, standoff=st["marker"] / 2 + 2)
        else:
            fig.add_annotation(**common, showarrow=False, xshift=dx, yshift=dy)
    fig.add_annotation(x=xr[1], y=yr[1], xanchor="right", yanchor="top", showarrow=False, text=corner,
                       font=dict(size=st["label"], color=INK), bgcolor="white", bordercolor=MUTED, borderwidth=1,
                       borderpad=4, align="right")
    fig.update_xaxes(range=xr, title=dict(text=xtitle, standoff=6), showgrid=True, gridcolor=GRID,
                     zeroline=False, showline=True, linecolor=MUTED)
    fig.update_yaxes(range=yr, title=ytitle, showgrid=True, gridcolor=GRID, zeroline=False, showline=True,
                     linecolor=MUTED, tickprefix="€")
    layout(fig, title, subtitle, footer, st)
    return fig


def main() -> None:
    c = cfg()
    ver = c["version"]
    idx = pd.read_csv(RESULTS / "index.csv", index_col="geo")
    pc = pd.read_csv(RESULTS / "price_changes.csv", index_col="geo")
    sr = pd.read_csv(RESULTS / "exploratory/supply_routes.csv", index_col="geo")
    scr = pd.read_csv(RESULTS / "exploratory/price_regulation_screen.csv", index_col="geo")
    val = pd.read_csv(RESULTS / "validation.csv")
    pw = pd.read_csv(RESULTS / "exploratory/power.csv")
    d = idx.join(pc.drop(columns="version")).join(sr[["druzhba_supplied"]]).join(
        scr[["possible_price_regulation"]])
    d["druzhba_supplied"] = d.druzhba_supplied.map({True: True, False: False, "True": True, "False": False})
    excluded = list(d.index[d.administered_price])
    d = d[~d.administered_price]
    po = c["validation"]["primary_outcome"]
    mkt = "EU27 excl. administered prices"

    row = val[(val.family == "primary") & (val.role == "primary")].iloc[0]
    mde = float(pw.loc[pw.n == int(row.n), "min_detectable_abs_rho"].iloc[0]) if int(row.n) in set(pw.n) else row.min_detectable_abs_rho
    corner = (f"Spearman ρ = {row.value:.2f}, p = {row.p_raw:.2f}, n = {int(row.n)}<br>"
              f"min. detectable |ρ| ≈ {mde:.2f} (80% power, α = 0.05)")
    dz = ", ".join(d.index[d.druzhba_supplied.fillna(False).astype(bool)])
    sc, ps = c["supply_routes"], c["price_regulation_screen"]
    src = ("Sources: European Commission Weekly Oil Bulletin (pre-tax prices); Eurostat nrg_ti_oilm, nrg_stk_oilm,<br>"
           f"nrg_cb_oil (baseline 2025); author's calculations. Hormuz Exposure Index {ver}.")
    yr = [np.floor((d[po].min() - 30) / 50) * 50, np.ceil(d[po].max() / 50) * 50 + 30]

    def footer(short: bool) -> str:
        if short:
            return (f"Filled = euro area, hollow = non-euro (EUR prices incl. FX). Square = Druzhba-supplied ({dz}).<br>"
                    "† = possible price regulation (screening flag, unverified).<br>"
                    f"Excluded: {', '.join(excluded)} (administered price). Outcome switched from % to € after seeing "
                    "the v4 results (post-hoc).<br>" + src)
        return (f"Markers: filled = euro area, hollow = non-euro (EUR prices include FX moves);<br>square = Druzhba-supplied "
                f"(Russian share of 2025 crude imports ≥ {sc['druzhba_min_ru_share_crude']:.0%}: {dz}).<br>"
                f"† = possible price regulation: screening flag (≥ {ps['min_flat_weeks']} flat weeks or co-movement "
                f"r < {ps['min_comovement_corr']} in Mar–Jun 2026), not verified.<br>"
                f"Excluded: {', '.join(excluded)} (administered price, unchanged since 2020). € rise = mean weekly pre-tax "
                "diesel price<br>2 Mar–29 Jun 2026 minus price of 23 Feb 2026.<br>"
                "The outcome was switched from % to € rise after seeing the v4 results (post-hoc): % rises are "
                "confounded with the baseline price.<br>" + src)

    for name, st, short in [("chart_scatter_price_eur.png", FULL, False), ("chart_scatter_price_eur_note.png", NOTE, True)]:
        fig = scatter(d, "composite_weighted", po, [0, 100], yr, st,
                      "Pre-crisis Gulf exposure vs the 2026 diesel price rise (€)",
                      "EU member states. No detectable association at this sample size.",
                      footer(short), corner, "Pre-crisis composite exposure score (weighted, 0–100)",
                      "Pre-tax diesel rise, € per 1000 l (Mar–Jun 2026 avg vs 23 Feb)")
        fig.write_image(RESULTS / name, scale=st["scale"])

    rr = val[(val.predictor == "refining_ratio_diesel") & (val.outcome == po) & (val["sample"] == mkt)].iloc[0]
    xr = [0, np.ceil(d.refining_ratio_diesel.max() * 2) / 2 + 0.2]
    fig = scatter(d.dropna(subset=["refining_ratio_diesel"]), "refining_ratio_diesel", po, xr, yr, FULL,
                  "Exploratory: diesel refining ratio vs the 2026 diesel price rise (€)",
                  "Not pre-specified. Does not survive Holm correction. Association only.",
                  footer(False).replace("The outcome was switched", "Refining ratio = 2025 refinery output ÷ "
                                        "gross inland deliveries (diesel).<br>The outcome was switched"),
                  f"Spearman ρ = {-rr.value:.2f}, p = {rr.p_raw:.2f}, n = {int(rr.n)}<br>"
                  f"Holm-adjusted p = {rr.p_holm:.2f}",
                  "Diesel refining ratio, 2025 (refinery output ÷ gross inland deliveries)",
                  "Pre-tax diesel rise, € per 1000 l (Mar–Jun 2026 avg vs 23 Feb)", xfmt="{:.2f}")
    fig.write_image(RESULTS / "chart_refining_eur.png", scale=FULL["scale"])

    written = ["chart_scatter_price_eur.png", "chart_scatter_price_eur_note.png", "chart_refining_eur.png"]
    if c["outputs"].get("composite_rank_chart", False):
        from src.v4_charts import rank_chart
        rank_chart(idx, c).write_image(RESULTS / "chart_composite_rank.png", scale=2)
        written.append("chart_composite_rank.png")
    stale = ["chart_scatter_price.png"] + ([] if c["outputs"].get("composite_rank_chart", False)
                                           else ["chart_composite_rank.png"])
    for f in stale:   # v4 charts no longer in the default outputs; preserved in git tag v4.0
        if (RESULTS / f).exists():
            (RESULTS / f).unlink()
    print("Written: " + ", ".join(f"results/{w}" for w in written))


if __name__ == "__main__":
    main()
