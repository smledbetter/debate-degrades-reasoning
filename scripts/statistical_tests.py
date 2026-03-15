"""
Statistical analysis for SAA study.

1. Cochran's Q omnibus test (LOGIC detection & LogicBench correctness)
2. Pairwise McNemar's tests with Holm-Bonferroni correction
3. Effect sizes with exact binomial 95% CIs
4. Per-fallacy-type breakdown (exploratory)
5. C4 intent-to-treat vs per-protocol McNemar comparison
"""
import json, re, sys, io
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy import stats
from statsmodels.stats.contingency_tables import mcnemar
from statsmodels.stats.proportion import proportion_confint

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE = Path(__file__).resolve().parent.parent
RESULTS_FILE = BASE / "results" / "raw_results.jsonl"
CORPUS_FILE = BASE / "data" / "corpus.jsonl"
OUTPUT_FILE = BASE / "results" / "statistical_tests.txt"

CONDITION_NAMES = {
    1: "C1:SinglePass", 1.5: "C1.5:MultiPass", 2: "C2:Debate",
    2.5: "C2.5:Warrant", 3: "C3:Argdown", 4: "C4:ArgGated",
    5: "C5:OpusDebate", 5.5: "C5.5:OpusWarrant", 6: "C6:OpusArgdown",
    7: "C7:ArgdownSolo", 8: "C8:Complementary", 9: "C9:Routing",
}

# ---------------------------------------------------------------------------
# Reuse extract_json / normalize_answer from analyze.py
# ---------------------------------------------------------------------------
def extract_json(text):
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


# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------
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

    return results, corpus_by_id


# ---------------------------------------------------------------------------
# Build binary accuracy vectors per (condition, example_id)
# ---------------------------------------------------------------------------
def build_accuracy_vectors(results, corpus_by_id, task):
    """
    Returns dict: condition -> dict: example_id -> 1/0
    For LOGIC task='detect_fallacy': 1 if defect_detected == True
    For LogicBench task='answer_question': 1 if normalized answer matches ground truth
    """
    valid = [r for r in results if not r.get("error")]
    vectors = defaultdict(dict)

    for r in valid:
        if r.get("task") != task:
            continue
        c = r["condition"]
        eid = r["example_id"]

        if r.get("inconclusive"):
            # C4 intent-to-treat: count as wrong
            vectors[c][eid] = 0
            continue

        if not r.get("response_raw"):
            vectors[c][eid] = 0
            continue

        resp = extract_json(r.get("response_raw", ""))

        if task == "detect_fallacy":
            detected = resp.get("defect_detected", False)
            if isinstance(detected, str):
                detected = detected.lower() == "true"
            vectors[c][eid] = 1 if detected else 0
        elif task == "answer_question":
            gt = corpus_by_id.get(eid, {})
            gt_answer = normalize_answer(gt.get("ground_truth_answer", ""))
            pred = normalize_answer(resp.get("answer", ""))
            vectors[c][eid] = 1 if pred == gt_answer else 0

    return vectors


def build_c4_per_protocol_vector(results, corpus_by_id, task):
    """C4 per-protocol: exclude inconclusive items entirely."""
    valid = [r for r in results if not r.get("error")]
    vector = {}
    for r in valid:
        if r.get("task") != task or r["condition"] != 4:
            continue
        if r.get("inconclusive"):
            continue  # exclude
        eid = r["example_id"]
        if not r.get("response_raw"):
            vector[eid] = 0
            continue
        resp = extract_json(r.get("response_raw", ""))
        if task == "detect_fallacy":
            detected = resp.get("defect_detected", False)
            if isinstance(detected, str):
                detected = detected.lower() == "true"
            vector[eid] = 1 if detected else 0
        elif task == "answer_question":
            gt = corpus_by_id.get(eid, {})
            gt_answer = normalize_answer(gt.get("ground_truth_answer", ""))
            pred = normalize_answer(resp.get("answer", ""))
            vector[eid] = 1 if pred == gt_answer else 0
    return vector


# ---------------------------------------------------------------------------
# Cochran's Q test
# ---------------------------------------------------------------------------
def cochrans_q(vectors, conditions, example_ids):
    """
    Cochran's Q test on binary data.
    vectors: dict condition -> dict eid -> 0/1
    Returns Q statistic, p-value, df
    """
    k = len(conditions)
    n = len(example_ids)
    if k < 2 or n < 1:
        return np.nan, np.nan, 0

    # Build n x k matrix
    data = np.zeros((n, k), dtype=int)
    for j, c in enumerate(conditions):
        for i, eid in enumerate(example_ids):
            data[i, j] = vectors[c].get(eid, 0)

    # Row sums and column sums
    T_i = data.sum(axis=1)  # per-subject totals
    T_j = data.sum(axis=0)  # per-condition totals
    T = T_i.sum()

    numerator = (k - 1) * (k * np.sum(T_j ** 2) - T ** 2)
    denominator = k * T - np.sum(T_i ** 2)

    if denominator == 0:
        return np.nan, np.nan, k - 1

    Q = numerator / denominator
    df = k - 1
    p = 1 - stats.chi2.cdf(Q, df)
    return Q, p, df


# ---------------------------------------------------------------------------
# McNemar's test
# ---------------------------------------------------------------------------
def mcnemar_test(vec_a, vec_b, example_ids):
    """
    McNemar's test between two conditions.
    Returns chi2, p-value, table (b, c counts)
    """
    b = 0  # a correct, b wrong
    c = 0  # a wrong, b correct
    for eid in example_ids:
        a_val = vec_a.get(eid, 0)
        b_val = vec_b.get(eid, 0)
        if a_val == 1 and b_val == 0:
            b += 1
        elif a_val == 0 and b_val == 1:
            c += 1

    table = np.array([[0, b], [c, 0]])  # concordant cells don't matter
    # Need full 2x2 for statsmodels
    n11 = sum(1 for eid in example_ids if vec_a.get(eid, 0) == 1 and vec_b.get(eid, 0) == 1)
    n00 = sum(1 for eid in example_ids if vec_a.get(eid, 0) == 0 and vec_b.get(eid, 0) == 0)
    table = np.array([[n11, b], [c, n00]])

    if b + c == 0:
        return 0.0, 1.0, b, c

    # Use exact test if b+c < 25, else asymptotic
    if b + c < 25:
        result = mcnemar(table, exact=True)
    else:
        result = mcnemar(table, exact=False, correction=True)

    return result.statistic, result.pvalue, b, c


# ---------------------------------------------------------------------------
# Holm-Bonferroni correction
# ---------------------------------------------------------------------------
def holm_bonferroni(pvalues):
    """Return corrected p-values using Holm-Bonferroni method."""
    n = len(pvalues)
    if n == 0:
        return []
    indexed = sorted(enumerate(pvalues), key=lambda x: x[1])
    corrected = [0.0] * n
    cummax = 0.0
    for rank, (orig_idx, p) in enumerate(indexed):
        adjusted = p * (n - rank)
        adjusted = max(adjusted, cummax)  # enforce monotonicity
        adjusted = min(adjusted, 1.0)
        corrected[orig_idx] = adjusted
        cummax = adjusted
    return corrected


# ---------------------------------------------------------------------------
# Effect size with CI
# ---------------------------------------------------------------------------
def accuracy_diff_ci(vec_a, vec_b, example_ids):
    """
    Accuracy difference (a - b) with exact binomial 95% CI for each,
    then CI for the difference via normal approximation on paired proportions.
    """
    n = len(example_ids)
    if n == 0:
        return 0, 0, (0, 0), (0, 0)
    acc_a = sum(vec_a.get(eid, 0) for eid in example_ids)
    acc_b = sum(vec_b.get(eid, 0) for eid in example_ids)
    p_a = acc_a / n
    p_b = acc_b / n
    diff = p_a - p_b

    # CI for each proportion (exact binomial)
    ci_a = proportion_confint(acc_a, n, alpha=0.05, method='binom_test')
    ci_b = proportion_confint(acc_b, n, alpha=0.05, method='binom_test')

    # CI for difference using Wald method for paired proportions
    # Var(p_a - p_b) = (p_a(1-p_a) + p_b(1-p_b) - 2*cov) / n
    # For paired data: cov = (p_11 - p_a*p_b) where p_11 = P(both correct)
    n11 = sum(1 for eid in example_ids if vec_a.get(eid, 0) == 1 and vec_b.get(eid, 0) == 1)
    p11 = n11 / n
    cov = p11 - p_a * p_b
    var_diff = (p_a * (1 - p_a) + p_b * (1 - p_b) - 2 * cov) / n
    se_diff = np.sqrt(max(var_diff, 0))
    ci_diff = (diff - 1.96 * se_diff, diff + 1.96 * se_diff)

    return p_a, p_b, diff, ci_diff


# ---------------------------------------------------------------------------
# Per-fallacy breakdown
# ---------------------------------------------------------------------------
def per_fallacy_breakdown(results, corpus_by_id, vectors, conditions):
    """Accuracy by fallacy type per condition for LOGIC detection."""
    # Get fallacy types from corpus
    fallacy_types = defaultdict(list)  # label -> [eid]
    for eid, ex in corpus_by_id.items():
        if ex.get("source") == "LOGIC":
            label = ex.get("ground_truth_label", "unknown")
            fallacy_types[label].append(eid)

    lines = []

    header = f"{'Fallacy Type':<25}"
    active_conds = [c for c in conditions if c in vectors]
    for c in active_conds:
        cname = CONDITION_NAMES.get(c, f"C{c}")
        short = cname.split(":")[0]
        header += f" {short:>8}"
    header += f" {'n':>5}"
    lines.append(header)
    lines.append("-" * len(header))

    for ft in sorted(fallacy_types):
        eids = fallacy_types[ft]
        row = f"{ft:<25}"
        for c in active_conds:
            if c not in vectors:
                row += f" {'N/A':>8}"
                continue
            # Only count examples this condition actually tested
            tested_eids = [eid for eid in eids if eid in vectors[c]]
            if not tested_eids:
                row += f" {'N/A':>8}"
                continue
            correct = sum(vectors[c][eid] for eid in tested_eids)
            n = len(tested_eids)
            pct = 100 * correct / n if n > 0 else 0
            row += f" {pct:>7.0f}%"
        row += f" {len(eids):>5}"
        lines.append(row)

    return lines


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    results, corpus_by_id = load_data()

    # Capture output to both stdout and file
    output_lines = []

    def p(text=""):
        print(text)
        output_lines.append(text)

    # Determine which conditions have data
    all_conditions_in_data = sorted(set(r["condition"] for r in results if not r.get("error")))
    p(f"Conditions in data: {all_conditions_in_data}")
    p(f"Total results: {len(results)}")
    p()

    for task, task_label in [("detect_fallacy", "LOGIC DETECTION"),
                              ("answer_question", "LOGICBENCH CORRECTNESS")]:
        p("=" * 80)
        p(f"  {task_label}")
        p("=" * 80)

        vectors = build_accuracy_vectors(results, corpus_by_id, task)
        active_conds = sorted([c for c in all_conditions_in_data if c in vectors and len(vectors[c]) > 0])

        if len(active_conds) < 2:
            p(f"  Fewer than 2 conditions with data for {task}. Skipping.")
            p()
            continue

        # Find common example IDs across ALL conditions
        common_eids = None
        for c in active_conds:
            eids = set(vectors[c].keys())
            if common_eids is None:
                common_eids = eids
            else:
                common_eids = common_eids & eids

        common_eids = sorted(common_eids) if common_eids else []
        p(f"\nActive conditions: {[CONDITION_NAMES.get(c, f'C{c}') for c in active_conds]}")
        p(f"Common examples across ALL conditions: {len(common_eids)}")

        # Print per-condition accuracy
        p(f"\nPer-condition accuracy:")
        for c in active_conds:
            cname = CONDITION_NAMES.get(c, f"C{c}")
            n = len(vectors[c])
            correct = sum(vectors[c].values())
            pct = 100 * correct / n if n > 0 else 0
            p(f"  {cname:<25} {correct}/{n} ({pct:.1f}%)")

        # --- 1. Cochran's Q ---
        p(f"\n{'─' * 60}")
        p(f"  1. Cochran's Q Omnibus Test")
        p(f"{'─' * 60}")

        # For Cochran's Q, we need the same subjects across all conditions.
        # Use the common set, but also compute pairwise with larger sets.
        if len(common_eids) > 0:
            Q, pval, df = cochrans_q(vectors, active_conds, common_eids)
            p(f"  k = {len(active_conds)} conditions, n = {len(common_eids)} common examples")
            p(f"  Q = {Q:.4f}, df = {df}, p = {pval:.6f}")
            if pval < 0.05:
                p(f"  ** Significant at alpha=0.05 — conditions differ **")
            else:
                p(f"  Not significant at alpha=0.05")
        else:
            p(f"  No common examples across all conditions. Cannot run Cochran's Q.")

        # Supplementary Cochran's Q excluding C6 (which has only 50 examples)
        # to preserve full sample size for the other conditions
        conds_no_c6 = [c for c in active_conds if c != 6]
        if len(conds_no_c6) >= 2:
            common_no_c6 = None
            for c in conds_no_c6:
                eids = set(vectors[c].keys())
                if common_no_c6 is None:
                    common_no_c6 = eids
                else:
                    common_no_c6 = common_no_c6 & eids
            common_no_c6 = sorted(common_no_c6) if common_no_c6 else []
            if len(common_no_c6) > len(common_eids):
                Q2, pval2, df2 = cochrans_q(vectors, conds_no_c6, common_no_c6)
                p(f"\n  Supplementary (excluding C6 to preserve sample size):")
                p(f"  k = {len(conds_no_c6)} conditions, n = {len(common_no_c6)} common examples")
                p(f"  Q = {Q2:.4f}, df = {df2}, p = {pval2:.6f}")
                if pval2 < 0.05:
                    p(f"  ** Significant at alpha=0.05 — conditions differ **")

        # --- 2. Pairwise McNemar's with Holm-Bonferroni ---
        p(f"\n{'─' * 60}")
        p(f"  2. Pairwise McNemar's Tests (Holm-Bonferroni corrected)")
        p(f"{'─' * 60}")

        pairs = list(combinations(active_conds, 2))
        pair_results = []

        for c1, c2 in pairs:
            # Use examples present in BOTH conditions
            shared = sorted(set(vectors[c1].keys()) & set(vectors[c2].keys()))
            if len(shared) == 0:
                pair_results.append((c1, c2, 0, np.nan, 1.0, 0, 0, 0))
                continue
            chi2, pval, b, c_count = mcnemar_test(vectors[c1], vectors[c2], shared)
            pair_results.append((c1, c2, len(shared), chi2, pval, b, c_count, len(shared)))

        raw_pvals = [pr[4] for pr in pair_results]
        corrected_pvals = holm_bonferroni(raw_pvals)

        p(f"\n  {'Pair':<35} {'n':>5} {'chi2':>8} {'p-raw':>10} {'p-corr':>10} {'b':>4} {'c':>4} {'sig':>5}")
        p(f"  {'-'*35} {'-'*5} {'-'*8} {'-'*10} {'-'*10} {'-'*4} {'-'*4} {'-'*5}")

        for idx, (c1, c2, n, chi2, pval, b, c_count, _) in enumerate(pair_results):
            name1 = CONDITION_NAMES.get(c1, f"C{c1}").split(":")[0]
            name2 = CONDITION_NAMES.get(c2, f"C{c2}").split(":")[0]
            pair_name = f"{name1} vs {name2}"
            corr_p = corrected_pvals[idx]
            sig = "*" if corr_p < 0.05 else ("." if corr_p < 0.10 else "")
            if np.isnan(pval):
                p(f"  {pair_name:<35} {n:>5} {'N/A':>8} {'N/A':>10} {'N/A':>10} {b:>4} {c_count:>4} {sig:>5}")
            else:
                p(f"  {pair_name:<35} {n:>5} {chi2:>8.3f} {pval:>10.6f} {corr_p:>10.6f} {b:>4} {c_count:>4} {sig:>5}")

        sig_count = sum(1 for cp in corrected_pvals if cp < 0.05)
        p(f"\n  {sig_count} of {len(pairs)} pairs significant after Holm-Bonferroni correction (alpha=0.05)")

        # --- 3. Effect Sizes ---
        p(f"\n{'─' * 60}")
        p(f"  3. Effect Sizes (Accuracy Difference with 95% CI)")
        p(f"{'─' * 60}")

        p(f"\n  {'Pair':<35} {'Acc_A':>7} {'Acc_B':>7} {'Diff':>8} {'95% CI':>20}")
        p(f"  {'-'*35} {'-'*7} {'-'*7} {'-'*8} {'-'*20}")

        for c1, c2, n, chi2, pval, b, c_count, _ in pair_results:
            shared = sorted(set(vectors[c1].keys()) & set(vectors[c2].keys()))
            if len(shared) == 0:
                continue
            p_a, p_b, diff, ci_diff = accuracy_diff_ci(vectors[c1], vectors[c2], shared)
            name1 = CONDITION_NAMES.get(c1, f"C{c1}").split(":")[0]
            name2 = CONDITION_NAMES.get(c2, f"C{c2}").split(":")[0]
            pair_name = f"{name1} vs {name2}"
            ci_str = f"[{ci_diff[0]:+.3f}, {ci_diff[1]:+.3f}]"
            p(f"  {pair_name:<35} {p_a:>7.3f} {p_b:>7.3f} {diff:>+8.3f} {ci_str:>20}")

        # --- 4. Per-fallacy breakdown (LOGIC only) ---
        if task == "detect_fallacy":
            p(f"\n{'─' * 60}")
            p(f"  4. Per-Fallacy-Type Breakdown (EXPLORATORY — likely underpowered)")
            p(f"{'─' * 60}")
            p(f"  NOTE: With n=10 per fallacy type, these sub-analyses lack power.")
            p(f"  Interpret directional trends only; do not draw firm conclusions.\n")

            breakdown_lines = per_fallacy_breakdown(results, corpus_by_id, vectors, active_conds)
            for line in breakdown_lines:
                p(f"  {line}")

        # --- 5. C4 intent-to-treat vs per-protocol ---
        if 4 in active_conds:
            p(f"\n{'─' * 60}")
            p(f"  5. C4 Intent-to-Treat vs Per-Protocol (McNemar)")
            p(f"{'─' * 60}")

            itt_vector = vectors[4]  # already intent-to-treat (inconclusive = 0)
            pp_vector = build_c4_per_protocol_vector(results, corpus_by_id, task)

            # ITT includes all items; PP excludes inconclusive
            itt_eids = sorted(itt_vector.keys())
            pp_eids = sorted(pp_vector.keys())
            inconcl_eids = sorted(set(itt_eids) - set(pp_eids))

            itt_n = len(itt_eids)
            itt_correct = sum(itt_vector.values())
            pp_n = len(pp_eids)
            pp_correct = sum(pp_vector.values())

            p(f"  ITT:  {itt_correct}/{itt_n} ({100*itt_correct/itt_n:.1f}%)")
            p(f"  PP:   {pp_correct}/{pp_n} ({100*pp_correct/pp_n:.1f}%) [{len(inconcl_eids)} inconclusive excluded]")

            # McNemar on shared items (PP items only — ITT has them too)
            # On PP items, ITT and PP should agree (both include these items with same scoring)
            # The difference is only that ITT includes additional items scored as 0
            # So McNemar on the common items won't show a difference.
            # Instead, report the accuracy difference and binomial CI.
            p(f"\n  ITT accuracy:  {itt_correct/itt_n:.4f}")
            p(f"  PP  accuracy:  {pp_correct/pp_n:.4f}")
            p(f"  Difference:    {pp_correct/pp_n - itt_correct/itt_n:+.4f}")
            p(f"  Inconclusive:  {len(inconcl_eids)} items ({100*len(inconcl_eids)/itt_n:.1f}% of total)")

            # Exact binomial CI on each
            ci_itt = proportion_confint(itt_correct, itt_n, alpha=0.05, method='binom_test')
            ci_pp = proportion_confint(pp_correct, pp_n, alpha=0.05, method='binom_test')
            p(f"  ITT 95% CI:    [{ci_itt[0]:.4f}, {ci_itt[1]:.4f}]")
            p(f"  PP  95% CI:    [{ci_pp[0]:.4f}, {ci_pp[1]:.4f}]")

            # McNemar on the shared items (PP set) — ITT scores these same, so this tests nothing.
            # Instead, do McNemar comparing ITT vector (all items) treating PP as if inconclusive=0
            # vs PP vector extended with 0s for inconclusive — which IS the ITT vector.
            # They are identical on shared items. The meaningful comparison is the rate difference.
            p(f"\n  Note: ITT and PP vectors agree on all per-protocol items.")
            p(f"  The difference is driven entirely by {len(inconcl_eids)} inconclusive items scored as 0 in ITT.")

        p()

    # Save to file
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w") as f:
        f.write("\n".join(output_lines) + "\n")

    print(f"\nResults saved to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
