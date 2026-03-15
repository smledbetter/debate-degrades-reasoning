"""
Export per-example CSV from raw_results.jsonl + corpus.jsonl.
One row per (example, condition) with correctness flags, tokens, cost.
"""
import csv
import json
import re
import sys
from pathlib import Path
from fallacy_taxonomy import classify as taxonomy_classify

RESULTS_FILE = Path(__file__).resolve().parent.parent / "results" / "raw_results.jsonl"
CORPUS_FILE = Path(__file__).resolve().parent.parent / "data" / "corpus.jsonl"
OUTPUT_FILE = Path(__file__).resolve().parent.parent / "results" / "per_example.csv"

CONDITION_NAMES = {
    1: "C1:SinglePass", 1.5: "C1.5:MultiPass", 2: "C2:Debate",
    2.5: "C2.5:Warrant", 3: "C3:Argdown", 4: "C4:ArgGated",
    5: "C5:OpusDebate", 5.5: "C5.5:OpusWarrant", 6: "C6:OpusArgdown",
    7: "C7:ArgdownSolo", 8: "C8:Complementary", 9: "C9:Routing",
}

PRICING = {
    "claude-opus-4-6": {"input": 15.00, "output": 75.00},
    "claude-sonnet-4-6": {"input": 3.00, "output": 15.00},
    "mercury-2": {"input": 0.25, "output": 0.75},
}

# ---------- helpers (mirrored from analyze.py) ----------

def extract_json(text):
    """Extract JSON from LLM response text."""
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
    """Normalize answer for comparison."""
    s = str(s).lower().strip().rstrip(".")
    mapping = {"true": "yes", "false": "no", "correct": "yes", "incorrect": "no"}
    return mapping.get(s, s)


# ---------- main ----------

def main():
    # Load corpus
    corpus = {}
    for line in open(CORPUS_FILE):
        ex = json.loads(line)
        corpus[ex["id"]] = ex

    # Load results
    results = []
    for line in open(RESULTS_FILE):
        line = line.strip()
        if line:
            try:
                results.append(json.loads(line))
            except Exception:
                pass

    # Filter out error rows
    valid = [r for r in results if not r.get("error")]

    fieldnames = [
        "example_id", "condition", "condition_name", "task", "source",
        "ground_truth_label", "ground_truth_answer",
        "reasoning_pattern", "fallacy_type",
        "predicted_detection", "predicted_type", "predicted_answer",
        "detection_correct", "classification_correct", "answer_correct",
        "inconclusive", "json_parse_success",
        "total_input_tokens", "total_output_tokens", "estimated_cost_usd",
        "route",
    ]

    rows = []
    for r in valid:
        eid = r["example_id"]
        cond = r["condition"]
        task = r.get("task", "")
        gt = corpus.get(eid, {})

        source = gt.get("source", "")
        gt_label = gt.get("ground_truth_label", "")
        gt_answer = gt.get("ground_truth_answer", "")
        reasoning_pattern = gt.get("reasoning_pattern", "")
        # fallacy_type: for LOGIC, use ground_truth_label
        fallacy_type = gt_label if source == "LOGIC" else ""

        is_inconclusive = 1 if r.get("inconclusive") else 0

        # Parse response
        resp = extract_json(r.get("response_raw", ""))
        json_ok = 1 if resp else 0

        # LOGIC fields
        predicted_detection = ""
        predicted_type = ""
        detection_correct = ""
        classification_correct = ""

        # LogicBench fields
        predicted_answer = ""
        answer_correct = ""

        if task == "detect_fallacy":
            if is_inconclusive:
                predicted_detection = ""
                predicted_type = ""
                detection_correct = 0
                classification_correct = 0
            elif resp:
                detected = resp.get("defect_detected", False)
                if isinstance(detected, str):
                    detected = detected.lower() == "true"
                predicted_detection = "true" if detected else "false"
                predicted_type = resp.get("defect_type", "").lower().strip()

                # All LOGIC examples ARE fallacious → detection = True is correct
                detection_correct = 1 if detected else 0

                # Classification: taxonomy-aware match
                if predicted_type and gt_label and taxonomy_classify(predicted_type, gt_label):
                    classification_correct = 1
                else:
                    classification_correct = 0
            else:
                detection_correct = 0
                classification_correct = 0

        elif task == "answer_question":
            if is_inconclusive:
                predicted_answer = ""
                answer_correct = 0
            elif resp:
                pred = normalize_answer(resp.get("answer", ""))
                predicted_answer = resp.get("answer", "")
                gt_norm = normalize_answer(gt_answer)
                answer_correct = 1 if pred == gt_norm else 0
            else:
                answer_correct = 0

        # Tokens and cost
        total_input = 0
        total_output = 0
        total_cost = 0.0
        for call in r.get("calls", []):
            model = call.get("model", "")
            usage = call.get("usage", {})
            inp = usage.get("input_tokens", 0)
            out = usage.get("output_tokens", 0)
            total_input += inp
            total_output += out
            rates = PRICING.get(model, {"input": 0, "output": 0})
            total_cost += (inp * rates["input"] + out * rates["output"]) / 1_000_000

        route = r.get("route", "")

        rows.append({
            "example_id": eid,
            "condition": cond,
            "condition_name": CONDITION_NAMES.get(cond, f"C{cond}"),
            "task": task,
            "source": source,
            "ground_truth_label": gt_label if source == "LOGIC" else "",
            "ground_truth_answer": gt_answer if source == "LogicBench" else "",
            "reasoning_pattern": reasoning_pattern if source == "LogicBench" else "",
            "fallacy_type": fallacy_type,
            "predicted_detection": predicted_detection,
            "predicted_type": predicted_type,
            "predicted_answer": predicted_answer,
            "detection_correct": detection_correct,
            "classification_correct": classification_correct,
            "answer_correct": answer_correct,
            "inconclusive": is_inconclusive,
            "json_parse_success": json_ok,
            "total_input_tokens": total_input,
            "total_output_tokens": total_output,
            "estimated_cost_usd": f"{total_cost:.6f}",
            "route": route,
        })

    # Write CSV
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} rows to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
