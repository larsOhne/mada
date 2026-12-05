"""Build party positions per Bundestag election (econ, GAL-TAN, populism) and figures.

Usage: python scripts/build_party_positions.py [--n-components 3] [--no-figures]

Needs the raw CHES trend file and Wahl-O-Mat answers (scripts/fetch_data.py). Writes the tracked
table data/reference/party_positions.csv and docs/figures/party_positions_{year}.png, and prints
the Wahl-O-Mat ↔ CHES cross-check. See docs/parteipositionen.md.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from mada import viz  # noqa: E402
from mada.positions import DIMS, REFERENCE_CSV, YEARS, build_positions, wahlomat_space  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

HEADER = """\
# Party positions per Bundestag election in a common 3-D space (0-10 scale; built by scripts/build_party_positions.py)
# econ = CHES lrecon (0 left, 10 right); galtan = CHES galtan (0 GAL, 10 TAN)
# pop = mean of anti-EU ((7-eu_position)/6*10), anti-elite (mean of people_vs_elite, antielite_salience) and Russia-friendliness (eu_russia, 2024 wave only)
# CHES waves: 2013<-2014, 2017<-0.4*2014+0.6*2019, 2021<-0.6*2019+0.4*2024, 2025<-2024 (Chapel Hill Expert Survey trend file 1999-2024 meansV2)
# small parties: Wahl-O-Mat answers (bpb) PCA aligned to CHES by Procrustes; Sonstige = mean of the small parties. See docs/parteipositionen.md
"""

SOURCE = "Quelle: Chapel Hill Expert Survey (Trend 1999–2024), Wahl-O-Mat (bpb) · Darstellung: mada"


def _place_labels(ax, items, fig) -> None:
    """Greedy label placement: try offsets around each point, avoid overlaps with earlier labels
    and with markers; draw a hairline leader when the label is moved away from its point."""
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    marker_boxes = []
    for x, y, r_px, *_ in items:
        cx, cy = ax.transData.transform((x, y))
        marker_boxes.append((cx - r_px, cy - r_px, cx + r_px, cy + r_px))
    placed: list[tuple[float, float, float, float]] = []

    def overlap(b, boxes):
        return sum(max(0, min(b[2], o[2]) - max(b[0], o[0])) * max(0, min(b[3], o[3]) - max(b[1], o[1]))
                   for o in boxes)

    pt = fig.dpi / 72
    for i, (x, y, r_px, label, color) in enumerate(items):
        r_pt = r_px / pt
        cands = [(0, -(r_pt + 3), "center", "top"), (0, r_pt + 3, "center", "bottom"),
                 (r_pt + 4, 0, "left", "center"), (-(r_pt + 4), 0, "right", "center")]
        for d in (14, 24, 34):
            cands += [(r_pt + d, -(r_pt + d), "left", "top"), (-(r_pt + d), -(r_pt + d), "right", "top"),
                      (r_pt + d, r_pt + d, "left", "bottom"), (-(r_pt + d), r_pt + d, "right", "bottom"),
                      (0, -(r_pt + d + 6), "center", "top"), (0, r_pt + d + 6, "center", "bottom")]
        best = None
        others = [b for j, b in enumerate(marker_boxes) if j != i]
        for k, (dx, dy, ha, va) in enumerate(cands):
            t = ax.annotate(label, (x, y), xytext=(dx, dy), textcoords="offset points", ha=ha, va=va,
                            fontsize=8.5, color=color, bbox=viz._LABEL_BOX, zorder=5)
            bb = t.get_window_extent(renderer).expanded(1.05, 1.15)
            b = (bb.x0, bb.y0, bb.x1, bb.y1)
            score = 3 * overlap(b, placed) + overlap(b, others) + k * 2.0
            ax_bb = ax.get_window_extent(renderer)
            if b[0] < ax_bb.x0 - 40 or b[2] > ax_bb.x1 or b[1] < ax_bb.y0 or b[3] > ax_bb.y1 + 10:
                score += 1e6
            t.remove()
            if best is None or score < best[0]:
                best = (score, dx, dy, ha, va, b, k)
        _, dx, dy, ha, va, b, k = best
        lead = k >= 4
        ax.annotate(label, (x, y), xytext=(dx, dy), textcoords="offset points", ha=ha, va=va,
                    fontsize=8.5, color=color, bbox=viz._LABEL_BOX, zorder=5,
                    arrowprops=dict(arrowstyle="-", color=viz.TEXT_3, lw=0.6,
                                    shrinkA=0, shrinkB=r_pt) if lead else None)
        placed.append(b)


def plot_positions(df: pd.DataFrame, year: int) -> plt.Figure:
    fig, ax = viz._new_ax((7.6, 6.6))
    with plt.rc_context(viz._RC):
        viz._style_ax(ax, grid_axis="both")
        ax.spines["left"].set_visible(True)
        ax.spines["left"].set_color(viz.AXIS)
        ax.spines["left"].set_linewidth(0.8)
        ax.axhline(5, color=viz.AXIS, lw=0.8, zorder=1)
        ax.axvline(5, color=viz.AXIS, lw=0.8, zorder=1)
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 10.4)
        ax.set_xlabel("Wirtschaft: links ← → rechts (CHES lrecon)")
        ax.set_ylabel("GAL ← → TAN (CHES galtan)")
        viz._titles(ax, f"Parteipositionen zur Bundestagswahl {year}",
                    "Kreisfläche und Zahl = dritte Achse (EU-Skepsis, Anti-Elite, Russland), 0–10 · "
                    "blass = aus Wahl-O-Mat geschätzt")
        viz._source(fig, SOURCE)
        d = df.assign(small=df["source"].str.startswith(("Wahl-O-Mat", "mean")))
        # small (estimated) parties below, then larger circles first so small ones stay visible
        d = d.sort_values(["small", "pop"], ascending=[False, False])
        items = []
        for z, (party, r) in enumerate(d.iterrows()):
            size = 40 + 55 * r["pop"]  # marker area grows with the populism score
            ax.scatter(r["econ"], r["galtan"], s=size, color=viz.party_color(party),
                       edgecolor=viz.SURFACE, linewidth=1.5, zorder=3 + z * 0.01,
                       alpha=0.55 if r["small"] else 0.95)
            r_px = np.sqrt(size) / 2 * fig.dpi / 72
            items.append((r["econ"], r["galtan"], r_px, f"{party}  {viz._fmt(r['pop'])}",
                          viz.TEXT_2 if r["small"] else viz.TEXT))
        # label main parties first so they get the best spots
        items = items[::-1]
        items.sort(key=lambda it: it[4] != viz.TEXT)
        _place_labels(ax, items, fig)
    return fig


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-components", type=int, default=3)
    ap.add_argument("--out", default=str(REFERENCE_CSV))
    ap.add_argument("--fig-dir", default=str(ROOT / "docs" / "figures"))
    ap.add_argument("--no-figures", action="store_true")
    args = ap.parse_args()

    tables = []
    for year in YEARS:
        df = build_positions(year, args.n_components)
        tables.append(df.reset_index().assign(year=year))
        sp = wahlomat_space(year, args.n_components)
        print(f"\n== {year}: Wahl-O-Mat PCA ({args.n_components} comp., "
              f"{sp.explained_variance.sum():.0%} var.), {len(sp.anchors)} anchors")
        print("   r in-sample  :", sp.fit.round(2).to_dict())
        print("   r leave-1-out:", sp.fit_loo.round(2).to_dict())
        print("   RMSE LOO     :", sp.rmse_loo.round(2).to_dict())
        print(df.round(2).to_string())
        if not args.no_figures:
            fig = plot_positions(df, year)
            path = Path(args.fig_dir) / f"party_positions_{year}.png"
            path.parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(path, dpi=200)
            plt.close(fig)
            print("wrote", path)

    out = pd.concat(tables)[["year", "party", *DIMS, "source"]]
    out[list(DIMS)] = out[list(DIMS)].round(2)
    with open(args.out, "w", encoding="utf-8", newline="") as f:
        f.write(HEADER)
        out.to_csv(f, index=False)
    print("wrote", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
