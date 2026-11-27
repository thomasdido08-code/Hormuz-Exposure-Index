# Verbatim copy of 04_charts.py at tag v4.0; used only for the optional composite rank chart.
"""Step 4: two publication charts (PNG, greyscale, print-safe) from results/*.csv.

  results/chart_composite_rank.png    composite exposure by member state, ranked
  results/chart_scatter_price.png     composite exposure vs pre-tax diesel price rise
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from .common import RESULTS, cfg

if "BROWSER_PATH" not in os.environ and Path("/opt/pw-browsers/chromium").exists():
    os.environ["BROWSER_PATH"] = "/opt/pw-browsers/chromium"

INK, MUTED, GRID, BAR = "#1a1a1a", "#6b6b6b", "#e3e3e3", "#4a4a4a"
FONT = dict(family="Helvetica, Arial, sans-serif", size=14, color=INK)
NAMES = {"BE": "Belgium", "BG": "Bulgaria", "CZ": "Czechia", "DK": "Denmark", "DE": "Germany",
         "EE": "Estonia", "IE": "Ireland", "EL": "Greece", "ES": "Spain", "FR": "France", "HR": "Croatia",
         "IT": "Italy", "CY": "Cyprus", "LV": "Latvia", "LT": "Lithuania", "LU": "Luxembourg",
         "HU": "Hungary", "MT": "Malta", "NL": "Netherlands", "AT": "Austria", "PL": "Poland",
         "PT": "Portugal", "RO": "Romania", "SI": "Slovenia", "SK": "Slovakia", "FI": "Finland", "SE": "Sweden"}
SRC_INDEX = ("Source: Eurostat nrg_ti_oilm, nrg_stk_oilm, nrg_cb_oil (baseline 2025); author's calculations. "
             "Hormuz Exposure Index v4.")
SRC_PRICE = "Source: European Commission, Weekly Oil Bulletin (prices without taxes); author's calculations."


def layout(fig, title, subtitle, footer, w, h, m):
    fig.update_layout(template="plotly_white", font=FONT, width=w, height=h, margin=m, showlegend=False,
                      paper_bgcolor="white", plot_bgcolor="white",
                      title=dict(text=f"<b>{title}</b><br><span style='font-size:13px;color:{MUTED}'>{subtitle}</span>",
                                 x=0, xanchor="left", xref="paper", y=0.98, yref="container", yanchor="top",
                                 font=dict(size=18)))
    fig.add_annotation(text=footer, xref="paper", yref="paper", x=0, y=0, yshift=-m["b"] + 10, xanchor="left",
                       yanchor="bottom", showarrow=False, align="left", font=dict(size=11.5, color=MUTED))


def rank_chart(idx: pd.DataFrame, c: dict) -> go.Figure:
    d = idx.sort_values("composite_weighted")
    names = [f"{NAMES[g]} ({g})" for g in d.index]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=d.composite_weighted, y=names, orientation="h", width=0.7,
                         marker=dict(color=BAR, line=dict(width=0)),
                         hovertext=[f"{n}: weighted {a:.1f} (rank {int(r)}), equal {b:.1f} (rank {int(q)})"
                                    for n, a, r, b, q in zip(names, d.composite_weighted, d.rank_composite_weighted,
                                                             d.composite_equal, d.rank_composite_equal)],
                         hoverinfo="text"))
    fig.add_trace(go.Scatter(x=d.composite_equal, y=names, mode="markers",
                             marker=dict(symbol="diamond-open", size=10, color=INK, line=dict(width=1.6)),
                             hoverinfo="skip"))
    for n, a, b in zip(names, d.composite_weighted, d.composite_equal):
        fig.add_annotation(x=1.0, xref="paper", y=n, text=f"{a:.0f} / {b:.0f}", xanchor="left", xshift=8,
                           showarrow=False, font=dict(size=12, color=INK))
    fig.add_annotation(x=1.0, xref="paper", y=1.0, yref="paper", text="<b>wtd / eq</b>", xanchor="left",
                       xshift=8, yanchor="bottom", showarrow=False, font=dict(size=11.5, color=MUTED))
    fig.update_xaxes(range=[0, 100], showgrid=True, gridcolor=GRID, tickvals=[0, 25, 50, 75, 100],
                     title="Composite exposure score (0–100, higher = more exposed)")
    fig.update_yaxes(showgrid=False, ticks="", tickfont=dict(size=13))
    w = c["composite"]["components"]
    items = [f"{k.replace('_', ' ')} {v['weight']:.2f}" for k, v in w.items()]
    wtxt = ", ".join(items[:4]) + ",<br>" + ", ".join(items[4:])
    layout(fig, "Pre-crisis exposure to Gulf oil supply, EU27 (baseline 2025)",
           "Bars: weighted composite. ◇ = equal-weight composite. Components ranked across member states (percentile).",
           f"Weights: {wtxt}.<br>Gulf = SA, IQ, KW, AE, QA, BH, OM, IR (Oman flagged). Draw rate = Gulf imports per day ÷ "
           f"emergency stocks.<br>Refining ratio = refinery output ÷ gross inland deliveries (reversed: less refining = more exposed).<br>"
           f"Flags (partial months, confidential data, BG crude partners unknown) in results/index.csv.<br>{SRC_INDEX}",
           900, 1040, dict(l=170, r=95, t=95, b=175))
    return fig


def place_labels(px, py, codes, w, h, r=8, lw=22, lh=15):
    dirs = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
    pts, boxes, out = list(zip(px, py)), [], {}
    ov = lambda a, b: not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])
    crowd = [sum(abs(x - px[i]) < 4 * r and abs(y - py[i]) < 3 * r for x, y in pts) for i in range(len(pts))]
    for i in sorted(range(len(pts)), key=lambda i: -crowd[i]):
        best = None
        for k, dist in enumerate([1.0, 2.4, 3.8]):
            for j, (ux, uy) in enumerate(dirs):
                dx = ux * (r + 3 + lw / 2) * dist * (0.8 if uy else 1)
                dy = uy * (r + 2 + lh / 2) * dist * (0.9 if ux else 1)
                b = (px[i] + dx - lw / 2, py[i] + dy - lh / 2, px[i] + dx + lw / 2, py[i] + dy + lh / 2)
                cost = 10 * sum(ov(b, o) for o in boxes) + 10 * sum(ov(b, (x - r, y - r, x + r, y + r)) for x, y in pts)
                cost += 50 * (b[0] < 0 or b[2] > w or b[1] < 0 or b[3] > h) + k * 1.5 + j * 0.01
                if best is None or cost < best[0]:
                    best = (cost, dx, dy, k > 0, b)
        boxes.append(best[4])
        out[codes[i]] = best[1:4]
    return out


def scatter_chart(idx: pd.DataFrame, pc: pd.DataFrame, val: pd.DataFrame) -> go.Figure:
    d = idx.join(pc)
    excluded = list(d.index[d.administered_price])
    d = d[~d.administered_price]
    row = val[(val.predictor == "composite_weighted") & (val.outcome == "rise_avg_pct")
              & (val["sample"] == "EU27 excl. administered prices")].iloc[0]
    W, H, M = 900, 680, dict(l=80, r=30, t=95, b=125)
    xr = [0, 100]
    yr = [np.floor(d.rise_avg_pct.min() / 5) * 5 - 2, np.ceil(d.rise_avg_pct.max() / 5) * 5 + 2]
    pw, ph = W - M["l"] - M["r"], H - M["t"] - M["b"]
    px = (d.composite_weighted - xr[0]) / (xr[1] - xr[0]) * pw
    py = (d.rise_avg_pct - yr[0]) / (yr[1] - yr[0]) * ph
    pos = place_labels(px.values, py.values, list(d.index), pw, ph)
    fig = go.Figure()
    euro = d.euro_area
    for mask, color in [(euro, INK), (~euro, "white")]:
        s = d[mask]
        fig.add_trace(go.Scatter(x=s.composite_weighted, y=s.rise_avg_pct, mode="markers",
                                 marker=dict(size=11, color=color, line=dict(width=1.8, color=INK)),
                                 hovertext=[f"{NAMES[g]}: exposure {x:.1f}, diesel +{y:.1f}% (avg Mar–Jun), "
                                            f"peak +{p:.1f}%" for g, x, y, p in
                                            zip(s.index, s.composite_weighted, s.rise_avg_pct, s.rise_peak_pct)],
                                 hoverinfo="text"))
    for g, (dx, dy, leader) in pos.items():
        common = dict(x=d.at[g, "composite_weighted"], y=d.at[g, "rise_avg_pct"], text=g,
                      font=dict(size=12.5, color=INK), bgcolor="rgba(255,255,255,0.85)", borderpad=1)
        if leader:
            fig.add_annotation(**common, showarrow=True, ax=dx, ay=-dy, arrowhead=0, arrowwidth=0.8,
                               arrowcolor=MUTED, standoff=7)
        else:
            fig.add_annotation(**common, showarrow=False, xshift=dx, yshift=dy)
    fig.add_annotation(x=xr[1], y=yr[0], xanchor="right", yanchor="bottom", showarrow=False,
                       text=f"Spearman ρ = {row.spearman_rho:.2f}, p = {row.p_value:.2f}, n = {int(row.n)}",
                       font=dict(size=13, color=INK), bgcolor="white")
    fig.update_xaxes(range=xr, title="Pre-crisis composite exposure score (weighted, 0–100)",
                     showgrid=True, gridcolor=GRID, zeroline=False, showline=True, linecolor=MUTED)
    fig.update_yaxes(range=yr, title="Pre-tax diesel price rise, Mar–Jun 2026 average vs 23 Feb 2026 (%)",
                     showgrid=True, gridcolor=GRID, zeroline=False, showline=True, linecolor=MUTED, ticksuffix="%")
    layout(fig, "Did pre-crisis Gulf exposure predict the 2026 diesel price shock?",
           "EU member states; each point = one member state. Filled = euro area, hollow = non-euro (EUR prices include FX moves).",
           f"Excluded: {', '.join(excluded)} (administered price, unchanged since 2020). Price rise = mean of weekly pre-tax "
           "diesel prices 2 Mar–29 Jun 2026 ÷ price of 23 Feb 2026 − 1.<br>"
           "Descriptive association only; not significant. See results/validation.csv for all tests.<br>"
           f"{SRC_PRICE}<br>{SRC_INDEX}", W, H, M)
    return fig


def main() -> None:
    c = cfg()
    idx = pd.read_csv(RESULTS / "index.csv", index_col="geo")
    pc = pd.read_csv(RESULTS / "price_changes.csv", index_col="geo")
    val = pd.read_csv(RESULTS / "validation.csv")
    rank_chart(idx, c).write_image(RESULTS / "chart_composite_rank.png", scale=2)
    scatter_chart(idx, pc, val).write_image(RESULTS / "chart_scatter_price.png", scale=2)
    print("Written results/chart_composite_rank.png, results/chart_scatter_price.png")


if __name__ == "__main__":
    main()
