"""Election-night style charts for Bundestag results and simulations.

Every public ``plot_*`` function takes plain inputs (dicts or pandas Series
keyed by party name, DataFrames for constituencies), draws into an optional
``ax`` and returns the matplotlib :class:`~matplotlib.figure.Figure`. That way
simulated results can be plugged in exactly like official ones.

Style: white surface, recessive hairline grid, text in neutral inks (never in
the party colour), conventional party colours for the marks, 2 px surface gaps
between touching marks, direct value labels as secondary encoding (the
conventional party palette is not colour-vision-deficiency safe on its own,
e.g. SPD red vs. Grüne green).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from itertools import combinations
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import colors as mcolors
from matplotlib.collections import LineCollection, PatchCollection
from matplotlib.figure import Figure
from matplotlib.patches import Circle, PathPatch, Polygon
from matplotlib.path import Path as MPath

__all__ = [
    "PARTY_COLORS",
    "SEAT_ORDER",
    "NAMED_COALITIONS",
    "BLOCS",
    "party_color",
    "majority_threshold",
    "enumerate_coalitions",
    "build_coalitions",
    "plot_vote_shares",
    "plot_gains_losses",
    "plot_seats_hemicycle",
    "plot_coalitions",
    "plot_constituency_winners",
    "election_night_dashboard",
]

# ---------------------------------------------------------------------------
# Tokens
# ---------------------------------------------------------------------------

PARTY_COLORS: dict[str, str] = {
    "CDU": "#1b1b1b",
    "CSU": "#2b5fa6",
    "CDU/CSU": "#1b1b1b",
    "SPD": "#e3000f",
    "Grüne": "#3a9a2a",
    "FDP": "#f5c400",
    "AfD": "#3ba7e0",
    "Linke": "#c4146f",
    "BSW": "#6f2c91",
    "SSW": "#13306b",
    "FW": "#f08a00",
    "Volt": "#502379",
    "Tierschutzpartei": "#00838f",
    "Die PARTEI": "#8b1c1c",
    "Sonstige": "#a6a6a6",
}
FALLBACK_COLOR = "#a6a6a6"

SURFACE = "#ffffff"
TEXT = "#191919"
TEXT_2 = "#5f5f5f"
TEXT_3 = "#8c8c8c"
GRID = "#e4e4e4"
AXIS = "#c8c8c8"
GAIN = "#2f8f5b"  # used only with color_mode="sign"
LOSS = "#c8463d"



def _pick_font() -> list[str]:
    from matplotlib import font_manager

    names = {f.name for f in font_manager.fontManager.ttflist}
    return ["Inter"] if "Inter" in names else ["DejaVu Sans"]


FONT = _pick_font()

#: Default left-to-right seating order in the hemicycle.
SEAT_ORDER: list[str] = ["Linke", "BSW", "SPD", "Grüne", "SSW", "FDP", "FW", "CDU", "CSU", "AfD"]

#: Party blocs that act as one unit in coalition arithmetic.
BLOCS: dict[str, tuple[str, ...]] = {"CDU/CSU": ("CDU", "CSU")}

#: Named coalitions in display form; members may be blocs.
NAMED_COALITIONS: dict[str, tuple[str, ...]] = {
    "Schwarz-Rot": ("CDU/CSU", "SPD"),
    "Schwarz-Grün": ("CDU/CSU", "Grüne"),
    "CDU/CSU + AfD": ("CDU/CSU", "AfD"),
    "Grün-Rot-Rot": ("SPD", "Grüne", "Linke"),
    "Kenia": ("CDU/CSU", "SPD", "Grüne"),
    "Deutschland": ("CDU/CSU", "SPD", "FDP"),
    "Ampel": ("SPD", "Grüne", "FDP"),
    "Jamaika": ("CDU/CSU", "Grüne", "FDP"),
}

_LABEL_BOX = dict(boxstyle="square,pad=0.12", fc=SURFACE, ec="none")

_RC = {
    "font.family": FONT,
    "font.size": 10,
    "text.color": TEXT,
    "axes.edgecolor": AXIS,
    "axes.labelcolor": TEXT_2,
    "xtick.color": TEXT_2,
    "ytick.color": TEXT_2,
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE,
    "hatch.linewidth": 0.8,
}


def party_color(party: str, colors: Mapping[str, str] | None = None) -> str:
    """Colour for a party (custom mapping first, then :data:`PARTY_COLORS`)."""
    if colors and party in colors:
        return colors[party]
    return PARTY_COLORS.get(party, FALLBACK_COLOR)


def _ink_on(color: str) -> str:
    """White or near-black text for a label sitting on a ``color`` fill."""
    r, g, b = mcolors.to_rgb(color)
    lum = 0.2126 * r**2.2 + 0.7152 * g**2.2 + 0.0722 * b**2.2
    return TEXT if lum > 0.36 else "#ffffff"


def _tint(color: str, amount: float) -> tuple[float, float, float]:
    """Mix ``color`` towards white; amount=1 keeps colour, 0 gives white."""
    c = np.array(mcolors.to_rgb(color))
    return tuple(1 - amount * (1 - c))


def _fmt(v: float, decimals: int = 1, sign: bool = False, decimal: str = ",") -> str:
    s = f"{abs(v):.{decimals}f}".replace(".", decimal)
    if sign:
        if round(v, decimals) > 0:
            return "+" + s
        if round(v, decimals) < 0:
            return "−" + s
        return "±0" if decimals == 0 else "±" + s
    return ("−" + s) if v < 0 else s


def _as_series(x: Mapping[str, float] | pd.Series | None) -> pd.Series | None:
    if x is None:
        return None
    s = pd.Series(x, dtype=float) if not isinstance(x, pd.Series) else x.astype(float)
    return s


def _order_parties(s: pd.Series, other: str = "Sonstige") -> list[str]:
    main = s.drop(other, errors="ignore").sort_values(ascending=False).index.tolist()
    return main + ([other] if other in s.index else [])


def _new_ax(figsize, ax=None):
    if ax is not None:
        return ax.figure, ax
    with plt.rc_context(_RC):
        fig, ax = plt.subplots(figsize=figsize, layout="constrained")
    return fig, ax


def _style_ax(ax, grid_axis: str | None = "y"):
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.spines["bottom"].set_linewidth(0.8)
    ax.tick_params(length=0, labelsize=9, colors=TEXT_2, pad=6)
    if grid_axis:
        ax.grid(axis=grid_axis, color=GRID, linewidth=0.8, linestyle="-")
        ax.set_axisbelow(True)


def _titles(ax, title: str | None, subtitle: str | None):
    if subtitle:
        ax.annotate(
            subtitle,
            xy=(0, 1),
            xycoords="axes fraction",
            xytext=(0, 10),
            textcoords="offset points",
            ha="left",
            va="bottom",
            fontsize=9.5,
            color=TEXT_2,
            fontfamily=FONT,
        )
    if title:
        ax.set_title(
            title,
            loc="left",
            fontsize=13,
            fontweight="semibold",
            color=TEXT,
            pad=30 if subtitle else 10,
            fontfamily=FONT,
        )


def _source(fig, source: str | None):
    if source:
        fig.supxlabel(source, x=0.995, ha="right", fontsize=7.5, color=TEXT_3, fontfamily=FONT)


def _px_to_data(ax, px: float) -> tuple[float, float]:
    """Convert a length in display pixels to (dx, dy) in data units."""
    inv = ax.transData.inverted()
    (x0, y0), (x1, y1) = inv.transform([(0, 0), (px, px)])
    return abs(x1 - x0), abs(y1 - y0)


_K = 0.5523  # cubic Bezier circle approximation


def _round_rect_path(x0, x1, y0, y1, rx, ry, corners=(True, True, True, True)) -> MPath:
    """Rectangle path with elliptical corners (rx, ry in data units).

    ``corners`` = (bottom-left, bottom-right, top-right, top-left).
    """
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    rx = min(rx, (x1 - x0) / 2)
    ry = min(ry, (y1 - y0) / 2)
    bl, br, tr, tl = corners
    v, c = [], []

    def move(p):
        v.append(p)
        c.append(MPath.MOVETO)

    def line(p):
        v.append(p)
        c.append(MPath.LINETO)

    def arc(p0, p1, ctrl_a, ctrl_b):
        v.extend([ctrl_a, ctrl_b, p1])
        c.extend([MPath.CURVE4] * 3)

    move((x0 + (rx if bl else 0), y0))
    if br:
        line((x1 - rx, y0))
        arc((x1 - rx, y0), (x1, y0 + ry), (x1 - rx + _K * rx, y0), (x1, y0 + ry - _K * ry))
    else:
        line((x1, y0))
    if tr:
        line((x1, y1 - ry))
        arc((x1, y1 - ry), (x1 - rx, y1), (x1, y1 - ry + _K * ry), (x1 - rx + _K * rx, y1))
    else:
        line((x1, y1))
    if tl:
        line((x0 + rx, y1))
        arc((x0 + rx, y1), (x0, y1 - ry), (x0 + rx - _K * rx, y1), (x0, y1 - ry + _K * ry))
    else:
        line((x0, y1))
    if bl:
        line((x0, y0 + ry))
        arc((x0, y0 + ry), (x0 + rx, y0), (x0, y0 + ry - _K * ry), (x0 + rx - _K * rx, y0))
    else:
        line((x0, y0))
    v.append((0, 0))
    c.append(MPath.CLOSEPOLY)
    return MPath(v, c)


def _column(ax, x, width, value, color, radius_px=4.0, base=0.0, **kw):
    """Vertical bar with rounded data end, square at the baseline."""
    rx, ry = _px_to_data(ax, radius_px * ax.figure.dpi / 100)
    top = base + value
    up = value >= 0
    corners = (not up, not up, up, up)
    path = _round_rect_path(x - width / 2, x + width / 2, base, top, rx, ry, corners)
    patch = PathPatch(path, facecolor=color, edgecolor="none", **kw)
    ax.add_patch(patch)
    return patch


# ---------------------------------------------------------------------------
# 1. Vote shares
# ---------------------------------------------------------------------------


def plot_vote_shares(
    shares: Mapping[str, float] | pd.Series,
    prev_shares: Mapping[str, float] | pd.Series | None = None,
    threshold: float | None = 5.0,
    *,
    title: str | None = "Zweitstimmen",
    subtitle: str | None = None,
    label_current: str = "2025",
    label_prev: str = "2021",
    other: str = "Sonstige",
    colors: Mapping[str, str] | None = None,
    decimal: str = ",",
    source: str | None = None,
    ax=None,
    figsize=(9, 5),
) -> Figure:
    """Columns of vote share (%) per party, largest first, ``other`` last.

    ``prev_shares`` (optional) draws a slim, tinted column for the previous
    election to the right of each party's column. ``threshold`` draws the
    dashed 5 % line.
    """
    s = _as_series(shares)
    p = _as_series(prev_shares)
    order = _order_parties(s, other)
    fig, ax = _new_ax(figsize, ax)
    with plt.rc_context(_RC):
        _style_ax(ax, "y")
        n = len(order)
        x = np.arange(n)
        w_cur = 0.46 if p is not None else 0.56
        w_prev = 0.22
        gap = 0.04
        ymax = max(s.max(), p.max() if p is not None else 0) * 1.17
        ax.set_xlim(-0.6, n - 0.4)
        ax.set_ylim(0, ymax)
        if subtitle is None:
            subtitle = "Anteil in %" + (
                f" · {label_current}, daneben {label_prev} (heller)" if p is not None else ""
            )
        _titles(ax, title, subtitle)
        fig.canvas.draw_idle()
        for i, party in enumerate(order):
            col = party_color(party, colors)
            xc = x[i] - (w_prev + gap) / 2 if p is not None else x[i]
            _column(ax, xc, w_cur, s[party], col)
            ax.text(xc, s[party] + ymax * 0.012, _fmt(s[party], decimal=decimal), ha="center",
                    va="bottom", fontsize=10.5, fontweight="semibold", color=TEXT, zorder=5,
                    bbox=_LABEL_BOX)
            if p is not None and party in p.index and not np.isnan(p[party]):
                xp = xc + w_cur / 2 + gap + w_prev / 2
                _column(ax, xp, w_prev, p[party], _tint(col, 0.38), radius_px=3)
                ax.text(xp, p[party] + ymax * 0.012, _fmt(p[party], decimal=decimal),
                        ha="center", va="bottom", fontsize=7.5, color=TEXT_2, zorder=5,
                        bbox=_LABEL_BOX)
        if threshold is not None:
            ax.axhline(threshold, color=TEXT_2, lw=1.0, ls=(0, (4, 3)), zorder=3)
            ax.annotate(f"{_fmt(threshold, 0)} %\nHürde", xy=(1, threshold),
                        xycoords=("axes fraction", "data"), xytext=(4, 0),
                        textcoords="offset points", ha="left", va="center", fontsize=8,
                        color=TEXT_2, linespacing=1.1)
        ax.set_xticks(x, order)
        ax.tick_params(axis="x", labelsize=10, colors=TEXT)
        ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}")
        _source(fig, source)
    return fig


# ---------------------------------------------------------------------------
# 2. Gains and losses
# ---------------------------------------------------------------------------


def plot_gains_losses(
    shares: Mapping[str, float] | pd.Series,
    prev_shares: Mapping[str, float] | pd.Series,
    *,
    color_mode: str = "party",
    title: str | None = "Gewinne und Verluste",
    subtitle: str | None = None,
    label_prev: str = "2021",
    other: str = "Sonstige",
    new_label: str = "neu",
    colors: Mapping[str, str] | None = None,
    decimal: str = ",",
    source: str | None = None,
    ax=None,
    figsize=(9, 5),
) -> Figure:
    """Change in percentage points per party versus the previous election.

    Parties missing from ``prev_shares`` count as new (previous share 0) and
    are marked "neu" under their name. ``color_mode`` is ``"party"`` (party
    colours) or ``"sign"`` (green gains / red losses).
    """
    s = _as_series(shares)
    p = _as_series(prev_shares)
    order = _order_parties(s, other)
    is_new = {k: (k not in p.index or np.isnan(p.get(k, np.nan))) for k in order}
    diff = pd.Series({k: s[k] - (0.0 if is_new[k] else p[k]) for k in order})
    fig, ax = _new_ax(figsize, ax)
    with plt.rc_context(_RC):
        _style_ax(ax, "y")
        n = len(order)
        x = np.arange(n)
        span = max(diff.max(), 0) - min(diff.min(), 0)
        pad = span * 0.14
        ax.set_xlim(-0.6, n - 0.4)
        ax.set_ylim(min(diff.min(), 0) - pad, max(diff.max(), 0) + pad)
        if subtitle is None:
            subtitle = f"Veränderung gegenüber {label_prev} in Prozentpunkten"
        _titles(ax, title, subtitle)
        for i, party in enumerate(order):
            d = diff[party]
            if color_mode == "sign":
                col = GAIN if d >= 0 else LOSS
            else:
                col = party_color(party, colors)
            _column(ax, x[i], 0.6, d, col)
            off = span * 0.015
            ax.text(x[i], d + (off if d >= 0 else -off), _fmt(d, sign=True, decimal=decimal),
                    ha="center", va="bottom" if d >= 0 else "top", fontsize=10.5,
                    fontweight="semibold", color=TEXT)
        ax.axhline(0, color=TEXT_2, lw=1.0, zorder=3)
        ax.spines["bottom"].set_visible(False)
        labels = [f"{k}\n{new_label}" if is_new[k] else k for k in order]
        ax.set_xticks(x, labels)
        ax.tick_params(axis="x", labelsize=10, colors=TEXT)
        # Put party names below the lowest bar so they never collide with bars
        ax.xaxis.set_ticks_position("bottom")
        ax.yaxis.set_major_formatter(lambda v, _: _fmt(v, 0, sign=True))
        _source(fig, source)
    return fig


# ---------------------------------------------------------------------------
# 3. Seat hemicycle
# ---------------------------------------------------------------------------


def majority_threshold(total: int) -> int:
    """Absolute majority: more than half of all seats."""
    return total // 2 + 1


def _hemicycle_layout(n: int, inner: float = 0.38) -> tuple[np.ndarray, float]:
    """Seat centres (x, y, angle) for ``n`` seats in concentric half rings.

    Rows are added until every row can host its seats with spacing close to
    the radial row spacing; seats are then distributed proportionally to row
    radius. Returns an array of shape (n, 3) sorted left→right by angle (then
    from outer to inner ring), and the dot radius.
    """
    for rows in range(1, 60):
        radii = np.linspace(inner, 1.0, rows) if rows > 1 else np.array([0.7])
        dr = (1.0 - inner) / max(rows - 1, 1)
        cap = np.floor(np.pi * radii / dr).astype(int) + 1
        if cap.sum() >= n:
            break
    weights = radii / radii.sum()
    per_row = np.floor(weights * n).astype(int)
    # distribute the remainder to the rows with the largest fractional parts
    rem = n - per_row.sum()
    frac = weights * n - per_row
    for j in np.argsort(-frac)[:rem]:
        per_row[j] += 1
    pts = []
    for r, k in zip(radii, per_row):
        if k == 1:
            angs = np.array([np.pi / 2])
        else:
            angs = np.linspace(np.pi, 0, k)
        for a in angs:
            pts.append((r * np.cos(a), r * np.sin(a), a, r))
    pts = np.array(pts)
    # sort by angle descending (left first); ties: outer ring first
    order = np.lexsort((-pts[:, 3], -np.round(pts[:, 2], 9)))
    dot_r = 0.5 * dr * 0.86 if rows > 1 else 0.05
    return pts[order][:, :3], dot_r


def plot_seats_hemicycle(
    seats: Mapping[str, int] | pd.Series,
    majority: int | None = None,
    order: Sequence[str] | None = None,
    *,
    title: str | None = "Sitzverteilung",
    subtitle: str | None = None,
    colors: Mapping[str, str] | None = None,
    show_legend: bool = True,
    source: str | None = None,
    ax=None,
    figsize=(9, 5.6),
) -> Figure:
    """Parliament hemicycle, one dot per seat, parties ordered left→right.

    ``order`` defaults to :data:`SEAT_ORDER`; parties not listed are appended
    in descending seat order before the right-most listed party is reached
    (i.e. at the end). Total seats and the majority mark are shown in the
    centre.
    """
    s = _as_series(seats).astype(int)
    s = s[s > 0]
    order = list(order) if order is not None else list(SEAT_ORDER)
    parties = [q for q in order if q in s.index]
    parties += [q for q in s.sort_values(ascending=False).index if q not in parties]
    total = int(s.sum())
    majority = majority_threshold(total) if majority is None else majority

    pts, dot_r = _hemicycle_layout(total)
    seat_party = np.repeat(parties, [s[q] for q in parties])

    fig, ax = _new_ax(figsize, ax)
    with plt.rc_context(_RC):
        ax.set_aspect("equal")
        ax.axis("off")
        if subtitle is None:
            subtitle = f"{total} Sitze · absolute Mehrheit ab {majority} Sitzen"
        _titles(ax, title, subtitle)
        circles = [Circle((x, y), dot_r) for x, y, _ in pts]
        pc = PatchCollection(
            circles,
            facecolors=[party_color(q, colors) for q in seat_party],
            edgecolors=SURFACE,
            linewidths=0.6,
        )
        ax.add_collection(pc)
        # majority marker: short tick above the top of the arc
        ax.plot([0, 0], [1.0 + dot_r * 1.6, 1.0 + dot_r * 4.2], color=TEXT_2, lw=1.0)
        ax.text(0, 1.0 + dot_r * 4.8, f"Mehrheit: {majority}", ha="center", va="bottom",
                fontsize=8.5, color=TEXT_2)
        ax.text(0, 0.1, f"{total}", ha="center", va="bottom", fontsize=30,
                fontweight="semibold", color=TEXT)
        ax.text(0, 0.06, "Sitze", ha="center", va="top", fontsize=10, color=TEXT_2)
        ax.set_xlim(-1.06, 1.06)
        if show_legend:
            from matplotlib.lines import Line2D

            handles = [
                Line2D([], [], marker="o", ls="none", markersize=9, markeredgecolor=SURFACE,
                       markerfacecolor=party_color(q, colors), label=f"{q}  {s[q]}")
                for q in parties
            ]
            ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.0),
                      ncol=min(len(parties), 5), frameon=False, fontsize=10,
                      handletextpad=0.3, columnspacing=1.6, labelcolor=TEXT)
        ax.set_ylim(-0.02, 1.0 + dot_r * 9)
        _source(fig, source)
    return fig


# ---------------------------------------------------------------------------
# 4. Coalitions
# ---------------------------------------------------------------------------


def _bloc_seats(seats: pd.Series, blocs: Mapping[str, Iterable[str]]) -> pd.Series:
    """Collapse bloc members (e.g. CDU, CSU) into one unit (CDU/CSU)."""
    out = {}
    used = set()
    for name, members in blocs.items():
        members = [m for m in members if m in seats.index]
        if members:
            out[name] = int(seats[members].sum())
            used.update(members)
    for q, v in seats.items():
        if q not in used:
            out[q] = int(v)
    return pd.Series(out)


def enumerate_coalitions(
    seats: Mapping[str, int] | pd.Series,
    majority: int | None = None,
    max_size: int = 3,
    blocs: Mapping[str, Iterable[str]] | None = None,
    minimal: bool = True,
) -> list[tuple[str, ...]]:
    """All coalitions of at most ``max_size`` units with a majority.

    Units are parties, with members of ``blocs`` (default CDU+CSU) merged.
    With ``minimal=True`` only minimal winning coalitions are returned (no
    member can be dropped without losing the majority). Result is sorted by
    seats descending; members within a coalition by seats descending.
    """
    s = _as_series(seats).astype(int)
    total = int(s.sum())
    majority = majority_threshold(total) if majority is None else majority
    units = _bloc_seats(s[s > 0], BLOCS if blocs is None else blocs)
    units = units.sort_values(ascending=False)
    names = list(units.index)
    found = []
    for k in range(1, max_size + 1):
        for combo in combinations(names, k):
            tot = units[list(combo)].sum()
            if tot < majority:
                continue
            if minimal and any(tot - units[m] >= majority for m in combo):
                continue
            found.append((combo, tot))
    found.sort(key=lambda t: (-t[1], len(t[0])))
    return [c for c, _ in found]


def build_coalitions(
    seats: Mapping[str, int] | pd.Series,
    named: Mapping[str, Sequence[str]] | None = None,
    majority: int | None = None,
    max_size: int = 3,
    blocs: Mapping[str, Iterable[str]] | None = None,
    drop_incomplete: bool = True,
    auto: bool = False,
) -> dict[str, tuple[str, ...]]:
    """Named coalitions, optionally plus automatically found minimal majorities.

    With ``auto=False`` (default) only the named coalitions are returned; the
    automatic enumeration includes politically implausible combinations.

    Named coalitions with a member that holds no seats are dropped when
    ``drop_incomplete`` (e.g. "Ampel" without the FDP). Coalitions with the
    same member set are listed once, the named label winning.
    """
    s = _as_series(seats).astype(int)
    blocs = BLOCS if blocs is None else blocs
    units = _bloc_seats(s[s > 0], blocs)
    named = NAMED_COALITIONS if named is None else named
    out: dict[str, tuple[str, ...]] = {}
    seen: set[frozenset] = set()
    for label, members in named.items():
        members = tuple(members)
        present = tuple(m for m in members if m in units.index)
        if drop_incomplete and len(present) < len(members):
            continue
        if not present or frozenset(present) in seen:
            continue
        seen.add(frozenset(present))
        out[label] = present
    for combo in (enumerate_coalitions(s, majority, max_size, blocs) if auto else []):
        if frozenset(combo) in seen:
            continue
        seen.add(frozenset(combo))
        out[" + ".join(combo)] = combo
    return out


def plot_coalitions(
    seats: Mapping[str, int] | pd.Series,
    coalitions: Mapping[str, Sequence[str]] | Sequence[Sequence[str]] | None = None,
    majority: int | None = None,
    *,
    named: Mapping[str, Sequence[str]] | None = None,
    auto: bool = False,
    max_size: int = 3,
    blocs: Mapping[str, Iterable[str]] | None = None,
    sort: bool = True,
    title: str | None = "Mögliche Koalitionen",
    subtitle: str | None = None,
    colors: Mapping[str, str] | None = None,
    source: str | None = None,
    ax=None,
    figsize=None,
) -> Figure:
    """Horizontal segmented bars, one per coalition, with the majority line.

    ``coalitions`` may be a dict ``label -> members`` or a list of member
    lists; members can be parties or blocs ("CDU/CSU"). If None, the list is
    :func:`build_coalitions` (named coalitions; with ``auto=True`` also minimal
    majorities of up to ``max_size`` parties). Each bloc is drawn as one segment per party.
    """
    s = _as_series(seats).astype(int)
    s = s[s > 0]
    total = int(s.sum())
    majority = majority_threshold(total) if majority is None else majority
    blocs = dict(BLOCS if blocs is None else blocs)
    if coalitions is None:
        coalitions = build_coalitions(s, named, majority, max_size, blocs, auto=auto)
    elif not isinstance(coalitions, Mapping):
        coalitions = {" + ".join(c): tuple(c) for c in coalitions}

    rows = []
    for label, members in coalitions.items():
        parts = []
        for m in members:
            for q in blocs.get(m, (m,)):
                if q in s.index:
                    parts.append(q)
        unit_seats = {m: sum(s.get(q, 0) for q in blocs.get(m, (m,))) for m in members}
        # order units by size, keep bloc members together
        units_sorted = sorted(members, key=lambda m: -unit_seats[m])
        parts = [q for m in units_sorted for q in blocs.get(m, (m,)) if q in s.index]
        tot = int(sum(s[q] for q in parts))
        member_str = " + ".join(units_sorted)
        rows.append((label, member_str, parts, tot))
    if sort:
        rows.sort(key=lambda r: -r[3])

    n = len(rows)
    if figsize is None:
        figsize = (9, 1.2 + 0.56 * n)
    fig, ax = _new_ax(figsize, ax)
    with plt.rc_context(_RC):
        _style_ax(ax, None)
        ax.spines["bottom"].set_visible(False)
        xmax = max(max(r[3] for r in rows), majority) * 1.0
        ax.set_xlim(0, xmax * 1.22)
        ax.set_ylim(n - 0.4, -0.75)
        if subtitle is None:
            subtitle = f"Sitze je Koalition · Mehrheit ab {majority} von {total} Sitzen"
        _titles(ax, title, subtitle)
        fig.canvas.draw_idle()
        h = 0.56
        gap_px = 2 * fig.dpi / 100
        gx, _ = _px_to_data(ax, gap_px)
        rx, ry = _px_to_data(ax, 4 * fig.dpi / 100)
        for i, (label, members, parts, tot) in enumerate(rows):
            x = 0.0
            for q in parts:
                v = s[q]
                col = party_color(q, colors)
                path = _round_rect_path(x, x + v - gx, i - h / 2, i + h / 2, rx, ry)
                ax.add_patch(PathPatch(path, facecolor=col, edgecolor="none"))
                seg_w_px = ax.transData.transform((v, 0))[0] - ax.transData.transform((0, 0))[0]
                if seg_w_px > 26 * fig.dpi / 100:
                    ax.text(x + 4 * gx, i, f"{v}", ha="left", va="center", fontsize=8.5,
                            color=_ink_on(col), fontweight="medium")
                x += v
            ok = tot >= majority
            mark = "✓" if ok else "✗"
            ax.text(tot + xmax * 0.015, i, f"{tot}", ha="left", va="center", fontsize=10.5,
                    fontweight="semibold", color=TEXT, zorder=5, bbox=_LABEL_BOX)
            ax.text(xmax * 1.22, i, f"{mark} {'Mehrheit' if ok else 'keine Mehrheit'}",
                    ha="right", va="center", fontsize=9, color=TEXT if ok else TEXT_3)
        ax.axvline(majority, color=TEXT, lw=1.0, ls=(0, (4, 3)), zorder=0.5, ymax=0.97)
        ax.text(majority, -0.55, f"Mehrheit {majority}", ha="center", va="bottom", fontsize=8.5,
                color=TEXT_2, bbox=dict(boxstyle="square,pad=0.15", fc=SURFACE, ec="none"))
        ax.set_yticks(range(n))
        ax.set_yticklabels([])
        ax.tick_params(axis="y", length=0)
        for i, (label, members, *_rest) in enumerate(rows):
            if label != members:
                ax.annotate(label, xy=(0, i), xycoords=("axes fraction", "data"),
                            xytext=(-10, 4), textcoords="offset points", ha="right",
                            va="bottom", fontsize=10, fontweight="semibold", color=TEXT)
                ax.annotate(members, xy=(0, i), xycoords=("axes fraction", "data"),
                            xytext=(-10, 2), textcoords="offset points", ha="right",
                            va="top", fontsize=8.5, color=TEXT_2)
            else:
                ax.annotate(label, xy=(0, i), xycoords=("axes fraction", "data"),
                            xytext=(-10, 0), textcoords="offset points", ha="right",
                            va="center", fontsize=10, fontweight="semibold", color=TEXT)
        ax.set_xticks([])
        _source(fig, source)
    return fig


# ---------------------------------------------------------------------------
# 5. Constituency winners
# ---------------------------------------------------------------------------

#: Land numbers (Bundeswahlleiterin) to short labels, north to south.
LAND_ABBR: dict[int, str] = {
    1: "SH", 2: "HH", 13: "MV", 4: "HB", 3: "NI", 11: "BE", 12: "BB", 15: "ST",
    5: "NW", 14: "SN", 6: "HE", 16: "TH", 7: "RP", 10: "SL", 9: "BY", 8: "BW",
}


def _read_shapes(path: str | Path):
    import shapefile  # pyshp

    r = shapefile.Reader(str(path))
    fields = [f[0] for f in r.fields[1:]]
    out = []
    for sr in r.iterShapeRecords():
        rec = dict(zip(fields, sr.record))
        pts = np.asarray(sr.shape.points)
        parts = list(sr.shape.parts) + [len(pts)]
        rings = [pts[parts[j] : parts[j + 1]] for j in range(len(parts) - 1)]
        out.append((rec, rings))
    return out


def _outer_edges(rings_by_group: Mapping[object, list[np.ndarray]]) -> list[np.ndarray]:
    """Segments that occur exactly once within a group (= the group's outline)."""
    segs = []
    for rings in rings_by_group.values():
        count: dict[tuple, int] = {}
        for ring in rings:
            q = np.round(ring, 1)
            for a, b in zip(map(tuple, q[:-1]), map(tuple, q[1:])):
                key = (a, b) if a <= b else (b, a)
                count[key] = count.get(key, 0) + 1
        segs.extend(np.array(k) for k, c in count.items() if c == 1)
    return segs


def plot_constituency_winners(
    winners: pd.DataFrame,
    geometry: str | Path | None = None,
    *,
    kind: str = "auto",
    land_names: Mapping[int, str] | None = None,
    title: str | None = "Wahlkreisgewinner",
    subtitle: str | None = None,
    colors: Mapping[str, str] | None = None,
    show_unseated: bool = True,
    source: str | None = None,
    ax=None,
    figsize=None,
) -> Figure:
    """Constituency winners as a map (needs ``pyshp`` + a shapefile) or tile grid.

    ``winners`` needs columns ``area_id`` and ``party``; optional ``land_id``
    (required for the grid) and ``seated`` (False draws the constituency
    hatched: won the Erststimme but no seat because of Zweitstimmendeckung).
    ``geometry`` is a Wahlkreis shapefile (``.shp`` or the official ``.zip``)
    with a ``WKR_NR`` field. ``kind`` is "map", "grid" or "auto" (map if
    possible, else grid).
    """
    w = winners.set_index("area_id")
    seated = w["seated"] if "seated" in w.columns else pd.Series(True, index=w.index)
    use_map = False
    if kind in ("auto", "map") and geometry is not None and Path(geometry).exists():
        try:
            import shapefile  # noqa: F401

            use_map = True
        except ImportError:
            if kind == "map":
                raise
    elif kind == "map":
        raise FileNotFoundError(f"geometry not found: {geometry}")

    counts = w["party"].value_counts()
    legend_parties = counts.index.tolist()
    if subtitle is None:
        subtitle = f"Stärkste Partei nach Erststimmen in {len(w)} Wahlkreisen"
        if show_unseated and (~seated).any():
            subtitle += " · schraffiert: gewonnen, aber ohne Mandat"

    if use_map:
        fig, ax = _new_ax(figsize or (9.2, 8.4), ax)
        with plt.rc_context(_RC):
            shapes = _read_shapes(geometry)
            patches, faces, hatched = [], [], []
            by_land: dict[object, list[np.ndarray]] = {}
            for rec, rings in shapes:
                wk = int(rec["WKR_NR"])
                party = w["party"].get(wk, None)
                col = party_color(party, colors) if party else "#eeeeee"
                unseated = show_unseated and not bool(seated.get(wk, True))
                by_land.setdefault(rec.get("LAND_NR"), []).extend(rings)
                for ring in rings:
                    poly = Polygon(ring, closed=True)
                    if unseated:
                        hatched.append((poly, col))
                    else:
                        patches.append(poly)
                        faces.append(col)
            ax.add_collection(PatchCollection(patches, facecolors=faces, edgecolors=SURFACE,
                                              linewidths=0.25))
            for poly, col in hatched:
                poly.set_facecolor(_tint(col, 0.30))
                poly.set_edgecolor(col)
                poly.set_hatch("/////")
                poly.set_linewidth(0)
                ax.add_patch(poly)
                outline = Polygon(poly.get_xy(), closed=True, fill=False, edgecolor=SURFACE,
                                  linewidth=0.25)
                ax.add_patch(outline)
            land_segs = _outer_edges(by_land)
            ax.add_collection(LineCollection(land_segs, colors=SURFACE, linewidths=1.6))
            ax.autoscale_view()
            ax.set_aspect("equal")
            ax.axis("off")
            _titles(ax, title, subtitle)
            _winner_legend(ax, legend_parties, counts, colors, seated, w, show_unseated,
                           loc="map")
            _source(fig, source)
        return fig

    # --- tile grid fallback -------------------------------------------------
    if "land_id" not in w.columns:
        raise ValueError("grid view needs a 'land_id' column")
    lands = [k for k in LAND_ABBR if k in set(w["land_id"])]
    names = land_names or {}
    ncols = 16
    layout = []  # (land, n_rows)
    for land in lands:
        k = int((w["land_id"] == land).sum())
        layout.append((land, int(np.ceil(k / ncols))))
    total_rows = sum(r for _, r in layout) + 0.6 * (len(layout) - 1)
    fig, ax = _new_ax(figsize or (8.6, 0.26 * total_rows + 2.6), ax)
    with plt.rc_context(_RC):
        ax.set_aspect("equal")
        ax.axis("off")
        y = 0.0
        tile = 0.86
        for land, nr in layout:
            sub = w[w["land_id"] == land].sort_index()
            for j, (wk, row) in enumerate(sub.iterrows()):
                r, c = divmod(j, ncols)
                col = party_color(row["party"], colors)
                unseated = show_unseated and not bool(seated.get(wk, True))
                path = _round_rect_path(c, c + tile, -(y + r) - tile, -(y + r), 0.12, 0.12)
                if unseated:
                    ax.add_patch(PathPatch(path, facecolor=_tint(col, 0.30), edgecolor=col,
                                           hatch="/////", linewidth=0))
                else:
                    ax.add_patch(PathPatch(path, facecolor=col, edgecolor="none"))
            label = names.get(land, LAND_ABBR.get(land, str(land)))
            ax.text(-0.4, -y - tile / 2, label, ha="right", va="center", fontsize=9, color=TEXT)
            y += nr + 0.6
        ax.set_xlim(-5.5, ncols + 0.2)
        ax.set_ylim(-y + 0.4, 0.6)
        _titles(ax, title, subtitle)
        _winner_legend(ax, legend_parties, counts, colors, seated, w, show_unseated, loc="grid")
        _source(fig, source)
    return fig


def _winner_legend(ax, parties, counts, colors, seated, w, show_unseated, loc):
    from matplotlib.patches import Patch

    handles = []
    for q in parties:
        n_uns = int(((w["party"] == q) & ~seated).sum()) if show_unseated else 0
        lbl = f"{q}  {counts[q]}" + (f" (davon {n_uns} ohne Mandat)" if n_uns else "")
        handles.append(Patch(facecolor=party_color(q, colors), edgecolor="none", label=lbl))
    if show_unseated and (~seated).any():
        handles.append(Patch(facecolor=_tint(TEXT_2, 0.3), edgecolor=TEXT_2, hatch="/////",
                             linewidth=0, label="ohne Mandat"))
    kw = dict(frameon=False, fontsize=9, handlelength=1.1, handleheight=1.1, labelcolor=TEXT)
    if loc == "map":
        ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.98, 0.98), **kw)
    else:
        ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=3, **kw)


# ---------------------------------------------------------------------------
# 6. Dashboard
# ---------------------------------------------------------------------------


def election_night_dashboard(
    shares: Mapping[str, float] | pd.Series,
    seats: Mapping[str, int] | pd.Series,
    prev_shares: Mapping[str, float] | pd.Series | None = None,
    *,
    coalitions=None,
    majority: int | None = None,
    order: Sequence[str] | None = None,
    title: str = "Bundestagswahl",
    subtitle: str | None = None,
    label_current: str = "2025",
    label_prev: str = "2021",
    colors: Mapping[str, str] | None = None,
    source: str | None = None,
    figsize=(16, 11),
) -> Figure:
    """Vote shares, gains/losses, hemicycle and coalitions on one figure."""
    with plt.rc_context(_RC):
        fig = plt.figure(figsize=figsize, layout="constrained")
        fig.get_layout_engine().set(h_pad=0.12, w_pad=0.25, hspace=0.06, wspace=0.08)
        fig.suptitle(title, x=0.01, ha="left", fontsize=20, fontweight="semibold",
                     color=TEXT, fontfamily=FONT)
        foot = "\n".join(t for t in (subtitle, source) if t)
        if foot:
            fig.supxlabel(foot, x=0.01, ha="left", fontsize=8.5, color=TEXT_3,
                          fontfamily=FONT)
        gs = fig.add_gridspec(2, 2, height_ratios=[1, 1.08], width_ratios=[1, 1])
        ax1 = fig.add_subplot(gs[0, 0])
        ax2 = fig.add_subplot(gs[0, 1])
        ax3 = fig.add_subplot(gs[1, 0])
        ax4 = fig.add_subplot(gs[1, 1])
    plot_vote_shares(shares, prev_shares, ax=ax1, colors=colors, label_current=label_current,
                     label_prev=label_prev)
    if prev_shares is not None:
        plot_gains_losses(shares, prev_shares, ax=ax2, colors=colors, label_prev=label_prev)
    else:
        ax2.axis("off")
    plot_seats_hemicycle(seats, majority, order, ax=ax3, colors=colors)
    plot_coalitions(seats, coalitions, majority, ax=ax4, colors=colors)
    return fig
