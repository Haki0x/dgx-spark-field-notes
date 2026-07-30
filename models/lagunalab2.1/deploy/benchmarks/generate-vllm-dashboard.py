#!/usr/bin/env python3
"""Generate a standalone HTML dashboard from vLLM serving result JSON files."""

from __future__ import annotations

import argparse
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from public_artifact import validate_public_data


TARGET_RE = re.compile(r"-i(?P<input>\d+)-o(?P<output>\d+)-c(?P<concurrency>\d+)-")
QUALIFICATION_FILES = (
    ("Authenticated API", "smoke-test.json", "smoke"),
    ("Native tools + replay", "native-tool-smoke.json", "native_tools"),
    (
        "Concurrent isolation",
        "concurrent-correctness/gate-summary.json",
        "concurrent",
    ),
    ("Long-context recall", "long-context/gate-summary.json", "long_context"),
    ("Hermes serving", "hermes/gate-summary.json", "hermes"),
    ("HumanEval+", "evalplus/gate-summary.json", "evalplus"),
)


def finite_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def mean(values: Any) -> float | None:
    if not isinstance(values, list):
        return None
    numbers = [number for value in values if (number := finite_number(value)) is not None]
    return sum(numbers) / len(numbers) if numbers else None


def sum_numbers(values: Any) -> float | None:
    if not isinstance(values, list):
        return None
    numbers = [number for value in values if (number := finite_number(value)) is not None]
    return sum(numbers) if numbers else None


def positive_ratio(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator is None or denominator <= 0:
        return None
    return numerator / denominator


def load_row(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    filename_match = TARGET_RE.search(path.name)

    target_input = data.get("target_input_len")
    target_output = data.get("target_output_len")
    concurrency = data.get("max_concurrency")
    if filename_match:
        target_input = target_input or int(filename_match.group("input"))
        target_output = target_output or int(filename_match.group("output"))
        concurrency = concurrency or int(filename_match.group("concurrency"))

    actual_input = mean(data.get("input_lens"))
    actual_output = mean(data.get("output_lens"))
    total_input = finite_number(data.get("total_input_tokens"))
    total_ttft_seconds = sum_numbers(data.get("ttfts"))
    effective_prefill_tps = positive_ratio(total_input, total_ttft_seconds)

    mean_tpot_ms = finite_number(data.get("mean_tpot_ms"))
    decode_tps = positive_ratio(1000.0, mean_tpot_ms)

    return {
        "source": path.name,
        "date": data.get("date"),
        "model": data.get("model_id"),
        "profile": data.get("profile"),
        "targetInput": int(target_input) if target_input is not None else None,
        "targetOutput": int(target_output) if target_output is not None else None,
        "actualInput": actual_input,
        "actualOutput": actual_output,
        "contextUsed": (
            actual_input + actual_output
            if actual_input is not None and actual_output is not None
            else None
        ),
        "concurrency": int(concurrency) if concurrency is not None else None,
        "requests": data.get("num_prompts"),
        "completed": data.get("completed"),
        "failed": data.get("failed"),
        "meanTtftMs": finite_number(data.get("mean_ttft_ms")),
        "p95TtftMs": finite_number(data.get("p95_ttft_ms")),
        "meanTpotMs": mean_tpot_ms,
        "effectivePrefillTps": effective_prefill_tps,
        "decodeTps": decode_tps,
        "outputThroughput": finite_number(data.get("output_throughput")),
        "totalTokenThroughput": finite_number(data.get("total_token_throughput")),
        "requestThroughput": finite_number(data.get("request_throughput")),
        "specAcceptanceRate": finite_number(data.get("spec_decode_acceptance_rate")),
        "specAcceptanceLength": finite_number(data.get("spec_decode_acceptance_length")),
    }


def qualification_detail(kind: str, data: dict[str, Any]) -> str:
    if kind == "smoke":
        return "authentication, identity, and request policy"
    if kind == "native_tools":
        return f"{data.get('passed_cases', 0)}/{data.get('total_cases', 0)} cases"
    if kind == "concurrent":
        return f"{data.get('passed_pairs', 0)}/{data.get('total_pairs', 0)} pairs"
    if kind == "long_context":
        rows = data.get("rows") or []
        maximum = max(
            (
                int(row.get("actual_prompt_tokens", 0))
                for row in rows
                if isinstance(row, dict)
            ),
            default=0,
        )
        return f"{data.get('passed_cases', 0)}/{data.get('total_cases', 0)} cases · {maximum:,} tokens"
    if kind == "hermes":
        median = finite_number(
            (data.get("metrics") or {}).get("overall_median_decode_c1")
        )
        return (
            f"median decode {median:.1f} tok/s"
            if median is not None
            else "serving gate"
        )
    if kind == "evalplus":
        base = finite_number(data.get("base_pass_at_1"))
        plus = finite_number(data.get("humaneval_plus_pass_at_1"))
        if base is not None and plus is not None:
            return f"HumanEval {base:.1%} · HumanEval+ {plus:.1%}"
        return f"{data.get('total_tasks', 0)} tasks"
    return ""


def load_qualifications(root: Path | None) -> list[dict[str, Any]]:
    if root is None:
        return []
    rows: list[dict[str, Any]] = []
    for label, relative_path, kind in QUALIFICATION_FILES:
        path = root / relative_path
        if not path.is_file():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        validate_public_data(data)
        rows.append(
            {
                "label": label,
                "source": relative_path,
                "passed": data.get("passed") is True,
                "detail": qualification_detail(kind, data),
            }
        )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--qualification-dir", type=Path)
    parser.add_argument("results", nargs="+", type=Path)
    args = parser.parse_args()

    rows = [load_row(path) for path in args.results]
    rows.sort(
        key=lambda row: (
            row["targetInput"] if row["targetInput"] is not None else math.inf,
            row["concurrency"] if row["concurrency"] is not None else math.inf,
        )
    )
    if not rows:
        raise SystemExit("No benchmark results supplied.")

    failed_cells = [
        row for row in rows if row["failed"] not in (None, 0) or row["completed"] in (None, 0)
    ]
    report = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "model": next((row["model"] for row in rows if row["model"]), "Unknown model"),
        "profile": next((row["profile"] for row in rows if row["profile"]), "unknown"),
        "maxContext": 262144,
        "cells": len(rows),
        "failedCells": len(failed_cells),
        "qualifications": load_qualifications(args.qualification_dir),
        "rows": rows,
    }

    report_json = json.dumps(report, separators=(",", ":")).replace("</", "<\\/")
    template = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Laguna vLLM Performance Dashboard</title>
  <style>
    :root {
      color-scheme: dark;
      --bg: #081018;
      --panel: #101c27;
      --panel-2: #152534;
      --line: #294052;
      --text: #e8f1f5;
      --muted: #8da6b5;
      --cyan: #43d6c5;
      --blue: #57a8ff;
      --violet: #b88cff;
      --orange: #ffae57;
      --red: #ff6b73;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background:
        radial-gradient(circle at 12% 0%, rgba(67, 214, 197, .12), transparent 32rem),
        radial-gradient(circle at 94% 8%, rgba(87, 168, 255, .11), transparent 34rem),
        var(--bg);
      color: var(--text);
      font: 14px/1.5 Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }
    main { width: min(1480px, calc(100% - 32px)); margin: 0 auto; padding: 34px 0 60px; }
    header {
      display: flex;
      align-items: end;
      justify-content: space-between;
      gap: 24px;
      margin-bottom: 26px;
    }
    .eyebrow {
      color: var(--cyan);
      font-size: 12px;
      font-weight: 750;
      letter-spacing: .14em;
      text-transform: uppercase;
    }
    h1 { margin: 6px 0 5px; font-size: clamp(28px, 4vw, 48px); letter-spacing: -.04em; }
    h2 { margin: 0; font-size: 19px; letter-spacing: -.015em; }
    p { margin: 0; }
    .subtitle, .timestamp, .note { color: var(--muted); }
    .timestamp { text-align: right; font-variant-numeric: tabular-nums; }
    .summary {
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 12px;
      margin-bottom: 18px;
    }
    .qualification-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 10px;
      margin-top: 14px;
    }
    .qualification {
      border: 1px solid var(--line);
      border-radius: 12px;
      background: rgba(8, 16, 24, .32);
      padding: 13px 14px;
    }
    .qualification-name { font-weight: 700; }
    .qualification-detail { color: var(--muted); font-size: 12px; margin-top: 3px; }
    .qualification-status { margin-top: 7px; font-size: 12px; font-weight: 750; }
    .metric, .panel {
      border: 1px solid var(--line);
      background: linear-gradient(145deg, rgba(21, 37, 52, .96), rgba(13, 25, 35, .96));
      box-shadow: 0 18px 50px rgba(0, 0, 0, .18);
    }
    .metric { border-radius: 14px; padding: 17px 18px; min-height: 108px; }
    .metric-label { color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .08em; }
    .metric-value { margin-top: 7px; font-size: 27px; font-weight: 760; font-variant-numeric: tabular-nums; }
    .metric-detail { color: var(--muted); font-size: 12px; margin-top: 2px; }
    .charts { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-top: 18px; }
    .panel { border-radius: 16px; padding: 20px; overflow: hidden; }
    .panel-head { display: flex; justify-content: space-between; gap: 18px; align-items: start; margin-bottom: 12px; }
    .note { font-size: 12px; max-width: 62ch; margin-top: 5px; }
    .chart { min-height: 390px; }
    svg { display: block; width: 100%; height: auto; overflow: visible; }
    .grid-line { stroke: var(--line); stroke-width: 1; opacity: .72; }
    .axis-label { fill: var(--muted); font-size: 11px; }
    .point { stroke: var(--panel); stroke-width: 3; transition: r .15s ease; }
    .point:hover { r: 7; }
    .legend { display: flex; flex-wrap: wrap; gap: 14px; margin: 7px 0 0 54px; color: var(--muted); font-size: 12px; }
    .legend span { display: inline-flex; align-items: center; gap: 6px; }
    .swatch { width: 16px; height: 3px; border-radius: 999px; }
    .table-panel { margin-top: 18px; padding: 0; }
    .table-title { padding: 20px 20px 13px; }
    .table-wrap { overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
    th, td { padding: 12px 14px; border-top: 1px solid var(--line); text-align: right; white-space: nowrap; }
    th { color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: .06em; background: rgba(8, 16, 24, .35); }
    th:first-child, td:first-child { text-align: left; padding-left: 20px; }
    tbody tr:hover { background: rgba(87, 168, 255, .045); }
    .ok { color: var(--cyan); }
    .fail { color: var(--red); }
    footer { color: var(--muted); font-size: 12px; margin-top: 16px; }
    code { color: #bce8ff; }
    @media (max-width: 1040px) {
      .summary { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .charts { grid-template-columns: 1fr; }
    }
    @media (max-width: 620px) {
      main { width: min(100% - 20px, 1480px); padding-top: 20px; }
      header { display: block; }
      .timestamp { text-align: left; margin-top: 12px; }
      .summary { grid-template-columns: 1fr; }
      .panel { padding: 14px; }
    }
  </style>
</head>
<body>
<main>
  <header>
    <div>
      <div class="eyebrow">DGX Spark · vLLM serving benchmark</div>
      <h1>Laguna performance</h1>
      <p class="subtitle" id="subtitle"></p>
    </div>
    <div class="timestamp" id="timestamp"></div>
  </header>

  <section class="summary" id="summary"></section>

  <section class="panel" id="qualification-panel">
    <div class="panel-head">
      <div>
        <h2>Correctness qualification</h2>
        <p class="note">Independent gates remain separate from performance so throughput cannot hide a correctness regression.</p>
      </div>
    </div>
    <div class="qualification-grid" id="qualification-grid"></div>
  </section>

  <section class="charts">
    <article class="panel">
      <div class="panel-head">
        <div>
          <h2>Effective prefill throughput</h2>
          <p class="note">Actual server-reported prompt tokens divided by client TTFT. This includes scheduling and first-token overhead, so it is an end-to-end prefill indicator rather than kernel-only throughput.</p>
        </div>
      </div>
      <div class="chart" id="prefill-chart"></div>
    </article>

    <article class="panel">
      <div class="panel-head">
        <div>
          <h2>Generation speed</h2>
          <p class="note">Steady decode speed is <code>1000 / mean TPOT ms</code>. Aggregate output throughput includes TTFT and therefore falls for long prompts with short outputs.</p>
        </div>
      </div>
      <div class="chart" id="tokens-chart"></div>
    </article>
  </section>

  <section class="panel table-panel">
    <div class="table-title">
      <h2>Benchmark cells</h2>
      <p class="note">All token counts below use the API's server-reported usage.</p>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Input target</th>
            <th>Actual input</th>
            <th>Output</th>
            <th>Concurrency</th>
            <th>Effective prefill</th>
            <th>Mean TTFT</th>
            <th>P95 TTFT</th>
            <th>Decode</th>
            <th>Output throughput</th>
            <th>DFlash accepted</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody id="results-body"></tbody>
      </table>
    </div>
  </section>

  <footer id="footer"></footer>
</main>

<script>
const report = __REPORT_DATA__;
const rows = report.rows;
const qualifications = report.qualifications || [];
const colors = ["#43d6c5", "#57a8ff", "#b88cff", "#ffae57", "#ff6b73", "#80d980"];

const finite = value => Number.isFinite(value);
const compact = value => {
  if (!finite(value)) return "—";
  if (Math.abs(value) >= 1000000) return `${(value / 1000000).toFixed(value >= 10000000 ? 0 : 1)}M`;
  if (Math.abs(value) >= 1000) return `${(value / 1000).toFixed(value >= 10000 ? 0 : 1)}K`;
  return Math.round(value).toString();
};
const number = (value, digits = 1) =>
  finite(value) ? value.toLocaleString(undefined, {maximumFractionDigits: digits}) : "—";
const escapeHtml = value => String(value)
  .replaceAll("&", "&amp;")
  .replaceAll("<", "&lt;")
  .replaceAll(">", "&gt;")
  .replaceAll('"', "&quot;")
  .replaceAll("'", "&#039;");
const maxOf = key => Math.max(...rows.map(row => row[key]).filter(finite), 0);
const bestRow = key => rows.filter(row => finite(row[key])).sort((a, b) => b[key] - a[key])[0];

document.getElementById("subtitle").textContent =
  `${report.model} · ${report.profile} profile · ${report.cells} test cells`;
document.getElementById("timestamp").textContent =
  `Generated ${new Date(report.generatedAt).toLocaleString()}`;

const promptMin = Math.min(...rows.map(row => row.targetInput).filter(finite));
const promptMax = Math.max(...rows.map(row => row.targetInput).filter(finite));
const peakPrefill = bestRow("effectivePrefillTps");
const peakDecode = bestRow("decodeTps");
const peakOutput = bestRow("outputThroughput");

const cards = [
  ["Prompt range", `${compact(promptMin)} → ${compact(promptMax)}`, "synthetic input target"],
  ["Peak prefill", `${number(peakPrefill?.effectivePrefillTps)} tok/s`, peakPrefill ? `${compact(peakPrefill.targetInput)} input tokens` : ""],
  ["Peak decode", `${number(peakDecode?.decodeTps)} tok/s`, peakDecode ? `${compact(peakDecode.targetInput)} input tokens` : ""],
  ["Peak output throughput", `${number(peakOutput?.outputThroughput)} tok/s`, peakOutput ? `${compact(peakOutput.targetInput)} input tokens` : ""],
  ["Run health", report.failedCells === 0 ? "All passed" : `${report.failedCells} failed`, `${rows.reduce((sum, row) => sum + (row.completed || 0), 0)} requests completed`],
];
document.getElementById("summary").innerHTML = cards.map(([label, value, detail]) => `
  <article class="metric">
    <div class="metric-label">${label}</div>
    <div class="metric-value">${value}</div>
    <div class="metric-detail">${detail}</div>
  </article>
`).join("");

if (qualifications.length) {
  document.getElementById("qualification-grid").innerHTML = qualifications.map(item => `
    <article class="qualification">
      <div class="qualification-name">${escapeHtml(item.label)}</div>
      <div class="qualification-detail">${escapeHtml(item.detail)}</div>
      <div class="qualification-status ${item.passed ? "ok" : "fail"}">${item.passed ? "PASS" : "FAIL"}</div>
    </article>
  `).join("");
} else {
  document.getElementById("qualification-panel").hidden = true;
}

function lineChart(elementId, series, yUnit) {
  const host = document.getElementById(elementId);
  const activeSeries = series.filter(item => item.values.some(point => finite(point.value)));
  const allPoints = activeSeries.flatMap(item => item.values).filter(point => finite(point.x) && finite(point.value));
  if (!allPoints.length) {
    host.textContent = "No data available.";
    return;
  }

  const width = 920, height = 390;
  const margin = {top: 22, right: 26, bottom: 70, left: 72};
  const plotW = width - margin.left - margin.right;
  const plotH = height - margin.top - margin.bottom;
  const xs = [...new Set(allPoints.map(point => point.x))].sort((a, b) => a - b);
  const xMin = Math.log2(Math.max(1, Math.min(...xs)));
  const xMax = Math.log2(Math.max(2, Math.max(...xs)));
  const yMaxRaw = Math.max(...allPoints.map(point => point.value), 1);
  const yMax = yMaxRaw * 1.12;
  const xPos = value => margin.left + ((Math.log2(Math.max(1, value)) - xMin) / Math.max(.001, xMax - xMin)) * plotW;
  const yPos = value => margin.top + plotH - (value / yMax) * plotH;

  const grid = [];
  for (let step = 0; step <= 5; step++) {
    const value = yMax * step / 5;
    const y = yPos(value);
    grid.push(`<line class="grid-line" x1="${margin.left}" x2="${width - margin.right}" y1="${y}" y2="${y}"/>`);
    grid.push(`<text class="axis-label" x="${margin.left - 10}" y="${y + 4}" text-anchor="end">${number(value, value < 10 ? 1 : 0)}</text>`);
  }
  const xLabels = xs.map(value => `
    <line class="grid-line" x1="${xPos(value)}" x2="${xPos(value)}" y1="${margin.top}" y2="${margin.top + plotH}" opacity=".24"/>
    <text class="axis-label" x="${xPos(value)}" y="${margin.top + plotH + 25}" text-anchor="middle">${compact(value)}</text>
  `).join("");

  const paths = activeSeries.map((item, index) => {
    const points = item.values.filter(point => finite(point.x) && finite(point.value)).sort((a, b) => a.x - b.x);
    const d = points.map((point, pointIndex) => `${pointIndex ? "L" : "M"} ${xPos(point.x)} ${yPos(point.value)}`).join(" ");
    const circles = points.map(point => `
      <circle class="point" cx="${xPos(point.x)}" cy="${yPos(point.value)}" r="5" fill="${item.color || colors[index % colors.length]}">
        <title>${item.name}: ${number(point.value, 2)} ${yUnit} · ${number(point.x, 0)} input tokens</title>
      </circle>
    `).join("");
    return `<path d="${d}" fill="none" stroke="${item.color || colors[index % colors.length]}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" ${item.dashed ? 'stroke-dasharray="8 7"' : ""}/>${circles}`;
  }).join("");

  const legend = activeSeries.map((item, index) => `
    <span><i class="swatch" style="background:${item.color || colors[index % colors.length]}"></i>${item.name}</span>
  `).join("");

  host.innerHTML = `
    <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${yUnit} by prompt size">
      ${grid.join("")}
      ${xLabels}
      ${paths}
      <text class="axis-label" x="${margin.left + plotW / 2}" y="${height - 9}" text-anchor="middle">Input tokens · logarithmic scale</text>
      <text class="axis-label" transform="translate(16 ${margin.top + plotH / 2}) rotate(-90)" text-anchor="middle">${yUnit}</text>
    </svg>
    <div class="legend">${legend}</div>
  `;
}

const concurrencies = [...new Set(rows.map(row => row.concurrency))].sort((a, b) => a - b);
const prefillSeries = concurrencies.map((concurrency, index) => ({
  name: `Effective prefill · c${concurrency}`,
  color: colors[index % colors.length],
  values: rows.filter(row => row.concurrency === concurrency).map(row => ({x: row.targetInput, value: row.effectivePrefillTps})),
}));
lineChart("prefill-chart", prefillSeries, "prompt tokens/s");

const tokenSeries = [];
concurrencies.forEach((concurrency, index) => {
  const matching = rows.filter(row => row.concurrency === concurrency);
  tokenSeries.push({
    name: `Steady decode · c${concurrency}`,
    color: colors[(index * 2 + 2) % colors.length],
    values: matching.map(row => ({x: row.targetInput, value: row.decodeTps})),
  });
  tokenSeries.push({
    name: `Aggregate output · c${concurrency}`,
    color: colors[(index * 2 + 3) % colors.length],
    dashed: true,
    values: matching.map(row => ({x: row.targetInput, value: row.outputThroughput})),
  });
});
lineChart("tokens-chart", tokenSeries, "tokens/s");

document.getElementById("results-body").innerHTML = rows.map(row => {
  const passed = row.failed === 0 && row.completed > 0;
  return `
    <tr>
      <td>${number(row.targetInput, 0)}</td>
      <td>${number(row.actualInput, 0)}</td>
      <td>${number(row.actualOutput, 0)}</td>
      <td>${number(row.concurrency, 0)}</td>
      <td>${number(row.effectivePrefillTps)} tok/s</td>
      <td>${number(row.meanTtftMs)} ms</td>
      <td>${number(row.p95TtftMs)} ms</td>
      <td>${number(row.decodeTps)} tok/s</td>
      <td>${number(row.outputThroughput)} tok/s</td>
      <td>${number(row.specAcceptanceRate)}%</td>
      <td class="${passed ? "ok" : "fail"}">${passed ? "PASS" : "FAIL"}</td>
    </tr>
  `;
}).join("");

document.getElementById("footer").textContent =
  `Context limit: ${report.maxContext.toLocaleString()} tokens · Source files: ${rows.map(row => row.source).join(", ")}`;
</script>
</body>
</html>
"""

    output_html = template.replace("__REPORT_DATA__", report_json)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(output_html, encoding="utf-8")
    print(args.output)


if __name__ == "__main__":
    main()
