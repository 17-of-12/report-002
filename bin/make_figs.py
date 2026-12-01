#!/usr/bin/env python3
"""Render Figure 2 (paired dumbbell, E8 measurement) and Figure 3 (extractor
before/after bars) from data/. Deterministic: fixed dpi, no timestamps in
the PDF metadata, data read from data/ only.

Run:  python3 bin/make_figs.py        (from the repository root)
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
FIGS = ROOT / "paper" / "figs"
FIGS.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 8,
    "axes.linewidth": 0.6,
    "lines.linewidth": 0.9,
    "figure.dpi": 200,
})
META = {"CreationDate": None}  # strip timestamps for byte-stable output

BUDGET_STEP = 26  # 25-call budget; a capped episode is scored at 26 steps


def load(name):
    return [json.loads(l) for l in (DATA / name).read_text().splitlines() if l.strip()]


def fig2():
    meas = load("e8-sbx-measure.jsonl")
    tasks = ["task4-stale-fixture", "task6-pin-drift"]
    titles = {"task4-stale-fixture": "task4 — stale fixture",
              "task6-pin-drift": "task6 — pin drift"}

    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.6), sharey=False)
    for ax, task in zip(axes, tasks):
        pairs = {}
        for r in meas:
            if r["task"] == task:
                pairs.setdefault(r["pair"], {})[r["arm"]] = r
        n = len(pairs)
        for pair in sorted(pairs):
            a = pairs[pair]
            y = n - pair  # pair 0 on top
            c, w = a["case"], a["withheld"]
            ax.plot([c["steps"], w["steps"]], [y, y], color="0.35", zorder=1)
            # case arm: filled circle (recovered in all 12 episodes)
            ax.plot([c["steps"]], [y], marker="o", markersize=4.5,
                    markerfacecolor="black", markeredgecolor="black", zorder=3)
            # withheld arm: filled square if recovered, open diamond if not
            if w["recovered"]:
                ax.plot([w["steps"]], [y], marker="s", markersize=4.5,
                        markerfacecolor="black", markeredgecolor="black", zorder=3)
            else:
                ax.plot([w["steps"]], [y], marker="D", markersize=6,
                        markerfacecolor="white", markeredgecolor="black",
                        markeredgewidth=0.9, zorder=3)
        ax.axvline(BUDGET_STEP, color="0.45", linestyle="--", linewidth=0.8, zorder=0)
        ax.text(BUDGET_STEP, n + 0.32, "25-call budget\n(steps capped at 26)",
                ha="center", va="bottom", fontsize=6.5, color="0.3")
        ax.set_title(titles[task], fontsize=9)
        ax.set_xlim(0, 27.5)
        ax.set_ylim(-0.55, n + 0.75)
        ax.set_yticks(range(1, n + 1))
        ax.set_yticklabels([str(i) for i in range(n, 0, -1)], fontsize=7)
        ax.set_xlabel("tool calls (steps)", fontsize=8)
        ax.tick_params(length=2)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
    handles = [
        Line2D([], [], marker="o", color="none", markerfacecolor="black",
               markeredgecolor="black", markersize=4.5, label="case arm (12/12 recovered)"),
        Line2D([], [], marker="s", color="none", markerfacecolor="black",
               markeredgecolor="black", markersize=4.5, label="withheld — recovered"),
        Line2D([], [], marker="D", color="none", markerfacecolor="white",
               markeredgecolor="black", markersize=5.5, label="withheld — unrecovered"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False,
               fontsize=7.5, bbox_to_anchor=(0.5, -0.04))
    fig.tight_layout(rect=(0, 0.09, 1, 1))
    fig.savefig(FIGS / "fig2-paired.pdf", metadata=META)
    plt.close(fig)
    print("wrote", FIGS / "fig2-paired.pdf")


def fig3():
    backfill = json.loads((DATA / "backfill-metrics.json").read_text())
    e5 = json.loads((DATA / "e5-corrected.json").read_text())
    v1 = e5["extractor_tradeoff"]["v1_first_match"]
    v2 = e5["extractor_tradeoff"]["v2_terminal_exception"]
    # v2 values cross-checked against the shipped full metric dump
    assert v2["label_precision"] == backfill["label_precision"]
    assert v2["false_match_rate"] == backfill["false_match_rate"]
    assert v2["hit_rate"] == backfill["hit_rate"]

    metrics = [
        ("label precision", "label_precision", True),
        ("hit rate", "hit_rate", True),
        ("false-match rate", "false_match_rate", False),
    ]
    fig, ax = plt.subplots(figsize=(4.6, 2.6))
    x = range(len(metrics))
    wbar = 0.36
    b1 = [v1[k] for _, k, _ in metrics]
    b2 = [v2[k] for _, k, _ in metrics]
    r1 = ax.bar([i - wbar / 2 for i in x], b1, width=wbar, color="0.55",
                label="v1 — first anchored line")
    r2 = ax.bar([i + wbar / 2 for i in x], b2, width=wbar, color="black",
                label="v2 — terminal exception line")
    for bars in (r1, r2):
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.012,
                    f"{b.get_height():.1%}", ha="center", va="bottom", fontsize=7)
    ax.set_xticks(list(x))
    ax.set_xticklabels([m for m, _, _ in metrics], fontsize=8)
    ax.set_ylim(0, 0.95)
    ax.set_ylabel("share of 48 test failures", fontsize=8)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.tick_params(length=2)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.legend(frameon=False, fontsize=7.5, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIGS / "fig3-extractor.pdf", metadata=META)
    plt.close(fig)
    print("wrote", FIGS / "fig3-extractor.pdf")


if __name__ == "__main__":
    fig2()
    fig3()
