#!/usr/bin/env python3
"""Generate an HTML report from desc_loop.py output.

Takes the JSON output from desc_loop.py and generates a visual HTML report
showing each description attempt with check/x for each test case.
Distinguishes between train and test queries."""

import argparse
import html
import json
import sys
from pathlib import Path

from scripts.report.formatting import _choose_best_history_entry, _pct, _word_diff_html
from scripts.report.review import generate_eval_review_html

__all__ = ["generate_eval_review_html", "generate_html"]


_DESC_REPORT_TEMPLATE = Path(__file__).resolve().parent.parent / "eval-viewer" / "desc_report.html"


def generate_html(data: dict, auto_refresh: bool = False, skill_name: str = "") -> str:
    """Generate HTML report from loop output data. If auto_refresh is True, adds a meta refresh tag."""
    history = data.get("history", [])
    holdout = data.get("holdout", 0)
    title_prefix = html.escape(skill_name + " \u2014 ") if skill_name else ""

    # Get all unique queries from train and test sets, with should_trigger info
    train_queries: list[dict] = []
    test_queries: list[dict] = []
    if history:
        for r in history[0].get("train_results", history[0].get("results", [])):
            train_queries.append({"query": r["query"], "should_trigger": r.get("should_trigger", True)})
        if history[0].get("test_results"):
            for r in history[0].get("test_results", []):
                test_queries.append({"query": r["query"], "should_trigger": r.get("should_trigger", True)})

    # Best row for both highlighting and analysis
    best_entry = _choose_best_history_entry(history)
    best_iter = best_entry.get("iteration") if best_entry else None

    # Beginner-focused AI analysis summary (heuristic, deterministic)
    analysis_headline = "No evaluation data yet"
    analysis_note = "Run optimization to generate interpretation."
    positives_total = 0
    negatives_total = 0
    positives_failed = 0
    negatives_failed = 0
    recommendation_lines: list[str] = []
    next_actions: list[str] = []

    # --- KPI computation ---
    def _compute_kpis(entry: dict | None) -> dict:
        """Compute classification KPIs from a history entry."""
        if not entry:
            return {}
        all_combined = (entry.get("train_results", entry.get("results", [])) or []) + (entry.get("test_results") or [])
        # Exclude queries that had any timeouts — their results are unreliable
        combined = [r for r in all_combined if r.get("timeouts", 0) == 0]
        if not combined:
            return {}
        # TP/FP/TN/FN based on pass/fail and should_trigger
        tp = sum(1 for r in combined if r.get("should_trigger") and r.get("pass"))
        fn = sum(1 for r in combined if r.get("should_trigger") and not r.get("pass"))
        tn = sum(1 for r in combined if not r.get("should_trigger") and r.get("pass"))
        fp = sum(1 for r in combined if not r.get("should_trigger") and not r.get("pass"))
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
        specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0
        # Train-Test gap (also excluding timed-out queries)
        train_r = [r for r in (entry.get("train_results", entry.get("results", [])) or []) if r.get("timeouts", 0) == 0]
        test_r = [r for r in (entry.get("test_results") or []) if r.get("timeouts", 0) == 0]
        def _acc(results: list[dict]) -> float:
            if not results:
                return 0.0
            return sum(1 for r in results if r.get("pass")) / len(results)
        train_acc = _acc(train_r)
        test_acc = _acc(test_r)
        train_test_gap = train_acc - test_acc if test_r else 0.0
        # Trigger consistency: % of queries with trigger_rate 0% or 100%
        stable = sum(1 for r in combined if r.get("trigger_rate", 0) in (0.0, 1.0))
        consistency = stable / len(combined) if combined else 0.0
        return {
            "tp": tp, "fn": fn, "tn": tn, "fp": fp,
            "precision": precision, "recall": recall, "f1": f1,
            "specificity": specificity,
            "train_acc": train_acc, "test_acc": test_acc,
            "train_test_gap": train_test_gap,
            "consistency": consistency,
        }

    first_entry = history[0] if history else None
    kpi_original = _compute_kpis(first_entry)
    kpi_best = _compute_kpis(best_entry)
    if best_entry:
      # Exclude queries with timeouts from analysis — their results are unreliable
      combined_results = [r for r in
        (best_entry.get("train_results", best_entry.get("results", [])) or []) + (best_entry.get("test_results") or [])
        if r.get("timeouts", 0) == 0]
      positives = [r for r in combined_results if r.get("should_trigger", True)]
      negatives = [r for r in combined_results if not r.get("should_trigger", True)]
      positives_total = len(positives)
      negatives_total = len(negatives)
      positives_failed = sum(1 for r in positives if not r.get("pass", False))
      negatives_failed = sum(1 for r in negatives if not r.get("pass", False))

      # Use KPIs to drive analysis
      recall = kpi_best.get("recall", 0.0)
      precision = kpi_best.get("precision", 0.0)
      f1 = kpi_best.get("f1", 0.0)
      consistency = kpi_best.get("consistency", 0.0)
      gap = kpi_best.get("train_test_gap", 0.0)

      if recall < 0.4 and precision >= 0.8:
        analysis_headline = "Low recall — model is under-triggering"
        analysis_note = f"Precision is strong ({precision*100:.0f}%) but recall is only {recall*100:.0f}%. The skill stays silent on most valid prompts."
        recommendation_lines.append("Broaden inclusion language: add concrete intent words, method names, and troubleshooting verbs that appear in missed prompts.")
        next_actions.append("Add explicit trigger phrases from failed positive queries into the description (e.g. SDK method names, error patterns).")
      elif precision < 0.6 and recall >= 0.5:
        analysis_headline = "Low precision — model is over-triggering"
        analysis_note = f"Recall is acceptable ({recall*100:.0f}%) but precision is only {precision*100:.0f}%. The skill fires on out-of-scope prompts."
        recommendation_lines.append("Tighten exclusion rules and explicitly name nearby technologies that should NOT trigger this skill.")
        next_actions.append("Add explicit DO NOT USE FOR clauses naming the technologies that caused false positives.")
      elif f1 < 0.5:
        analysis_headline = "Low F1 — both recall and precision need work"
        analysis_note = f"F1={f1*100:.0f}% (Precision={precision*100:.0f}%, Recall={recall*100:.0f}%). The description needs broader trigger language AND tighter boundaries."
        recommendation_lines.append("Refine both inclusion and exclusion clauses in the description.")
        next_actions.append("Expand trigger keywords for missed positives while adding exclusion clauses for false positives.")
      else:
        analysis_headline = "Good classification performance"
        analysis_note = f"F1={f1*100:.0f}% with balanced precision ({precision*100:.0f}%) and recall ({recall*100:.0f}%)."
        recommendation_lines.append("Performance is solid. Fine-tune edge cases or expand the eval set for further validation.")
        next_actions.append("Validate with a fresh holdout set to ensure generalization.")

      if consistency < 0.75:
        recommendation_lines.append(f"Trigger consistency is low ({consistency*100:.0f}%). Some queries give inconsistent results across runs — consider more deterministic phrasing.")
        next_actions.append("Reduce ambiguity in the description: use precise terms instead of broad categories.")

      if abs(gap) > 0.15:
        direction = "overfitting (train > test)" if gap > 0 else "under-performing on train set"
        recommendation_lines.append(f"Train-test gap is {gap*100:+.0f}pp ({direction}). The description may be tuned too closely to train queries.")
        next_actions.append("Broaden the description to generalize beyond the train set phrasing.")

      if str(data.get("exit_reason", "")).startswith("plateau"):
        next_actions.append("Break plateau by adding new positive prompts covering missing intents.")
      else:
        next_actions.append("After selecting the best description, validate with a fresh holdout set to ensure the improvement generalizes.")

    while len(next_actions) < 3:
      next_actions.append("Re-run optimization after each description change and compare train/test deltas before applying updates.")

    next_actions = next_actions[:3]

    refresh_tag = '    <meta http-equiv="refresh" content="5">\n' if auto_refresh else ""
    template = _DESC_REPORT_TEMPLATE.read_text()
    template = template.replace("__REFRESH_TAG__", refresh_tag)
    template = template.replace("__TITLE_PREFIX__", title_prefix)

    html_parts: list[str] = []

    # Summary section
    best_test_score = data.get('best_test_score')
    best_train_score = data.get('best_train_score')
    orig_desc = data.get('original_description', 'N/A')
    best_desc = data.get('best_description', 'N/A')
    diff_html = _word_diff_html(orig_desc, best_desc)
    html_parts.append(f"""
    <div class="summary">
        <p><strong>Changes (original → best):</strong></p>
        <div class="diff-view">{diff_html}</div>
        <p><strong>Best Score:</strong> {data.get('best_score', 'N/A')} {'(test)' if best_test_score else '(train)'}</p>
        <p><strong>Iterations:</strong> {data.get('iterations_run', 0)} | <strong>Train:</strong> {data.get('train_size', '?')} | <strong>Test:</strong> {data.get('test_size', '?')}</p>
    </div>
""")

    # AI interpretation panel for beginners
    html_parts.append(f"""
    <div class="analysis">
        <h2>AI Analysis</h2>
        <p class="lead"><strong>{html.escape(analysis_headline)}.</strong> {html.escape(analysis_note)}</p>
        <div class="analysis-grid">
            <div class="analysis-card">
                <div class="label">Positive Prompts Failed</div>
                <div class="value">{positives_failed}/{positives_total} ({_pct(positives_failed, positives_total)})</div>
            </div>
            <div class="analysis-card">
                <div class="label">Negative Prompts Failed</div>
                <div class="value">{negatives_failed}/{negatives_total} ({_pct(negatives_failed, negatives_total)})</div>
            </div>
            <div class="analysis-card">
                <div class="label">Best Iteration</div>
                <div class="value">{best_iter if best_iter is not None else 'n/a'}</div>
            </div>
        </div>
""")

    # KPI metrics panel
    if kpi_best:
        def _fmt(v: float) -> str:
            return f"{v * 100:.0f}%"
        def _delta_badge(orig: float, best: float) -> str:
            diff = best - orig
            if abs(diff) < 0.005:
                return ""
            color = "#788c5d" if diff > 0 else "#c44"
            arrow = "↑" if diff > 0 else "↓"
            return f' <span style="font-size:0.75rem;color:{color};">{arrow}{abs(diff)*100:.0f}pp</span>'

        html_parts.append(f"""
        <h3 style="margin-top:14px;">Key Metrics (best iteration)</h3>
        <div class="analysis-grid">
            <div class="analysis-card">
                <div class="label">F1 Score</div>
                <div class="value">{_fmt(kpi_best['f1'])}{_delta_badge(kpi_original.get('f1', 0), kpi_best['f1'])}</div>
            </div>
            <div class="analysis-card">
                <div class="label">Precision</div>
                <div class="value">{_fmt(kpi_best['precision'])}{_delta_badge(kpi_original.get('precision', 0), kpi_best['precision'])}</div>
            </div>
            <div class="analysis-card">
                <div class="label">Recall</div>
                <div class="value">{_fmt(kpi_best['recall'])}{_delta_badge(kpi_original.get('recall', 0), kpi_best['recall'])}</div>
            </div>
            <div class="analysis-card">
                <div class="label">Specificity</div>
                <div class="value">{_fmt(kpi_best['specificity'])}{_delta_badge(kpi_original.get('specificity', 0), kpi_best['specificity'])}</div>
            </div>
            <div class="analysis-card">
                <div class="label">Train-Test Gap</div>
                <div class="value">{kpi_best['train_test_gap']*100:+.0f}pp</div>
            </div>
            <div class="analysis-card">
                <div class="label">Trigger Consistency</div>
                <div class="value">{_fmt(kpi_best['consistency'])}{_delta_badge(kpi_original.get('consistency', 0), kpi_best['consistency'])}</div>
            </div>
            <div class="analysis-card">
                <div class="label">Net F1 Improvement</div>
                <div class="value">{(kpi_best['f1'] - kpi_original.get('f1', 0))*100:+.0f}pp</div>
            </div>
        </div>
""")

    html_parts.append("""        <ul>
""")
    for line in recommendation_lines:
        html_parts.append(f"            <li>{html.escape(line)}</li>\n")
    html_parts.append("""        </ul>
      <h3>Next 3 Actions</h3>
      <ol class="next-actions">
  """)
    for action in next_actions:
      html_parts.append(f"            <li>{html.escape(action)}</li>\n")
    html_parts.append("""        </ol>
    </div>
""")

    # Legend explaining the table layout
    html_parts.append("""
    <div class="analysis" style="padding:12px 15px;">
        <h2 style="font-size:0.88rem; margin-bottom:8px;">Legend</h2>
        <div style="display:flex; flex-wrap:wrap; gap:16px; font-size:0.82rem; color:#6b6a62; line-height:1.6;">
            <span><span style="display:inline-block;width:14px;height:14px;background:#4a6830;border-radius:3px;vertical-align:middle;margin-right:4px;"></span> <strong>SHOULD TRIGGER</strong> — skill should activate for these queries</span>
            <span><span style="display:inline-block;width:14px;height:14px;background:#8b2020;border-radius:3px;vertical-align:middle;margin-right:4px;"></span> <strong>SHOULD NOT TRIGGER</strong> — skill should stay silent for these queries</span>
            <span><span style="display:inline-block;width:14px;height:14px;background:#f0f5ea;border:1px solid #d4dfc7;border-radius:3px;vertical-align:middle;margin-right:4px;"></span> <strong>✓ Pass</strong> — correct behavior (triggered when it should, or stayed silent when it should)</span>
            <span><span style="display:inline-block;width:14px;height:14px;background:#fceaea;border:1px solid #ebc8c8;border-radius:3px;vertical-align:middle;margin-right:4px;"></span> <strong>✗ Fail</strong> — incorrect behavior</span>
            <span><span style="display:inline-block;padding:1px 5px;background:#141413;color:#6a9bcc;border-radius:3px;font-size:9px;vertical-align:middle;margin-right:4px;">[test]</span> <strong>Holdout</strong> — queries not seen by the optimizer (measures generalization)</span>
            <span><strong style="color:#788c5d;">↑</strong> improved vs previous iteration &nbsp; <strong style="color:#c44;">↓</strong> worsened vs previous iteration</span>
        </div>
    </div>
""")

    # --- Progress chart (inline SVG) ---
    if len(history) >= 2:
        chart_w, chart_h = 480, 160
        pad_l, pad_r, pad_t, pad_b = 38, 16, 20, 28
        plot_w = chart_w - pad_l - pad_r
        plot_h = chart_h - pad_t - pad_b

        # Compute accuracy ratios per iteration
        chart_points: list[dict] = []
        for h in history:
            tr = h.get("train_results", h.get("results", [])) or []
            te = h.get("test_results") or []
            def _ratio(results: list[dict]) -> float:
                correct = total = 0
                for r in results:
                    runs = r.get("runs", 0)
                    triggers = r.get("triggers", 0)
                    total += runs
                    if r.get("should_trigger", True):
                        correct += triggers
                    else:
                        correct += runs - triggers
                return correct / total if total > 0 else 0.0
            chart_points.append({"train": _ratio(tr), "test": _ratio(te)})

        n = len(chart_points)
        x_step = plot_w / max(n - 1, 1)

        def _y(ratio: float) -> float:
            return pad_t + plot_h * (1 - ratio)

        def _x(i: int) -> float:
            return pad_l + i * x_step

        # Build polyline points
        train_pts = " ".join(f"{_x(i):.1f},{_y(p['train']):.1f}" for i, p in enumerate(chart_points))
        test_pts = " ".join(f"{_x(i):.1f},{_y(p['test']):.1f}" for i, p in enumerate(chart_points))

        # Y-axis labels
        y_labels = ""
        for pct in (0, 25, 50, 75, 100):
            y = _y(pct / 100)
            y_labels += f'<text x="{pad_l - 6}" y="{y + 3}" text-anchor="end" font-size="9" fill="#b0aea5">{pct}%</text>'
            y_labels += f'<line x1="{pad_l}" x2="{chart_w - pad_r}" y1="{y}" y2="{y}" stroke="#e8e6dc" stroke-width="0.5"/>'

        # X-axis labels (iteration numbers)
        x_labels = ""
        for i, p in enumerate(chart_points):
            x_labels += f'<text x="{_x(i)}" y="{chart_h - 6}" text-anchor="middle" font-size="9" fill="#b0aea5">{i + 1}</text>'

        # Dots
        train_dots = "".join(f'<circle cx="{_x(i):.1f}" cy="{_y(p["train"]):.1f}" r="3.5" fill="#788c5d"/>' for i, p in enumerate(chart_points))
        test_dots = "".join(f'<circle cx="{_x(i):.1f}" cy="{_y(p["test"]):.1f}" r="3.5" fill="#6a9bcc"/>' for i, p in enumerate(chart_points))

        html_parts.append(f"""
    <div class="analysis" style="padding:12px 15px;">
        <h2 style="font-size:0.88rem; margin-bottom:8px;">Progress</h2>
        <svg width="{chart_w}" height="{chart_h}" style="display:block;margin:0 auto;" xmlns="http://www.w3.org/2000/svg">
            {y_labels}
            {x_labels}
            <polyline points="{train_pts}" fill="none" stroke="#788c5d" stroke-width="2" stroke-linejoin="round"/>
            <polyline points="{test_pts}" fill="none" stroke="#6a9bcc" stroke-width="2" stroke-dasharray="4,3" stroke-linejoin="round"/>
            {train_dots}
            {test_dots}
            <text x="{chart_w - pad_r}" y="{pad_t - 6}" text-anchor="end" font-size="9" fill="#788c5d">● Train</text>
            <text x="{chart_w - pad_r - 52}" y="{pad_t - 6}" text-anchor="end" font-size="9" fill="#6a9bcc">┄ Test</text>
            <text x="{chart_w / 2}" y="{chart_h}" text-anchor="middle" font-size="9" fill="#b0aea5">Iteration</text>
        </svg>
    </div>
""")

    # Sort queries into groups: should_trigger first, then should_not_trigger
    # Within each group, train queries first, then test queries
    train_positive = [q for q in train_queries if q["should_trigger"]]
    train_negative = [q for q in train_queries if not q["should_trigger"]]
    test_positive = [q for q in test_queries if q["should_trigger"]]
    test_negative = [q for q in test_queries if not q["should_trigger"]]

    # Ordered column list: [positives (train then test), negatives (train then test)]
    ordered_columns: list[dict] = []
    for q in train_positive:
        ordered_columns.append({**q, "set": "train"})
    for q in test_positive:
        ordered_columns.append({**q, "set": "test"})
    for q in train_negative:
        ordered_columns.append({**q, "set": "train"})
    for q in test_negative:
        ordered_columns.append({**q, "set": "test"})

    n_positive = len(train_positive) + len(test_positive)
    n_negative = len(train_negative) + len(test_negative)

    # Table header with group spanning rows
    html_parts.append("""
    <div class="table-container">
    <table>
        <thead>
            <tr>
                <th class="group-meta" rowspan="2">Iter</th>
                <th class="group-meta" rowspan="2">Train</th>
                <th class="group-meta" rowspan="2">Test</th>
                <th class="group-meta" rowspan="2">Description</th>
""")
    if n_positive:
        html_parts.append(f'                <th class="group-header group-trigger" colspan="{n_positive}">SHOULD TRIGGER \u2714</th>\n')
    if n_negative:
        html_parts.append(f'                <th class="group-header group-no-trigger" colspan="{n_negative}">SHOULD NOT TRIGGER \u2718</th>\n')
    html_parts.append("""            </tr>
            <tr>
""")

    # Second header row: individual query names
    for col in ordered_columns:
        test_cls = ' class="test-marker"' if col["set"] == "test" else ''
        label = html.escape(col["query"])
        set_badge = f'<br><span style="font-size:9px;color:#6a9bcc">[test]</span>' if col["set"] == "test" else ""
        html_parts.append(f'                <th{test_cls}>{label}{set_badge}</th>\n')

    html_parts.append("""            </tr>
        </thead>
        <tbody>
""")

    # Add rows for each iteration
    prev_train_ratio: float | None = None
    prev_test_ratio: float | None = None
    for h in history:
        iteration = h.get("iteration", "?")
        train_passed = h.get("train_passed", h.get("passed", 0))
        train_total = h.get("train_total", h.get("total", 0))
        test_passed = h.get("test_passed")
        test_total = h.get("test_total")
        description = h.get("description", "")
        train_results = h.get("train_results", h.get("results", [])) or []
        test_results = h.get("test_results") or []

        # Create lookups for results by query
        train_by_query = {r["query"]: r for r in train_results}
        test_by_query = {r["query"]: r for r in test_results} if test_results else {}

        # Compute aggregate correct/total runs across all retries
        def aggregate_runs(results: list[dict]) -> tuple[int, int]:
            correct = 0
            total = 0
            for r in results:
                runs = r.get("runs", 0)
                triggers = r.get("triggers", 0)
                total += runs
                if r.get("should_trigger", True):
                    correct += triggers
                else:
                    correct += runs - triggers
            return correct, total

        train_correct, train_runs = aggregate_runs(train_results)
        test_correct, test_runs = aggregate_runs(test_results)

        # Compute ratios for delta comparison
        train_ratio = train_correct / train_runs if train_runs > 0 else 0.0
        test_ratio = test_correct / test_runs if test_runs > 0 else 0.0

        # Determine score classes based on delta from previous iteration
        def delta_class(current: float, prev: float | None) -> str:
            if prev is None:
                return "score-ok"  # baseline, no comparison
            if current > prev:
                return "score-good"
            elif current < prev:
                return "score-bad"
            return "score-ok"

        def delta_arrow(current: float, prev: float | None) -> str:
            if prev is None:
                return ""
            if current > prev:
                return " ↑"
            elif current < prev:
                return " ↓"
            return ""

        train_class = delta_class(train_ratio, prev_train_ratio)
        test_class = delta_class(test_ratio, prev_test_ratio)
        train_arrow = delta_arrow(train_ratio, prev_train_ratio)
        test_arrow = delta_arrow(test_ratio, prev_test_ratio)

        row_class = "best-row" if iteration == best_iter else ""

        html_parts.append(f"""            <tr class="{row_class}">
                <td>{iteration}</td>
                <td><span class="score {train_class}">{train_correct}/{train_runs}{train_arrow}</span></td>
                <td><span class="score {test_class}">{test_correct}/{test_runs}{test_arrow}</span></td>
                <td class="description">{html.escape(description)}</td>
""")

        # Update previous ratios for next iteration
        prev_train_ratio = train_ratio
        prev_test_ratio = test_ratio

        # Add result cells in grouped column order
        for col in ordered_columns:
            lookup = train_by_query if col["set"] == "train" else test_by_query
            r = lookup.get(col["query"], {})
            did_pass = r.get("pass", False)
            triggers = r.get("triggers", 0)
            runs = r.get("runs", 0)

            icon = "✓" if did_pass else "✗"
            css_class = "pass" if did_pass else "fail"

            html_parts.append(f'                <td class="result {css_class}">{icon}<span class="rate">{triggers}/{runs}</span></td>\n')

        html_parts.append("            </tr>\n")

    html_parts.append("""        </tbody>
    </table>
    </div>
""")

    return template.replace("<!--__DESC_REPORT_BODY__-->", "".join(html_parts))


def main():
    parser = argparse.ArgumentParser(description="Generate HTML report from desc_loop output")
    parser.add_argument("input", help="Path to JSON output from desc_loop.py (or - for stdin)")
    parser.add_argument("-o", "--output", default=None, help="Output HTML file (default: stdout)")
    parser.add_argument("--skill-name", default="", help="Skill name to include in the report title")
    args = parser.parse_args()

    if args.input == "-":
        data = json.load(sys.stdin)
    else:
        data = json.loads(Path(args.input).read_text())

    html_output = generate_html(data, skill_name=args.skill_name)

    if args.output:
        Path(args.output).write_text(html_output)
        print(f"Report written to {args.output}", file=sys.stderr)
    else:
        print(html_output)


if __name__ == "__main__":
    main()
