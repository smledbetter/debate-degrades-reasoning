"""
Generate publication-ready figures from SAA study data.

Reads raw_results.jsonl and corpus.jsonl, produces 6 figures
saved as PNG (300 DPI) and SVG in /home/dev/study-saa/figures/.
"""

import json
import re
import sys
import math
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np
from scipy import stats as sp_stats

# ── Paths ──────────────────────────────────────────────────────────────
BASE = Path(__file__).resolve().parent.parent
RESULTS_FILE = BASE / "results" / "raw_results.jsonl"
CORPUS_FILE = BASE / "data" / "corpus.jsonl"
FIG_DIR = BASE / "figures"
FIG_DIR.mkdir(exist_ok=True)

# Add scripts dir to path for fallacy_taxonomy
sys.path.insert(0, str(BASE / "scripts"))
from fallacy_taxonomy import classify as taxonomy_classify

# ── Style ──────────────────────────────────────────────────────────────
plt.rcParams.update({
    "font.size": 11,
    "axes.titlesize": 13,
    "axes.labelsize": 12,
    "xtick.labelsize": 10,
    "ytick.labelsize": 10,
    "figure.dpi": 100,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "font.family": "sans-serif",
})

# ── Constants ──────────────────────────────────────────────────────────
CONDITION_NAMES = {
    1: "C1:SinglePass", 1.5: "C1.5:MultiPass", 2: "C2:Debate",
    2.5: "C2.5:Warrant", 3: "C3:Argdown", 4: "C4:ArgGated",
    5: "C5:OpusDebate", 5.5: "C5.5:OpusWarrant", 6: "C6:OpusArgdown",
    7: "C7:ArgdownSolo", 8: "C8:Complementary", 9: "C9:Routing",
}

PRICING = {
    "claude-opus-4-6": {"input": 15.0, "output": 75.0},
    "claude-sonnet-4-6": {"input": 3.0, "output": 15.0},
    "mercury-2": {"input": 0.25, "output": 0.75},
}

# Color scheme by condition type
def condition_color(c):
    if c == 1:
        return "#2ca02c"  # green — baseline
    elif c in (1.5, 8, 9):
        return "#1f77b4"  # blue — non-adversarial multi-agent
    elif c in (2, 2.5, 3, 4, 5, 5.5, 6):
        colors = {2: "#d62728", 2.5: "#e45756", 3: "#ff7f0e",
                  4: "#ff9e4a", 5: "#c44e52", 5.5: "#d6616b",
                  6: "#e58606"}
        return colors.get(c, "#d62728")  # red/orange — debate
    elif c == 7:
        return "#9467bd"  # purple — Argdown solo
    return "#7f7f7f"

# ── Data loading ───────────────────────────────────────────────────────

def extract_json(text):
    """Extract JSON from LLM response text (same logic as analyze.py)."""
    if not text:
        return {}
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r'^```(?:json)?\s*\n?', '', cleaned)
        cleaned = re.sub(r'\n?```\s*$', '', cleaned)
    try:
        return json.loads(cleaned)
    except Exception:
        pass
    start = cleaned.find('{')
    if start == -1:
        return {}
    depth = 0
    for i in range(start, len(cleaned)):
        if cleaned[i] == '{':
            depth += 1
        elif cleaned[i] == '}':
            depth -= 1
        if depth == 0:
            try:
                return json.loads(cleaned[start:i+1])
            except Exception:
                return {}
    return {}

def normalize_answer(s):
    s = str(s).lower().strip().rstrip(".")
    mapping = {"true": "yes", "false": "no", "correct": "yes", "incorrect": "no"}
    return mapping.get(s, s)

def load_data():
    results = []
    for line in open(RESULTS_FILE):
        line = line.strip()
        if line:
            try:
                results.append(json.loads(line))
            except Exception:
                pass
    corpus_by_id = {}
    for line in open(CORPUS_FILE):
        ex = json.loads(line)
        corpus_by_id[ex["id"]] = ex
    valid = [r for r in results if not r.get("error")]
    with_response = [r for r in valid if r.get("response_raw")]
    return valid, with_response, corpus_by_id

def binomial_ci(k, n, confidence=0.95):
    """Exact (Clopper-Pearson) binomial confidence interval."""
    if n == 0:
        return 0, 0
    alpha = 1 - confidence
    lo = sp_stats.beta.ppf(alpha / 2, k, n - k + 1) if k > 0 else 0.0
    hi = sp_stats.beta.ppf(1 - alpha / 2, k + 1, n - k) if k < n else 1.0
    return lo, hi

# ── Metric computation ────────────────────────────────────────────────

def compute_detection_accuracy(valid, with_response, corpus_by_id):
    """Returns {condition: (n_correct, n_total, {fallacy_type: (correct, total)})}"""
    out = {}
    for c in [1, 1.5, 2, 2.5, 3, 4, 5, 5.5, 6, 7, 8, 9]:
        if c == 4:
            c_results = [r for r in valid if r.get("condition") == c and r.get("task") == "detect_fallacy"]
        else:
            c_results = [r for r in with_response if r.get("condition") == c and r.get("task") == "detect_fallacy"]
        if not c_results:
            continue
        correct = 0
        total = len(c_results)
        type_stats = defaultdict(lambda: {"det": 0, "n": 0})
        for r in c_results:
            eid = r["example_id"]
            gt = corpus_by_id.get(eid, {})
            gt_label = gt.get("ground_truth_label", "").lower().strip()
            type_stats[gt_label]["n"] += 1
            if r.get("inconclusive"):
                continue
            resp = extract_json(r.get("response_raw", ""))
            if not resp:
                continue
            detected = resp.get("defect_detected", False)
            if isinstance(detected, str):
                detected = detected.lower() == "true"
            if detected:
                correct += 1
                type_stats[gt_label]["det"] += 1
        out[c] = (correct, total, dict(type_stats))
    return out

def compute_logicbench_accuracy(valid, with_response, corpus_by_id):
    """Returns {condition: (n_correct, n_total)}"""
    out = {}
    for c in [1, 1.5, 2, 2.5, 3, 4, 5, 5.5, 6, 7, 8, 9]:
        if c == 4:
            lb = [r for r in valid if r.get("condition") == c and r.get("task") == "answer_question"]
        else:
            lb = [r for r in with_response if r.get("condition") == c and r.get("task") == "answer_question"]
        if not lb:
            continue
        correct = 0
        total = len(lb)
        for r in lb:
            if r.get("inconclusive"):
                continue
            eid = r["example_id"]
            gt = corpus_by_id.get(eid, {})
            gt_answer = normalize_answer(gt.get("ground_truth_answer", ""))
            resp = extract_json(r.get("response_raw", ""))
            pred = normalize_answer(resp.get("answer", ""))
            if pred == gt_answer:
                correct += 1
        out[c] = (correct, total)
    return out

def compute_costs(valid):
    """Returns {condition: total_cost_usd}"""
    costs = defaultdict(float)
    for r in valid:
        c = r.get("condition")
        for call in r.get("calls", []):
            model = call.get("model", "")
            usage = call.get("usage", {})
            inp = usage.get("input_tokens", 0)
            out = usage.get("output_tokens", 0)
            rates = PRICING.get(model, {"input": 0, "output": 0})
            costs[c] += (inp * rates["input"] + out * rates["output"]) / 1_000_000
    return dict(costs)

# ── Figure generators ─────────────────────────────────────────────────

def save(fig, name):
    fig.savefig(FIG_DIR / f"{name}.png", dpi=300)
    fig.savefig(FIG_DIR / f"{name}.svg")
    plt.close(fig)
    print(f"  Saved {name}.png and {name}.svg")

def fig1_detection(det_acc):
    """Horizontal bar chart of LOGIC detection accuracy by condition."""
    items = [(c, cor, tot) for c, (cor, tot, _) in det_acc.items()]
    # Sort by accuracy descending
    items.sort(key=lambda x: x[1] / x[2] if x[2] else 0, reverse=True)

    conditions = [CONDITION_NAMES.get(c, f"C{c}") for c, _, _ in items]
    accs = [100 * cor / tot for _, cor, tot in items]
    ns = [tot for _, _, tot in items]
    colors = [condition_color(c) for c, _, _ in items]

    fig, ax = plt.subplots(figsize=(10, 6))
    y_pos = np.arange(len(conditions))
    bars = ax.barh(y_pos, accs, color=colors, edgecolor="white", height=0.7)

    ax.set_yticks(y_pos)
    ax.set_yticklabels([f"{cond} (n={n})" for cond, n in zip(conditions, ns)])
    ax.set_xlabel("Detection Accuracy (%)")
    ax.set_title("LOGIC Fallacy Detection Accuracy by Condition")
    ax.set_xlim(0, 105)
    ax.invert_yaxis()

    # Baseline reference line (C1)
    c1_acc = 100 * det_acc[1][0] / det_acc[1][1]
    ax.axvline(x=c1_acc, color="#2ca02c", linestyle="--", linewidth=1.2,
               alpha=0.7, label=f"C1 baseline ({c1_acc:.1f}%)")
    ax.legend(loc="lower right", fontsize=10)

    # Labels on bars
    for bar, acc in zip(bars, accs):
        ax.text(bar.get_width() + 0.5, bar.get_y() + bar.get_height() / 2,
                f"{acc:.1f}%", va="center", fontsize=10)

    fig.tight_layout()
    save(fig, "fig1_detection")

def fig2_logicbench(lb_acc):
    """Horizontal bar chart of LogicBench accuracy by condition."""
    # Exclude C4 and C6
    items = [(c, cor, tot) for c, (cor, tot) in lb_acc.items() if c not in (4, 6)]
    items.sort(key=lambda x: x[1] / x[2] if x[2] else 0, reverse=True)

    conditions = [CONDITION_NAMES.get(c, f"C{c}") for c, _, _ in items]
    accs = [100 * cor / tot for _, cor, tot in items]
    ns = [tot for _, _, tot in items]
    colors = [condition_color(c) for c, _, _ in items]

    fig, ax = plt.subplots(figsize=(10, 6))
    y_pos = np.arange(len(conditions))
    bars = ax.barh(y_pos, accs, color=colors, edgecolor="white", height=0.7)

    ax.set_yticks(y_pos)
    ax.set_yticklabels([f"{cond} (n={n})" for cond, n in zip(conditions, ns)])
    ax.set_xlabel("Accuracy (%)")
    ax.set_title("LogicBench Answer Accuracy by Condition")
    ax.set_xlim(0, 105)
    ax.invert_yaxis()

    # Baseline reference
    if 1 in lb_acc:
        c1_acc = 100 * lb_acc[1][0] / lb_acc[1][1]
        ax.axvline(x=c1_acc, color="#2ca02c", linestyle="--", linewidth=1.2,
                   alpha=0.7, label=f"C1 baseline ({c1_acc:.1f}%)")
        ax.legend(loc="lower right", fontsize=10)

    for bar, acc in zip(bars, accs):
        ax.text(bar.get_width() + 0.5, bar.get_y() + bar.get_height() / 2,
                f"{acc:.1f}%", va="center", fontsize=10)

    fig.tight_layout()
    save(fig, "fig2_logicbench")

def fig3_heatmap(det_acc, corpus_by_id):
    """Detection accuracy heatmap by fallacy type x condition."""
    # Get all fallacy types from corpus
    ftypes = sorted(set(
        ex.get("ground_truth_label", "").lower().strip()
        for ex in corpus_by_id.values()
        if ex.get("task") == "detect_fallacy" and ex.get("ground_truth_label")
    ))

    # Conditions to include (skip C4, C6)
    conds = [1, 1.5, 2, 2.5, 3, 5, 7, 8, 9]
    cond_labels = [CONDITION_NAMES.get(c, f"C{c}") for c in conds]

    # Build matrix
    matrix = np.full((len(ftypes), len(conds)), np.nan)
    for j, c in enumerate(conds):
        if c not in det_acc:
            continue
        _, _, type_stats = det_acc[c]
        for i, ft in enumerate(ftypes):
            if ft in type_stats and type_stats[ft]["n"] > 0:
                matrix[i, j] = 100 * type_stats[ft]["det"] / type_stats[ft]["n"]

    fig, ax = plt.subplots(figsize=(12, 8))

    # Custom colormap: red -> yellow -> green
    cmap = mcolors.LinearSegmentedColormap.from_list(
        "rg", ["#d62728", "#ffdd57", "#2ca02c"])
    cmap.set_bad(color="#f0f0f0")

    im = ax.imshow(matrix, cmap=cmap, vmin=0, vmax=100, aspect="auto")

    ax.set_xticks(np.arange(len(cond_labels)))
    ax.set_xticklabels(cond_labels, rotation=45, ha="right", fontsize=10)
    ax.set_yticks(np.arange(len(ftypes)))
    ax.set_yticklabels([ft.title() for ft in ftypes], fontsize=10)
    ax.set_title("Detection Accuracy (%) by Fallacy Type and Condition")

    # Annotate cells
    for i in range(len(ftypes)):
        for j in range(len(conds)):
            val = matrix[i, j]
            if not np.isnan(val):
                text_color = "white" if val < 40 or val > 85 else "black"
                ax.text(j, i, f"{val:.0f}", ha="center", va="center",
                        fontsize=9, color=text_color, fontweight="bold")

    fig.colorbar(im, ax=ax, label="Accuracy (%)", shrink=0.8)
    fig.tight_layout()
    save(fig, "fig3_heatmap")

def fig4_cost_accuracy(det_acc, lb_acc, costs):
    """Cost vs accuracy scatter with Pareto frontier."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))

    def plot_scatter(ax, acc_data, title, ylabel):
        xs, ys, sizes, labels, clrs = [], [], [], [], []
        for c in acc_data:
            if c not in costs or costs[c] == 0:
                continue
            if isinstance(acc_data[c], tuple) and len(acc_data[c]) == 3:
                cor, tot = acc_data[c][0], acc_data[c][1]
            else:
                cor, tot = acc_data[c]
            xs.append(costs[c])
            ys.append(100 * cor / tot)
            sizes.append(tot)
            labels.append(CONDITION_NAMES.get(c, f"C{c}"))
            clrs.append(condition_color(c))

        xs, ys, sizes = np.array(xs), np.array(ys), np.array(sizes)
        # Normalize sizes for plotting
        size_scale = 50 + 200 * (sizes - sizes.min()) / (sizes.max() - sizes.min() + 1)

        ax.scatter(xs, ys, s=size_scale, c=clrs, alpha=0.8, edgecolors="white", linewidth=1)
        ax.set_xscale("log")
        ax.set_xlabel("Cost (USD, log scale)")
        ax.set_ylabel(ylabel)
        ax.set_title(title)

        # Label points
        for x, y, label in zip(xs, ys, labels):
            ax.annotate(label, (x, y), textcoords="offset points",
                        xytext=(5, 5), fontsize=8, alpha=0.9)

        # Pareto frontier: non-dominated points (higher accuracy, lower cost)
        # Sort by cost ascending
        order = np.argsort(xs)
        pareto_x, pareto_y = [], []
        best_y = -1
        for idx in order:
            if ys[idx] > best_y:
                pareto_x.append(xs[idx])
                pareto_y.append(ys[idx])
                best_y = ys[idx]
        if len(pareto_x) > 1:
            ax.plot(pareto_x, pareto_y, "k--", alpha=0.4, linewidth=1,
                    label="Pareto frontier")
            ax.legend(fontsize=9)

    # Detection accuracy scatter
    plot_scatter(ax1, det_acc, "Cost vs Detection Accuracy", "Detection Accuracy (%)")

    # LogicBench scatter (exclude C4, C6)
    lb_filtered = {c: v for c, v in lb_acc.items() if c not in (4, 6)}
    plot_scatter(ax2, lb_filtered, "Cost vs LogicBench Accuracy", "LogicBench Accuracy (%)")

    fig.tight_layout()
    save(fig, "fig4_cost_accuracy")

def fig5_degradation(det_acc, lb_acc):
    """Grouped bar chart: C1 vs C2 vs C5 vs C8 for both tasks."""
    conds = [1, 2, 5, 8]
    cond_labels = [CONDITION_NAMES.get(c, f"C{c}") for c in conds]
    bar_colors = [condition_color(c) for c in conds]

    # Compute detection accuracy and CI
    det_vals, det_lo, det_hi = [], [], []
    for c in conds:
        cor, tot, _ = det_acc[c]
        pct = 100 * cor / tot
        lo, hi = binomial_ci(cor, tot)
        det_vals.append(pct)
        det_lo.append(pct - 100 * lo)
        det_hi.append(100 * hi - pct)

    # Compute LogicBench accuracy and CI
    lb_vals, lb_lo, lb_hi = [], [], []
    for c in conds:
        cor, tot = lb_acc[c]
        pct = 100 * cor / tot
        lo, hi = binomial_ci(cor, tot)
        lb_vals.append(pct)
        lb_lo.append(pct - 100 * lo)
        lb_hi.append(100 * hi - pct)

    fig, ax = plt.subplots(figsize=(10, 6))
    x = np.arange(2)  # two groups
    width = 0.18
    offsets = np.arange(len(conds)) - (len(conds) - 1) / 2

    for i, (c, label, color) in enumerate(zip(conds, cond_labels, bar_colors)):
        vals = [det_vals[i], lb_vals[i]]
        errs = [[det_lo[i], lb_lo[i]], [det_hi[i], lb_hi[i]]]
        bars = ax.bar(x + offsets[i] * width, vals, width, label=label,
                      color=color, edgecolor="white", yerr=errs,
                      capsize=3, error_kw={"linewidth": 1})
        # Value labels
        for bar, val in zip(bars, vals):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2,
                    f"{val:.1f}%", ha="center", va="bottom", fontsize=9)

    ax.set_xticks(x)
    ax.set_xticklabels(["LOGIC Detection", "LogicBench"], fontsize=12)
    ax.set_ylabel("Accuracy (%)")
    ax.set_title("Debate Degradation: Baseline vs Debate vs Complementary")
    ax.set_ylim(0, 110)
    ax.legend(fontsize=10)
    fig.tight_layout()
    save(fig, "fig5_degradation")

def fig6_routing(valid, with_response, corpus_by_id):
    """C9 routing analysis: fallacy type routing and accuracy by route."""
    c9_logic = [r for r in with_response if r.get("condition") == 9 and r.get("task") == "detect_fallacy"]

    # Routing by fallacy type
    type_routing = defaultdict(lambda: {"A": 0, "B": 0})
    type_det = defaultdict(lambda: {"A": [0, 0], "B": [0, 0]})  # [correct, total]

    for r in c9_logic:
        gt = corpus_by_id.get(r["example_id"], {})
        ft = gt.get("ground_truth_label", "unknown").lower().strip()
        route = r.get("route", "?")
        if route not in ("A", "B"):
            continue
        type_routing[ft][route] += 1
        type_det[ft][route][1] += 1

        resp = extract_json(r.get("response_raw", ""))
        detected = resp.get("defect_detected", False)
        if isinstance(detected, str):
            detected = detected.lower() == "true"
        if detected:
            type_det[ft][route][0] += 1

    ftypes = sorted(type_routing.keys())

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10), height_ratios=[1, 1])

    # Panel 1: Stacked bar of routing
    y_pos = np.arange(len(ftypes))
    a_counts = [type_routing[ft]["A"] for ft in ftypes]
    b_counts = [type_routing[ft]["B"] for ft in ftypes]

    ax1.barh(y_pos, a_counts, color="#1f77b4", label="Route A (formal)", height=0.7)
    ax1.barh(y_pos, b_counts, left=a_counts, color="#ff7f0e",
             label="Route B (informal)", height=0.7)

    ax1.set_yticks(y_pos)
    ax1.set_yticklabels([ft.title() for ft in ftypes], fontsize=10)
    ax1.set_xlabel("Number of Examples")
    ax1.set_title("C9 Routing: Examples by Fallacy Type and Route")
    ax1.legend(fontsize=10)
    ax1.invert_yaxis()

    # Annotate counts
    for i, (a, b) in enumerate(zip(a_counts, b_counts)):
        if a > 0:
            ax1.text(a / 2, i, str(a), ha="center", va="center", fontsize=9,
                     color="white", fontweight="bold")
        if b > 0:
            ax1.text(a + b / 2, i, str(b), ha="center", va="center", fontsize=9,
                     color="white", fontweight="bold")

    # Panel 2: Detection accuracy by route
    # Overall route A vs B
    route_a_all = [r for r in c9_logic if r.get("route") == "A"]
    route_b_all = [r for r in c9_logic if r.get("route") == "B"]

    def route_acc(group):
        det = 0
        for r in group:
            resp = extract_json(r.get("response_raw", ""))
            d = resp.get("defect_detected", False)
            if isinstance(d, str):
                d = d.lower() == "true"
            if d:
                det += 1
        return det, len(group)

    # Per-fallacy-type accuracy for each route
    ft_with_both = [ft for ft in ftypes if type_det[ft]["A"][1] > 0]
    ft_a_only = [ft for ft in ftypes if type_det[ft]["A"][1] > 0 and type_det[ft]["B"][1] == 0]
    ft_b_only = [ft for ft in ftypes if type_det[ft]["B"][1] > 0 and type_det[ft]["A"][1] == 0]

    # Show per-route accuracy for types that have data
    y2 = np.arange(len(ftypes))
    width = 0.35

    a_accs = []
    b_accs = []
    for ft in ftypes:
        ad = type_det[ft]["A"]
        bd = type_det[ft]["B"]
        a_accs.append(100 * ad[0] / ad[1] if ad[1] > 0 else 0)
        b_accs.append(100 * bd[0] / bd[1] if bd[1] > 0 else 0)

    bars_a = ax2.barh(y2 - width / 2, a_accs, height=width, color="#1f77b4",
                       label="Route A")
    bars_b = ax2.barh(y2 + width / 2, b_accs, height=width, color="#ff7f0e",
                       label="Route B")

    ax2.set_yticks(y2)
    ax2.set_yticklabels([ft.title() for ft in ftypes], fontsize=10)
    ax2.set_xlabel("Detection Accuracy (%)")
    ax2.set_title("C9 Detection Accuracy by Route and Fallacy Type")
    ax2.set_xlim(0, 110)
    ax2.legend(fontsize=10)
    ax2.invert_yaxis()

    # Mark bars with n=0 as "N/A"
    for i, ft in enumerate(ftypes):
        ad = type_det[ft]["A"]
        bd = type_det[ft]["B"]
        if ad[1] > 0:
            ax2.text(a_accs[i] + 1, i - width / 2,
                     f"{a_accs[i]:.0f}% (n={ad[1]})", va="center", fontsize=8)
        if bd[1] > 0:
            ax2.text(b_accs[i] + 1, i + width / 2,
                     f"{b_accs[i]:.0f}% (n={bd[1]})", va="center", fontsize=8)
        elif bd[1] == 0 and type_routing[ft]["B"] == 0:
            ax2.text(1, i + width / 2, "N/A", va="center", fontsize=8, color="gray")

    # Overall summary
    ra_cor, ra_tot = route_acc(route_a_all)
    rb_cor, rb_tot = route_acc(route_b_all)
    summary = (f"Overall: Route A = {100*ra_cor/ra_tot:.1f}% (n={ra_tot}), "
               f"Route B = {100*rb_cor/rb_tot:.1f}% (n={rb_tot})" if rb_tot > 0
               else f"Overall: Route A = {100*ra_cor/ra_tot:.1f}% (n={ra_tot})")
    ax2.text(0.5, -0.08, summary, transform=ax2.transAxes,
             ha="center", fontsize=10, style="italic")

    fig.tight_layout()
    save(fig, "fig6_routing")

# ── Main ───────────────────────────────────────────────────────────────

def main():
    print("Loading data...")
    valid, with_response, corpus_by_id = load_data()
    print(f"  {len(valid)} valid results, {len(corpus_by_id)} corpus entries")

    print("\nComputing metrics...")
    det_acc = compute_detection_accuracy(valid, with_response, corpus_by_id)
    lb_acc = compute_logicbench_accuracy(valid, with_response, corpus_by_id)
    costs = compute_costs(valid)

    print("\nGenerating figures...")

    print("\n[Figure 1] Detection Accuracy by Condition")
    fig1_detection(det_acc)

    print("\n[Figure 2] LogicBench Accuracy by Condition")
    fig2_logicbench(lb_acc)

    print("\n[Figure 3] Detection Accuracy Heatmap by Fallacy Type")
    fig3_heatmap(det_acc, corpus_by_id)

    print("\n[Figure 4] Cost vs Accuracy Scatter")
    fig4_cost_accuracy(det_acc, lb_acc, costs)

    print("\n[Figure 5] Debate Degradation Pattern")
    fig5_degradation(det_acc, lb_acc)

    print("\n[Figure 6] C9 Routing Analysis")
    fig6_routing(valid, with_response, corpus_by_id)

    print(f"\nAll figures saved to {FIG_DIR}/")

if __name__ == "__main__":
    main()
