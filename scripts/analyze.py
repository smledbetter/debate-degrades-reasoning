"""
Analyze raw_results.jsonl. Produce:
1. Accuracy per condition (LOGIC detection, LogicBench correctness)
2. Accuracy by fallacy type per condition
3. Parse success rates for C3/C4
4. Intent-to-treat vs per-protocol for C4
5. Cost estimates per condition
"""
import json, re, sys
from collections import defaultdict
from pathlib import Path
from fallacy_taxonomy import classify as taxonomy_classify

RESULTS_FILE = Path("results/raw_results.jsonl")
CORPUS_FILE = Path("data/corpus.jsonl")

def extract_json(text):
    """Extract JSON from LLM response text."""
    if not text:
        return {}
    cleaned = text.strip()
    # Strip markdown fences
    if cleaned.startswith("```"):
        cleaned = re.sub(r'^```(?:json)?\s*\n?', '', cleaned)
        cleaned = re.sub(r'\n?```\s*$', '', cleaned)
    # Direct parse
    try:
        return json.loads(cleaned)
    except:
        pass
    # Find outermost {...} with brace-depth tracking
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
            except:
                return {}
    return {}

def normalize_answer(s):
    """Normalize answer for comparison."""
    s = str(s).lower().strip().rstrip(".")
    # Map common variants
    mapping = {"true": "yes", "false": "no", "correct": "yes", "incorrect": "no"}
    return mapping.get(s, s)

def main():
    results = []
    for line in open(RESULTS_FILE):
        line = line.strip()
        if line:
            try:
                results.append(json.loads(line))
            except:
                pass

    # Load corpus for ground truth
    corpus_by_id = {}
    for line in open(CORPUS_FILE):
        ex = json.loads(line)
        corpus_by_id[ex["id"]] = ex

    # Filter errors
    valid = [r for r in results if not r.get("error")]
    with_response = [r for r in valid if r.get("response_raw")]

    print(f"Total results: {len(results)}")
    print(f"Valid (no error): {len(valid)}")
    print(f"With response: {len(with_response)}")
    print()

    condition_names = {1: "C1:SinglePass", 1.5: "C1.5:MultiPass", 2: "C2:Debate",
                       2.5: "C2.5:Warrant", 3: "C3:Argdown", 4: "C4:ArgGated",
                       5: "C5:OpusDebate", 5.5: "C5.5:OpusWarrant", 6: "C6:OpusArgdown",
                       7: "C7:ArgdownSolo", 8: "C8:Complementary", 9: "C9:Routing"}

    # =============================================
    # LOGIC DATASET — FALLACY DETECTION
    # =============================================
    print("=" * 70)
    print("LOGIC DATASET — FALLACY DETECTION ACCURACY")
    print("=" * 70)

    for c in [1, 1.5, 2, 2.5, 3, 4, 5, 5.5, 6, 7, 8, 9]:
        if c == 4:
            # Intent-to-treat: include inconclusive as wrong
            c_results = [r for r in valid if r.get("condition") == c and r.get("task") == "detect_fallacy"]
        else:
            c_results = [r for r in with_response if r.get("condition") == c and r.get("task") == "detect_fallacy"]
        if not c_results:
            continue

        correct_detection = 0
        correct_classification = 0
        total = len(c_results)
        json_parse_failures = 0

        type_stats = defaultdict(lambda: {"det": 0, "cls": 0, "n": 0})

        for r in c_results:
            eid = r["example_id"]
            gt = corpus_by_id.get(eid, {})
            gt_label = gt.get("ground_truth_label", "").lower().strip()

            if r.get("inconclusive"):
                # C4 intent-to-treat: count as missed
                type_stats[gt_label]["n"] += 1
                continue

            resp = extract_json(r.get("response_raw", ""))
            if not resp:
                json_parse_failures += 1
                type_stats[gt_label]["n"] += 1
                continue

            detected = resp.get("defect_detected", False)
            if isinstance(detected, str):
                detected = detected.lower() == "true"
            pred_type = resp.get("defect_type", "").lower().strip()

            type_stats[gt_label]["n"] += 1

            # All LOGIC examples ARE fallacious → detection = True is correct
            if detected:
                correct_detection += 1
                type_stats[gt_label]["det"] += 1

            # Classification: taxonomy-aware match on fallacy type
            if pred_type and gt_label and taxonomy_classify(pred_type, gt_label):
                correct_classification += 1
                type_stats[gt_label]["cls"] += 1

        cname = condition_names.get(c, f"C{c}")
        det_pct = 100 * correct_detection / total if total > 0 else 0
        cls_pct = 100 * correct_classification / total if total > 0 else 0
        print(f"\n{cname} (n={total}, json_failures={json_parse_failures}):")
        print(f"  Detection:      {correct_detection}/{total} ({det_pct:.1f}%)")
        print(f"  Classification: {correct_classification}/{total} ({cls_pct:.1f}%)")

        if c == 4:
            # Also report per-protocol (excluding inconclusive)
            conclusive = [r for r in c_results if not r.get("inconclusive")]
            if conclusive:
                pp_det = sum(1 for r in conclusive if extract_json(r.get("response_raw", "")).get("defect_detected", False))
                pp_n = len(conclusive)
                inconcl = total - pp_n
                print(f"  Per-protocol:   {pp_det}/{pp_n} ({100*pp_det/pp_n:.1f}%) [{inconcl} inconclusive excluded]")

        print(f"\n  {'Fallacy Type':<30} {'Detection':>10} {'Classification':>15} {'n':>5}")
        print(f"  {'-'*30} {'-'*10} {'-'*15} {'-'*5}")
        for ft in sorted(type_stats):
            d = type_stats[ft]
            det_p = f"{100*d['det']/d['n']:.0f}%" if d["n"] > 0 else "N/A"
            cls_p = f"{100*d['cls']/d['n']:.0f}%" if d["n"] > 0 else "N/A"
            print(f"  {ft:<30} {det_p:>10} {cls_p:>15} {d['n']:>5}")

    # =============================================
    # LOGICBENCH — REASONING ACCURACY
    # =============================================
    print("\n" + "=" * 70)
    print("LOGICBENCH — REASONING ACCURACY")
    print("=" * 70)

    for c in [1, 1.5, 2, 2.5, 3, 4, 5, 5.5, 6, 7, 8, 9]:
        if c == 4:
            lb_results = [r for r in valid if r.get("condition") == c and r.get("task") == "answer_question"]
        else:
            lb_results = [r for r in with_response if r.get("condition") == c and r.get("task") == "answer_question"]
        if not lb_results:
            continue

        correct = 0
        total = len(lb_results)
        by_pattern = defaultdict(lambda: {"correct": 0, "total": 0})

        for r in lb_results:
            eid = r["example_id"]
            gt = corpus_by_id.get(eid, {})
            gt_answer = normalize_answer(gt.get("ground_truth_answer", ""))
            pattern = gt.get("reasoning_pattern", "unknown")
            by_pattern[pattern]["total"] += 1

            if r.get("inconclusive"):
                continue

            resp = extract_json(r.get("response_raw", ""))
            pred = normalize_answer(resp.get("answer", ""))

            # Exact match on normalized answers (handles yes/no/true/false)
            if pred == gt_answer:
                correct += 1
                by_pattern[pattern]["correct"] += 1

        cname = condition_names.get(c, f"C{c}")
        pct = 100 * correct / total if total > 0 else 0
        print(f"\n{cname}: {correct}/{total} ({pct:.1f}%)")

        if c == 4:
            conclusive = [r for r in lb_results if not r.get("inconclusive")]
            if conclusive:
                pp_cor = sum(1 for r in conclusive
                             if normalize_answer(extract_json(r.get("response_raw","")).get("answer",""))
                             == normalize_answer(corpus_by_id.get(r["example_id"],{}).get("ground_truth_answer","")))
                pp_n = len(conclusive)
                print(f"  Per-protocol: {pp_cor}/{pp_n} ({100*pp_cor/pp_n:.1f}%) [{total-pp_n} inconclusive]")

    # =============================================
    # ARGDOWN PARSE METRICS
    # =============================================
    print("\n" + "=" * 70)
    print("ARGDOWN PARSE METRICS (C3 & C4)")
    print("=" * 70)

    for c in [3, 4, 6, 7]:
        c_results = [r for r in valid if r.get("condition") == c and r.get("parse_metrics")]
        if not c_results:
            continue

        total = len(c_results)
        p_valid = sum(1 for r in c_results if r["parse_metrics"].get("proposer_valid"))
        a_valid = sum(1 for r in c_results if r["parse_metrics"].get("attacker_valid"))
        d_valid = sum(1 for r in c_results if r["parse_metrics"].get("defender_valid"))

        cname = condition_names.get(c, f"C{c}")
        print(f"\n{cname} (n={total}):")
        print(f"  Proposer parse: {p_valid}/{total} ({100*p_valid/total:.1f}%)")
        print(f"  Attacker parse: {a_valid}/{total} ({100*a_valid/total:.1f}%)")
        print(f"  Defender parse: {d_valid}/{total} ({100*d_valid/total:.1f}%)")

        if c == 4:
            inconcl = sum(1 for r in c_results if r.get("inconclusive"))
            print(f"  Inconclusive (gated out): {inconcl}/{total} ({100*inconcl/total:.1f}%)")

    # =============================================
    # COST
    # =============================================
    print("\n" + "=" * 70)
    print("COST BY CONDITION")
    print("=" * 70)

    pricing = {
        "claude-opus-4-6": {"input": 15.00, "output": 75.00},
        "claude-sonnet-4-6": {"input": 3.00, "output": 15.00},
        "mercury-2": {"input": 0.25, "output": 0.75},
    }

    for c in [1, 1.5, 2, 2.5, 3, 4, 5, 5.5, 6, 7, 8, 9]:
        c_results = [r for r in valid if r.get("condition") == c]
        if not c_results:
            continue

        total_cost = 0
        total_opus = 0
        total_merc = 0
        for r in c_results:
            for call in r.get("calls", []):
                model = call.get("model", "")
                usage = call.get("usage", {})
                inp = usage.get("input_tokens", 0)
                out = usage.get("output_tokens", 0)
                rates = pricing.get(model, {"input": 0, "output": 0})
                cost = (inp * rates["input"] + out * rates["output"]) / 1_000_000
                total_cost += cost
                if "opus" in model:
                    total_opus += 1
                else:
                    total_merc += 1

        cname = condition_names.get(c, f"C{c}")
        print(f"\n{cname}: {len(c_results)} examples, {total_opus} Opus calls, {total_merc} Mercury calls, ${total_cost:.2f}")

    # Grand total
    grand_total = 0
    for r in valid:
        for call in r.get("calls", []):
            model = call.get("model", "")
            usage = call.get("usage", {})
            inp = usage.get("input_tokens", 0)
            out = usage.get("output_tokens", 0)
            rates = pricing.get(model, {"input": 0, "output": 0})
            grand_total += (inp * rates["input"] + out * rates["output"]) / 1_000_000

    print(f"\nGRAND TOTAL: ${grand_total:.2f}")

    # =============================================
    # C9 ROUTING ANALYSIS
    # =============================================
    c9_results = [r for r in valid if r.get("condition") == 9]
    if c9_results:
        print("\n" + "=" * 70)
        print("C9 ROUTING ANALYSIS")
        print("=" * 70)

        c9_logic = [r for r in c9_results if r.get("task") == "detect_fallacy"]
        route_a = [r for r in c9_logic if r.get("route") == "A"]
        route_b = [r for r in c9_logic if r.get("route") == "B"]
        print(f"\nLOGIC routing split: {len(route_a)} formal (A), {len(route_b)} informal (B)")

        for label, group in [("Route A (formal)", route_a), ("Route B (informal)", route_b)]:
            if not group:
                continue
            det = 0
            for r in group:
                resp = extract_json(r.get("response_raw", ""))
                detected = resp.get("defect_detected", False)
                if isinstance(detected, str):
                    detected = detected.lower() == "true"
                if detected:
                    det += 1
            n = len(group)
            print(f"  {label}: {det}/{n} detection ({100*det/n:.1f}%)")

        # Show which fallacy types went where
        type_routing = defaultdict(lambda: {"A": 0, "B": 0})
        for r in c9_logic:
            gt = corpus_by_id.get(r["example_id"], {})
            ft = gt.get("ground_truth_label", "unknown")
            type_routing[ft][r.get("route", "?")] += 1

        print(f"\n  {'Fallacy Type':<30} {'→A':>5} {'→B':>5}")
        print(f"  {'-'*30} {'-'*5} {'-'*5}")
        for ft in sorted(type_routing):
            d = type_routing[ft]
            print(f"  {ft:<30} {d['A']:>5} {d['B']:>5}")

    print(f"\n{'='*70}")
    print("ANALYSIS COMPLETE")
    print(f"{'='*70}")

if __name__ == "__main__":
    main()
