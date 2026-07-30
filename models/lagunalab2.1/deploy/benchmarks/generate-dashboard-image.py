#!/usr/bin/env python3
"""Render a shareable static image from the generated serving dashboard."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from public_artifact import validate_public_data


BACKGROUND = "#08121b"
PANEL = "#10202c"
GRID = "#294052"
TEXT = "#f2f7fb"
MUTED = "#9db0bf"
TEAL = "#43d6c5"
BLUE = "#57a8ff"
PURPLE = "#b88cff"
ORANGE = "#ffae57"
COLORS = (TEAL, BLUE, PURPLE, ORANGE)


def load_report(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    prefix = "const report = "
    start = text.index(prefix) + len(prefix)
    end = text.index(";\nconst rows =", start)
    report = json.loads(text[start:end])
    validate_public_data(report)
    return report


def compact(value: float) -> str:
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if value >= 1_000:
        return f"{value / 1_000:.0f}K"
    return f"{value:.0f}"


def metric_card(
    figure: plt.Figure,
    x: float,
    label: str,
    value: str,
    detail: str,
) -> None:
    figure.text(
        x,
        0.845,
        f"{label.upper()}\n",
        color=MUTED,
        fontsize=9,
        fontweight="bold",
        bbox={
            "boxstyle": "round,pad=1.1",
            "facecolor": PANEL,
            "edgecolor": GRID,
        },
    )
    figure.text(x, 0.823, value, color=TEXT, fontsize=20, fontweight="bold")
    figure.text(x, 0.799, detail, color=MUTED, fontsize=9)


def qualification_card(
    figure: plt.Figure,
    x: float,
    y: float,
    label: str,
    detail: str,
) -> None:
    figure.text(
        x,
        y,
        f"{label}\n{detail}\nPASS",
        color=TEXT,
        fontsize=9,
        linespacing=1.45,
        bbox={
            "boxstyle": "round,pad=0.8",
            "facecolor": PANEL,
            "edgecolor": GRID,
        },
    )


def style_axis(axis: plt.Axes, title: str, ylabel: str) -> None:
    axis.set_facecolor(PANEL)
    axis.set_title(title, loc="left", color=TEXT, fontsize=14, fontweight="bold")
    axis.set_xlabel("Input tokens · logarithmic scale", color=MUTED)
    axis.set_ylabel(ylabel, color=MUTED)
    axis.grid(True, color=GRID, alpha=0.55)
    axis.tick_params(colors=MUTED)
    for spine in axis.spines.values():
        spine.set_color(GRID)
    axis.set_xscale("log", base=2)
    axis.xaxis.set_major_formatter(FuncFormatter(lambda value, _position: compact(value)))


def render(report: dict[str, Any], output: Path) -> None:
    rows = [row for row in report.get("rows", []) if isinstance(row, dict)]
    if not rows:
        raise SystemExit("Dashboard report contains no serving rows.")

    best_prefill = max(rows, key=lambda row: row.get("effectivePrefillTps", 0))
    best_decode = max(rows, key=lambda row: row.get("decodeTps", 0))
    best_output = max(rows, key=lambda row: row.get("outputThroughput", 0))
    largest = max(rows, key=lambda row: row.get("contextUsed", 0))

    figure = plt.figure(figsize=(16, 12), facecolor=BACKGROUND)
    figure.text(
        0.055,
        0.955,
        "DGX Spark · vLLM serving benchmark",
        color=TEAL,
        fontsize=11,
        fontweight="bold",
    )
    figure.text(
        0.055,
        0.915,
        "Laguna S 2.1 NVFP4",
        color=TEXT,
        fontsize=28,
        fontweight="bold",
    )
    figure.text(
        0.055,
        0.885,
        (
            f"{report.get('profile', 'interactive')} profile · "
            f"{int(report.get('maxContext', 0)):,}-token window · "
            f"{len(rows)} measured cells · {report.get('failedCells', 0)} failures"
        ),
        color=MUTED,
        fontsize=11,
    )

    metric_card(
        figure,
        0.06,
        "Best effective prefill",
        f"{best_prefill['effectivePrefillTps']:,.0f} tok/s",
        f"{compact(best_prefill['targetInput'])} input tokens",
    )
    metric_card(
        figure,
        0.29,
        "Best steady decode",
        f"{best_decode['decodeTps']:.1f} tok/s",
        f"{compact(best_decode['targetInput'])} input tokens",
    )
    metric_card(
        figure,
        0.52,
        "Peak output throughput",
        f"{best_output['outputThroughput']:.1f} tok/s",
        f"{compact(best_output['targetInput'])} input tokens",
    )
    metric_card(
        figure,
        0.75,
        "Largest measured context",
        f"{largest['contextUsed']:,.0f}",
        f"{largest['actualOutput']:.0f} output tokens",
    )

    qualifications = report.get("qualifications") or []
    for index, item in enumerate(qualifications[:6]):
        column = index % 3
        row = index // 3
        qualification_card(
            figure,
            0.06 + column * 0.31,
            0.742 - row * 0.09,
            str(item.get("label", "")),
            str(item.get("detail", "")),
        )

    prefill_axis = figure.add_axes((0.06, 0.105, 0.42, 0.43))
    decode_axis = figure.add_axes((0.54, 0.105, 0.42, 0.43))
    style_axis(prefill_axis, "Effective prefill throughput", "Prompt tokens/s")
    style_axis(decode_axis, "Steady decode throughput", "Tokens/s")

    by_output: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_output[int(row.get("targetOutput", 0))].append(row)

    for index, (output_tokens, series) in enumerate(sorted(by_output.items())):
        color = COLORS[index % len(COLORS)]
        series.sort(key=lambda row: row["targetInput"])
        x_values = [row["targetInput"] for row in series]
        prefill_axis.plot(
            x_values,
            [row["effectivePrefillTps"] for row in series],
            marker="o",
            linewidth=2.4,
            color=color,
            label=f"{output_tokens} output tokens",
        )
        decode_axis.plot(
            x_values,
            [row["decodeTps"] for row in series],
            marker="o",
            linewidth=2.4,
            color=color,
            label=f"{output_tokens} output tokens",
        )

    for axis in (prefill_axis, decode_axis):
        legend = axis.legend(
            loc="best",
            frameon=True,
            facecolor=PANEL,
            edgecolor=GRID,
            fontsize=9,
        )
        for label in legend.get_texts():
            label.set_color(TEXT)

    figure.text(
        0.055,
        0.045,
        (
            "Correctness gates are reported separately so throughput cannot "
            "hide a capability regression. Curated public snapshot; raw logs "
            "and host metadata excluded."
        ),
        color=MUTED,
        fontsize=9,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=110, facecolor=BACKGROUND)
    plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dashboard-html", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    render(load_report(args.dashboard_html), args.output)
    print(args.output)


if __name__ == "__main__":
    main()
