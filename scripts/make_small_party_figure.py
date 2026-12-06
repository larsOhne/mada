"""Figure: small-party seats per electoral system and return scenario (rho).

Reads data/reference/results/seats_{baseline,p05,p95}_2025_klein_r*.csv,
writes docs/figures/kleinparteien_rueckkehr.png.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from mada.viz import party_color

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "data/reference/results"
SCEN = [("_klein_r0", "keine Rückkehr (BTW 2025)"), ("_klein_r05", "halbe Rückkehr"),
        ("_klein_r1", "volle Rückkehr (EU-Wahl 2024)")]
PARTIES = ["Volt", "Tierschutzpartei", "Die PARTEI", "FW"]


def main() -> int:
    mean = {t: pd.read_csv(RES / f"seats_mean_2025{t}.csv", index_col=0) for t, _ in SCEN
            if (RES / f"seats_mean_2025{t}.csv").exists()}
    lo = {t: pd.read_csv(RES / f"seats_p05_2025{t}.csv", index_col=0) for t in mean}
    hi = {t: pd.read_csv(RES / f"seats_p95_2025{t}.csv", index_col=0) for t in mean}
    names = next(iter(mean.values()))["name"]
    any_seats = pd.concat([m[PARTIES].sum(axis=1) for m in mean.values()], axis=1).max(axis=1)
    systems = list(any_seats[any_seats >= 0.5].index)
    fig, axes = plt.subplots(1, len(PARTIES), figsize=(16, 0.55 * len(systems) + 2), sharey=True)
    y = np.arange(len(systems))
    h = 0.8 / len(mean)
    alphas = [0.35, 0.65, 1.0]
    for ax, p in zip(axes, PARTIES):
        for k, (t, label) in enumerate([s for s in SCEN if s[0] in mean]):
            m = mean[t].reindex(systems)[p]
            err = np.vstack([m - lo[t].reindex(systems)[p], hi[t].reindex(systems)[p] - m]).clip(0)
            ax.barh(y + (k - (len(mean) - 1) / 2) * h, m, h * 0.9, color=party_color(p),
                    alpha=alphas[k], xerr=err, error_kw=dict(lw=0.8, ecolor="#555"),
                    label=label)
        ax.set_title(p, fontsize=14, weight="bold")
        ax.grid(axis="x", color="#e4e4e4")
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.set_xlabel("Sitze (Mittel, 90 %-Intervall)")
    axes[0].set_yticks(y, [names[s] for s in systems])
    axes[0].invert_yaxis()
    hd, lb = axes[0].get_legend_handles_labels()
    fig.legend(hd, lb, loc="upper right", ncol=3, fontsize=11, frameon=False)
    fig.suptitle("Kleinparteien: Sitze je Wahlsystem und Rückkehr taktischer Wähler",
                 fontsize=17, weight="bold", x=0.01, ha="left")
    fig.text(0.01, 0.005, "Systeme ohne Kleinpartei-Sitze in allen Szenarien sind nicht gezeigt. "
             "Rückkehr: Stimmanteil interpoliert zwischen BTW 2025 und Europawahl 2024.",
             fontsize=9, color="#5f5f5f")
    fig.tight_layout(rect=(0, 0.02, 1, 0.96))
    out = ROOT / "docs/figures/kleinparteien_rueckkehr.png"
    fig.savefig(out, dpi=150)
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
