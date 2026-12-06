"""Render a German results video comparing electoral systems for the Bundestag election 2025.

Reads the long Monte Carlo result table (draw, system, party, seats, total; draw == -1 is
the baseline that reproduces the official 2025 vote shares) and renders a 1920x1080 MP4
with matplotlib frames piped into ffmpeg:

    1. title card                      4. coalition heatmap (P(absolute majority))
    2. reference: current law          5. summary card
    3. per category: one segment per system (hemicycle morph + party bars with
       5-95 % Monte Carlo interval)

Usage:
    python scripts/make_video.py                       # full quality, 30 fps
    python scripts/make_video.py --fast                # 10 fps preview
    python scripts/make_video.py --input other.csv --out docs/video/x.mp4

Identical consecutive frames (holds) are rendered once and repeated, and unique frames are
rendered in parallel worker processes, so a full render takes a couple of minutes.
"""

from __future__ import annotations

import argparse
import multiprocessing as mp
import os
import subprocess
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import numpy as np
import pandas as pd
from matplotlib import colors as mcolors
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import PatchCollection
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

from mada.results import (
    COALITIONS,
    PARTY_ORDER,
    coalition_majorities,
    wide,
)
from mada.systems import systems_table
from mada.viz import (
    AXIS,
    FONT,
    GRID,
    SEAT_ORDER,
    SURFACE,
    TEXT,
    TEXT_2,
    TEXT_3,
    _hemicycle_layout,
    majority_threshold,
    party_color,
)

ROOT = Path(__file__).resolve().parents[1]
W, H, DPI = 1920, 1080, 100
FFMPEG = "/usr/bin/ffmpeg"

ACCENT = "#2b4c7e"  # neutral ink-blue for kicker lines / heatmap ramp end
GHOST = "#e9e9e9"
KEY_COALITIONS = ["Schwarz-Rot", "Schwarz-Grün", "Kenia", "CDU/CSU + AfD"]
CAVEAT = ("Modellannahme: Wählerpräferenzen wie 2025; strategisches Verhalten unter "
          "neuem Wahlrecht nicht modelliert.")
SCENARIO = ""  # optional scenario line on the title card (--scenario)

# Durations in seconds
T_TITLE, T_CAT, T_REF = 5.0, 2.4, 5.5
T_MORPH, T_HOLD = 0.9, 2.3
T_HEAT, T_SUM = 9.0, 10.0


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------


def de(v: float, d: int = 1, sign: bool = False) -> str:
    s = f"{v:+.{d}f}" if sign else f"{v:.{d}f}"
    s = s.replace(".", ",").replace("-", "−")
    if sign and abs(v) < 0.5 * 10 ** (-d):
        s = "±" + f"{0:.{d}f}".replace(".", ",")
    return s


def load(path: Path) -> dict:
    res = pd.read_csv(path)
    meta = systems_table()
    w = wide(res)
    draws = w.index.get_level_values("draw")
    base = w[draws == -1].droplevel("draw")
    mc = w[draws >= 0]
    n_draws = int(pd.Index(mc.index.get_level_values("draw")).nunique())
    order = [s for s in meta.system if s in base.index]
    meta = meta.set_index("system").loc[order]
    parties_all = [p for p in w.columns if p != "total"]
    if n_draws:
        q = mc.groupby(level="system")
        lo, hi = q.quantile(0.05).loc[order], q.quantile(0.95).loc[order]
        prob = coalition_majorities(mc).groupby(level="system").mean().loc[order]
    else:
        lo = hi = base.loc[order]
        prob = coalition_majorities(base).astype(float).loc[order]
    base = base.loc[order]
    shown = [p for p in parties_all if (base[p].max() > 0 or hi[p].max() > 0)]
    shown = [p for p in PARTY_ORDER if p in shown] + [p for p in shown if p not in PARTY_ORDER]
    xmax = float(max(base[shown].max().max(), hi[shown].max().max()))
    xmax = np.ceil(xmax * 1.02 / 50) * 50
    return dict(meta=meta, order=order, base=base, lo=lo, hi=hi, prob=prob,
                base_maj=coalition_majorities(base).loc[order], n=n_draws,
                parties=shown, xmax=xmax, cats=list(dict.fromkeys(meta.category)))


D: dict = {}  # filled in main / worker init


def _init(path):
    global D
    D = load(Path(path))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def ease(u: float) -> float:
    u = min(max(u, 0.0), 1.0)
    return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


def lerp(a, b, u):
    return a + (b - a) * u


def int_alloc(x: np.ndarray, total: int) -> np.ndarray:
    """Largest-remainder rounding of float seats to an integer total."""
    f = np.floor(x).astype(int)
    rem = int(total - f.sum())
    if rem > 0:
        f[np.argsort(-(x - f))[:rem]] += 1
    elif rem < 0:
        f[np.argsort(x - f)[: -rem]] -= 1
    return np.maximum(f, 0)


def new_fig():
    fig = Figure(figsize=(W / DPI, H / DPI), dpi=DPI, facecolor=SURFACE)
    FigureCanvasAgg(fig)
    return fig


def txt(fig, x, y, s, size=14, color=TEXT, weight="normal", ha="left", va="baseline", alpha=1.0,
        **kw):
    return fig.text(x, y, s, fontsize=size, color=color, fontweight=weight, ha=ha, va=va,
                    alpha=alpha, fontfamily=FONT, **kw)


def fade_overlay(fig, a):
    """White overlay with opacity ``a`` (0 = invisible)."""
    if a > 0.001:
        fig.patches.append(Rectangle((0, 0), 1, 1, transform=fig.transFigure, fc=SURFACE,
                                     ec="none", alpha=min(a, 1.0), zorder=1000))


def footer(fig, idx: int | None = None):
    n = len(D["order"])
    txt(fig, 0.035, 0.03, "Simulation mit dem Wählermodell „mada“ · Basis: Bundestagswahl 2025",
        size=11.5, color=TEXT_3)
    if idx is None:
        return
    # progress ticks: one per system, grouped by category
    x0, x1, y = 0.62, 0.965, 0.038
    xs = np.linspace(x0, x1, n)
    cats = D["meta"].category.tolist()
    for i, x in enumerate(xs):
        on = i == idx
        fig.patches.append(Rectangle((x - 0.0035, y - 0.004), 0.007, 0.008 if not on else 0.014,
                                     transform=fig.transFigure,
                                     fc=TEXT if on else (AXIS if i < idx else GRID), ec="none"))
        if i > 0 and cats[i] != cats[i - 1]:
            fig.lines.append(Line2D([x - (xs[1] - xs[0]) / 2] * 2,
                                                     [y - 0.008, y + 0.014],
                                                     transform=fig.transFigure, color=AXIS,
                                                     lw=1))
    txt(fig, x0 - 0.012, y - 0.004, f"{idx + 1} / {n}", size=12, color=TEXT_2, ha="right")


# ---------------------------------------------------------------------------
# Scenes
# ---------------------------------------------------------------------------


def scene_title(fig, a):
    n = D["n"]
    fig.patches.append(Rectangle((0.06, 0.585), 0.06, 0.008, transform=fig.transFigure,
                                 fc=ACCENT, ec="none"))
    txt(fig, 0.06, 0.62, "Gleiche Stimmen, andere Parlamente", size=58, weight="bold")
    txt(fig, 0.06, 0.50, f"{len(D['order'])} Wahlsysteme für die Bundestagswahl 2025",
        size=36, color=TEXT_2)
    sub = ("Ein Wählermodell, kalibriert auf das amtliche Ergebnis 2025, wird nach jedem "
           "Wahlsystem ausgezählt.")
    txt(fig, 0.06, 0.38, sub, size=19, color=TEXT_2)
    unc = (f"Unsicherheit: Monte-Carlo-Simulation mit {n} Ziehungen (zufällige Schocks "
           "bundesweit, je Land und je Wahlkreis)." if n else "Basisszenario ohne Monte-Carlo-Ziehungen.")
    txt(fig, 0.06, 0.335, unc, size=19, color=TEXT_2)
    if SCENARIO:
        txt(fig, 0.06, 0.275, SCENARIO, size=19, color=ACCENT, weight="semibold")
    # decorative row of party dots in seat order (current law)
    s = D["base"].loc["current"]
    parties = [p for p in SEAT_ORDER if s.get(p, 0) > 0] + \
        [p for p in s.index if p not in SEAT_ORDER and p != "total" and s[p] > 0]
    xs = 0.06
    for p in parties:
        wdt = 0.88 * s[p] / s["total"]
        fig.patches.append(Rectangle((xs, 0.20), wdt - 0.002, 0.02, transform=fig.transFigure,
                                     fc=party_color(p), ec="none"))
        xs += wdt
    txt(fig, 0.06, 0.17, "Sitzverteilung nach geltendem Recht (Basisszenario)", size=13,
        color=TEXT_3, va="top")
    footer(fig)
    fade_overlay(fig, 1 - a)


def scene_category(fig, ci, a):
    cat = D["cats"][ci]
    m = D["meta"]
    names = m.index[m.category == cat]
    txt(fig, 0.06, 0.70, f"Teil {ci + 1} von {len(D['cats'])}", size=20, color=TEXT_3)
    fig.patches.append(Rectangle((0.06, 0.655), 0.06, 0.008, transform=fig.transFigure,
                                 fc=ACCENT, ec="none"))
    txt(fig, 0.06, 0.55, cat, size=54, weight="bold")
    y = 0.46
    for s in names:
        txt(fig, 0.06, y, "·  " + m.loc[s, "name"], size=22, color=TEXT_2)
        y -= 0.05
    footer(fig, list(D["order"]).index(names[0]))
    fade_overlay(fig, 1 - a)


def seats_vec(sys_name, kind="base"):
    df = D[kind]
    return df.loc[sys_name, D["parties"]].to_numpy(float)


def draw_hemicycle(ax, s_prev, s_next, u, fill=1.0):
    """Hemicycle for seats interpolated between two systems (u in [0, 1])."""
    parties = D["parties"]
    x = lerp(s_prev, s_next, u)
    total = int(round(x.sum()))
    seats = int_alloc(x, total)
    order = [p for p in SEAT_ORDER if p in parties] + [p for p in parties if p not in SEAT_ORDER]
    idx = [parties.index(p) for p in order]
    pts, r = _hemicycle_layout(total)
    cols = np.repeat([party_color(order[k]) for k in range(len(order))], seats[idx])
    if fill < 1:
        cols = cols.copy()
        cols[int(round(fill * total)):] = GHOST
    ax.add_collection(PatchCollection([Circle((px, py), r) for px, py, _ in pts],
                                      facecolors=list(cols), edgecolors=SURFACE, linewidths=0.4))
    maj = majority_threshold(total)
    ax.plot([0, 0], [1.0 + r * 1.6, 1.065], color=TEXT_2, lw=1.4)
    ax.text(0, 1.08, f"Mehrheit ab {maj}", ha="center", va="bottom", fontsize=15, color=TEXT_2,
            fontfamily=FONT)
    ax.text(0, 0.10, f"{total}", ha="center", va="bottom", fontsize=54, fontweight="bold",
            color=TEXT, fontfamily=FONT)
    ax.text(0, 0.07, "Sitze", ha="center", va="top", fontsize=18, color=TEXT_2, fontfamily=FONT)
    ax.set_xlim(-1.05, 1.05)
    ax.set_ylim(-0.02, 1.16)
    ax.set_aspect("equal")
    ax.axis("off")
    return dict(zip(parties, seats)), total


def draw_bars(fig, rect, sp, sn, u, show_unc=1.0, ref=None):
    parties = D["parties"]
    b = lerp(seats_vec(sp), seats_vec(sn), u)
    lo = lerp(seats_vec(sp, "lo"), seats_vec(sn, "lo"), u)
    hi = lerp(seats_vec(sp, "hi"), seats_vec(sn, "hi"), u)
    tot = lerp(D["base"].loc[sp, "total"], D["base"].loc[sn, "total"], u)
    ref = seats_vec("current") / D["base"].loc["current", "total"] * 100
    ax = fig.add_axes(rect)
    n = len(parties)
    y = np.arange(n)[::-1]
    xmax = D["xmax"]
    ax.set_xlim(0, xmax)
    ax.set_ylim(-0.7, n - 0.3)
    for gx in np.arange(50, xmax + 1, 50):
        ax.axvline(gx, color=GRID, lw=1, zorder=0)
    ax.axvline(0, color=AXIS, lw=1.2, zorder=1)
    for i, p in enumerate(parties):
        c = party_color(p)
        ax.barh(y[i], b[i], height=0.62, color=c, edgecolor=SURFACE, lw=0, zorder=2)
        if D["n"] and show_unc > 0 and hi[i] > 0:
            yy = y[i]
            ax.plot([lo[i], hi[i]], [yy, yy], color=TEXT, lw=2.0, alpha=show_unc, zorder=3,
                    solid_capstyle="butt")
            for xv in (lo[i], hi[i]):
                ax.plot([xv, xv], [yy - 0.2, yy + 0.2], color=TEXT, lw=2.0, alpha=show_unc,
                        zorder=3)
            # white halo so the whisker reads on dark bars
            ax.plot([lo[i], hi[i]], [yy, yy], color=SURFACE, lw=4.5, alpha=0.8 * show_unc,
                    zorder=2.5)
    ax.set_yticks(y, parties, fontsize=17, color=TEXT, fontfamily=FONT)
    ax.tick_params(axis="y", length=0, pad=10)
    ax.tick_params(axis="x", length=0, labelsize=13, colors=TEXT_3, pad=6)
    for s in ("top", "right", "left", "bottom"):
        ax.spines[s].set_visible(False)
    # numeric columns, right of the plot
    # x positions in figure coordinates, converted to the axes' x-fraction
    fx = lambda f: (f - rect[0]) / rect[2]
    x_seats, x_share, x_delta = fx(0.868), fx(0.922), fx(0.968)
    hdr_y = n - 0.3 + 0.35
    kw = dict(transform=ax.get_yaxis_transform(), fontfamily=FONT, va="center")
    ax.text(x_seats, hdr_y, "Sitze", ha="right", fontsize=13, color=TEXT_3, **kw)
    ax.text(x_share, hdr_y, "Anteil", ha="right", fontsize=13, color=TEXT_3, **kw)
    ax.text(x_delta, hdr_y, "Δ Pp.", ha="right", fontsize=13, color=TEXT_3, **kw)
    for i, p in enumerate(parties):
        share = b[i] / tot * 100
        ax.text(x_seats, y[i], f"{int(round(b[i]))}", ha="right", fontsize=18,
                fontweight="semibold", color=TEXT, **kw)
        ax.text(x_share, y[i], de(share) + " %", ha="right", fontsize=16, color=TEXT_2, **kw)
        dlt = share - ref[i]
        ax.text(x_delta, y[i], de(dlt, sign=True), ha="right", fontsize=16,
                color=TEXT if abs(dlt) >= 0.95 else TEXT_3,
                fontweight="semibold" if abs(dlt) >= 0.95 else "normal", **kw)
    return ax


def coalition_table(fig, x, y, sn, seats, total):
    maj = majority_threshold(total)
    union = seats.get("CDU", 0) + seats.get("CSU", 0)
    txt(fig, x, y, "Koalition", size=13, color=TEXT_3)
    txt(fig, x + 0.17, y, "Sitze", size=13, color=TEXT_3, ha="right")
    txt(fig, x + 0.205, y, "Mehrheit?", size=13, color=TEXT_3)
    if D["n"]:
        txt(fig, x + 0.37, y, "in % der Ziehungen", size=13, color=TEXT_3, ha="right")
    for k, c in enumerate(KEY_COALITIONS):
        yy = y - 0.04 * (k + 1)
        s = sum(union if m == "CDU/CSU" else seats.get(m, 0) for m in COALITIONS[c])
        ok = s >= maj
        txt(fig, x, yy, c, size=16, color=TEXT)
        txt(fig, x + 0.17, yy, f"{s}", size=16, color=TEXT, ha="right", weight="semibold")
        txt(fig, x + 0.205, yy, ("✓ ja" if ok else "✗ nein"), size=16,
            color=TEXT if ok else TEXT_3, weight="semibold" if ok else "normal")
        if D["n"]:
            p = D["prob"].loc[sn, c] * 100
            txt(fig, x + 0.37, yy, f"{p:.0f} %", size=16, color=TEXT_2, ha="right")


def scene_system(fig, sp, sn, u, ta, fill=1.0, ref=False):
    m = D["meta"]
    idx = list(D["order"]).index(sn)
    cat = m.loc[sn, "category"]
    kicker = "Referenz · geltendes Recht" if ref else cat
    txt(fig, 0.035, 0.925, kicker.upper(), size=15, color=ACCENT, weight="semibold")
    txt(fig, 0.035, 0.855, m.loc[sn, "name"], size=40, weight="bold", alpha=ta)
    txt(fig, 0.035, 0.81, m.loc[sn, "description"], size=19, color=TEXT_2, alpha=ta)
    fig.lines.append(Line2D([0.035, 0.965], [0.78, 0.78],
                                             transform=fig.transFigure, color=GRID, lw=1.2))
    ax = fig.add_axes([0.02, 0.315, 0.47, 0.44])
    seats, total = draw_hemicycle(ax, seats_vec(sp), seats_vec(sn), u, fill=fill)
    coalition_table(fig, 0.06, 0.262, sn, seats, total)
    draw_bars(fig, [0.585, 0.15, 0.235, 0.56], sp, sn, u)
    leg = ("Balken: Basisszenario (amtliche Stimmanteile)  ·  Linie: 90 %-Intervall "
           f"aus {D['n']} Monte-Carlo-Ziehungen") if D["n"] else "Balken: Basisszenario"
    txt(fig, 0.52, 0.745, leg, size=12.5, color=TEXT_3)
    txt(fig, 0.968, 0.095, "Δ Pp.: Sitzanteil ggü. geltendem Recht, in Prozentpunkten", size=12.5,
        color=TEXT_3, ha="right")
    footer(fig, idx)


def scene_heatmap(fig, reveal, a):
    prob, m = D["prob"], D["meta"]
    cols = [c for c in COALITIONS if c in prob.columns]
    rows = D["order"]
    P = prob.loc[rows, cols].to_numpy() * 100
    B = D["base_maj"].loc[rows, cols].to_numpy()
    txt(fig, 0.035, 0.935, "Wer hätte eine Mehrheit?", size=36, weight="bold")
    sub = (f"Anteil der {D['n']} Monte-Carlo-Ziehungen mit absoluter Mehrheit der Sitze "
           "(mehr als die Hälfte)" if D["n"] else "Absolute Mehrheit im Basisszenario")
    txt(fig, 0.035, 0.895, sub + "  ·  ● = Mehrheit im Basisszenario", size=16, color=TEXT_2)
    ax = fig.add_axes([0.28, 0.04, 0.685, 0.73])
    cmap = mcolors.LinearSegmentedColormap.from_list("seq", ["#f3f5f8", "#9fb3cf", ACCENT,
                                                             "#14284a"])
    nr, nc = P.shape
    shown = int(np.ceil(reveal * nr))
    for i in range(nr):
        for j in range(nc):
            v = P[i, j]
            if i >= shown:
                fc = "#fafafa"
            else:
                fc = cmap(v / 100)
            ax.add_patch(Rectangle((j + 0.03, i + 0.05), 0.94, 0.9, fc=fc, ec="none"))
            if i < shown:
                lum = np.dot(mcolors.to_rgb(fc), [0.299, 0.587, 0.114])
                tc = SURFACE if lum < 0.55 else TEXT
                label = "–" if v < 0.5 else ("100" if v > 99.5 else f"{v:.0f}")
                ax.text(j + 0.5, i + 0.52, label, ha="center", va="center", fontsize=14.5,
                        color=tc if v >= 0.5 else TEXT_3, fontfamily=FONT,
                        fontweight="semibold" if v >= 50 else "normal")
                if B[i, j]:
                    ax.plot(j + 0.87, i + 0.25, "o", ms=6, color=tc, mec="none")
    ax.set_xlim(0, nc)
    ax.set_ylim(nr, 0)
    ax.axis("off")
    # column headers (two lines where needed)
    for j, c in enumerate(cols):
        lab = c.replace(" + ", " +\n").replace(" allein", "\nallein")
        lab = {"Schwarz-Grün": "Schwarz-\nGrün", "Deutschland": "Deutsch-\nland",
               "Grün-Rot-Rot": "Grün-\nRot-Rot", "Schwarz-Rot": "Schwarz-\nRot"}.get(c, lab)
        ax.text(j + 0.5, -0.25, lab, ha="center", va="bottom", fontsize=13, color=TEXT,
                fontfamily=FONT, linespacing=1.05)
    # row labels, category separators
    cats = m.loc[rows, "category"].tolist()
    for i, s in enumerate(rows):
        ax.text(-0.15, i + 0.52, m.loc[s, "name"], ha="right", va="center", fontsize=13.5,
                color=TEXT if i < shown else TEXT_3, fontfamily=FONT)
        if i > 0 and cats[i] != cats[i - 1]:
            ax.plot([-5.5, nc], [i, i], color=AXIS, lw=1.2, clip_on=False)
    ax.text(nc, nr + 0.55, "Werte in %", ha="right", va="center", fontsize=12, color=TEXT_3,
            fontfamily=FONT)
    fade_overlay(fig, 1 - a)


def summary_facts():
    base = D["base"]
    rows = D["order"]
    bm = D["base_maj"]["Schwarz-Rot"]
    pr = D["prob"]["Schwarz-Rot"]
    sure = [s for s in rows if pr[s] >= 0.9]
    never = [s for s in rows if pr[s] <= 0.1]
    # seat shares with CDU/CSU merged
    sh = base[D["parties"]].copy()
    sh["CDU/CSU"] = sh.get("CDU", 0) + sh.get("CSU", 0)
    sh = sh.drop(columns=[c for c in ("CDU", "CSU") if c in sh.columns])
    sh = sh.div(base["total"], axis=0) * 100
    d = (sh - sh.loc["current"]).drop(index="current")
    # biggest gain / loss per party, then the top three parties each
    gmax, gsys = d.max(), d.idxmax()
    lmin, lsys = d.min(), d.idxmin()
    win = [(p, gsys[p], gmax[p]) for p in gmax.sort_values(ascending=False).index[:3]
           if gmax[p] > 0.05]
    lose = [(p, lsys[p], lmin[p]) for p in lmin.sort_values().index[:3] if lmin[p] < -0.05]
    # parties without seats under current law that enter elsewhere
    newcomers = [(p, int((base[p] > 0).sum())) for p in D["parties"]
                 if base.loc["current", p] == 0 and (base[p] > 0).any() and p != "Sonstige"]
    return dict(n_sr=int(bm.sum()), sure=sure, never=never, win=win, lose=lose,
                newcomers=newcomers)


def scene_summary(fig, a):
    f = summary_facts()
    m = D["meta"]
    nsys = len(D["order"])
    txt(fig, 0.06, 0.88, "Das Wichtigste", size=44, weight="bold")
    fig.patches.append(Rectangle((0.06, 0.855), 0.06, 0.008, transform=fig.transFigure,
                                 fc=ACCENT, ec="none"))
    y = 0.77
    txt(fig, 0.06, y, f"Schwarz-Rot hat im Basisszenario in {f['n_sr']} von {nsys} Systemen "
        "eine absolute Mehrheit.", size=24)
    if D["n"]:
        y -= 0.05
        txt(fig, 0.06, y, f"Über die Monte-Carlo-Ziehungen: sicher (≥ 90 %) in {len(f['sure'])}, "
            f"praktisch ausgeschlossen (≤ 10 %) in {len(f['never'])} Systemen.",
            size=19, color=TEXT_2)
    if f["newcomers"]:
        y -= 0.045
        parts = ", ".join(f"{p} in {k}" for p, k in f["newcomers"])
        txt(fig, 0.06, y, f"Nach geltendem Recht ohne Sitze, anderswo im Parlament: {parts} "
            f"von {nsys} Systemen.", size=19, color=TEXT_2)
    y = 0.57
    colx = [0.06, 0.52]
    for k, (title, ser) in enumerate((("Größter Gewinn je Partei", f["win"]),
                                      ("Größter Verlust je Partei", f["lose"]))):
        x = colx[k]
        txt(fig, x, y, title, size=22, weight="semibold")
        txt(fig, x, y - 0.035, "Sitzanteil ggü. geltendem Recht in Prozentpunkten, "
            "Basisszenario", size=14, color=TEXT_3)
        for i, (party, sysn, v) in enumerate(ser):
            yy = y - 0.11 - 0.075 * i
            fig.patches.append(FancyBboxPatch((x, yy - 0.006), 0.010, 0.03,
                                              boxstyle="round,pad=0,rounding_size=0.003",
                                              transform=fig.transFigure,
                                              fc=party_color(party), ec="none"))
            txt(fig, x + 0.02, yy, party, size=22, weight="semibold")
            txt(fig, x + 0.205, yy, de(v, sign=True) + " Pp.", size=22, ha="right",
                weight="semibold")
            txt(fig, x + 0.22, yy, m.loc[sysn, "name"], size=17, color=TEXT_2)
    fig.lines.append(Line2D([0.06, 0.94], [0.15, 0.15], transform=fig.transFigure,
                            color=GRID, lw=1.2))
    txt(fig, 0.06, 0.105, CAVEAT, size=17, color=TEXT_2, style="italic")
    footer(fig)
    fade_overlay(fig, 1 - a)


# ---------------------------------------------------------------------------
# Timeline
# ---------------------------------------------------------------------------


def q(x, k=3):
    return round(float(x), k)


def build_timeline(fps: int) -> list[tuple]:
    """One hashable spec per frame; equal consecutive specs render identically."""
    specs: list[tuple] = []

    def frames(sec):
        return max(1, int(round(sec * fps)))

    def fades(nf, fade_in=0.6, fade_out=0.0):
        out = []
        for k in range(nf):
            t = k / fps
            a = min(1.0, t / fade_in) if fade_in else 1.0
            if fade_out:
                a = min(a, (nf - 1 - k) / fps / fade_out)
            out.append(q(ease(a), 2))
        return out

    for a in fades(frames(T_TITLE), 0.8, 0.4):
        specs.append(("title", a))
    order, meta = D["order"], D["meta"]
    prev = None
    for ci, cat in enumerate(D["cats"]):
        for a in fades(frames(T_CAT), 0.4, 0.3):
            specs.append(("cat", ci, a))
        for s in [s for s in order if meta.loc[s, "category"] == cat]:
            if prev is None:  # reference: seats fill in from the left
                nf = frames(T_REF)
                for k in range(nf):
                    fill = ease(k / (1.4 * fps))
                    specs.append(("sys", s, s, 1.0, 1.0, q(fill, 3), True))
            else:
                nm, nh = frames(T_MORPH), frames(T_HOLD)
                for k in range(nm + nh):
                    u = ease(k / nm)
                    ta = q(min(1.0, k / (0.35 * fps)), 2)
                    specs.append(("sys", prev, s, q(u, 3), ta, 1.0, False))
            prev = s
    nf = frames(T_HEAT)
    for k, a in enumerate(fades(nf, 0.5, 0.0)):
        specs.append(("heat", q(min(1.0, k / (2.5 * fps)), 3), a))
    for a in fades(frames(T_SUM), 0.5, 0.8):
        specs.append(("sum", a))
    return specs


def render(spec) -> bytes:
    fig = new_fig()
    kind = spec[0]
    if kind == "title":
        scene_title(fig, spec[1])
    elif kind == "cat":
        scene_category(fig, spec[1], spec[2])
    elif kind == "sys":
        _, sp, sn, u, ta, fill, ref = spec
        scene_system(fig, sp, sn, u, ta, fill, ref)
    elif kind == "heat":
        scene_heatmap(fig, spec[1], spec[2])
    elif kind == "sum":
        scene_summary(fig, spec[1])
    fig.canvas.draw()
    return bytes(fig.canvas.buffer_rgba())


def save_png(spec, path: Path):
    import matplotlib.image as mimg

    arr = np.frombuffer(render(spec), np.uint8).reshape(H, W, 4)
    mimg.imsave(path, arr)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--input", default=str(ROOT / "data/processed/systems_2025.csv"))
    ap.add_argument("--out", default=str(ROOT / "docs/video/wahlsysteme_2025.mp4"))
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--fast", action="store_true", help="10 fps preview, faster encode")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2)))
    ap.add_argument("--no-stills", action="store_true")
    ap.add_argument("--scenario", default="", help="scenario line on the title card")
    ap.add_argument("--caveat", default=None, help="replace the caveat line of the summary card")
    args = ap.parse_args(argv)
    global SCENARIO, CAVEAT
    SCENARIO = args.scenario
    if args.caveat:
        CAVEAT = args.caveat
    fps = 10 if args.fast else args.fps
    t0 = time.time()
    _init(args.input)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    specs = build_timeline(fps)
    # unique consecutive runs
    runs: list[list] = []
    for s in specs:
        if runs and runs[-1][0] == s:
            runs[-1][1] += 1
        else:
            runs.append([s, 1])
    print(f"{len(D['order'])} Systeme, {D['n']} Ziehungen · {len(specs)} Frames "
          f"({len(specs) / fps:.1f} s @ {fps} fps), {len(runs)} eindeutig", flush=True)
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba",
           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-c:v", "libx264",
           "-preset", "veryfast" if args.fast else "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    ctx = mp.get_context("fork")
    done = 0
    with ctx.Pool(args.workers, initializer=_init, initargs=(args.input,)) as pool:
        for (spec, cnt), buf in zip(runs, pool.imap(render, [r[0] for r in runs], chunksize=4)):
            for _ in range(cnt):
                ff.stdin.write(buf)
            done += 1
            if done % 100 == 0:
                print(f"  {done}/{len(runs)} ({time.time() - t0:.0f} s)", flush=True)
    ff.stdin.close()
    if ff.wait() != 0:
        sys.exit("ffmpeg failed")
    print(f"Video: {out} ({time.time() - t0:.0f} s)")
    if not args.no_stills:
        stills = {
            "title": ("title", 1.0),
            "referenz": ("sys", "current", "current", 1.0, 1.0, 1.0, True),
            "fptp": ("sys", "t0" if "t0" in D["order"] else "current", "fptp", 1.0, 1.0, 1.0,
                     False),
            "koalitionen": ("heat", 1.0, 1.0),
            "fazit": ("sum", 1.0),
        }
        for name, spec in stills.items():
            if spec[0] == "sys" and spec[2] not in D["order"]:
                continue
            p = out.parent / f"{out.stem}_{name}.png"
            save_png(spec, p)
            print(f"Standbild: {p}")
    print(f"Fertig in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
