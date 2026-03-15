"""
Download LOGIC dataset, stratified-sample 120 examples (8-10 per fallacy type).
Download LogicBench, sample 75 examples (3 per reasoning pattern).
Output: data/corpus.jsonl
"""
import json
import random
from pathlib import Path
from datasets import load_dataset

random.seed(42)
output = Path("data/corpus.jsonl")
output.parent.mkdir(parents=True, exist_ok=True)

# --- LOGIC dataset ---
ds = load_dataset("tasksource/logical-fallacy", split="train")

by_label = {}
for row in ds:
    label = row["logical_fallacies"]
    text = row["source_article"]
    if label not in by_label:
        by_label[label] = []
    by_label[label].append(text)

corpus = []
for label, texts in by_label.items():
    sample_size = min(10, len(texts))
    sampled = random.sample(texts, sample_size)
    for i, text in enumerate(sampled):
        corpus.append({
            "id": f"LOGIC-{label.replace(' ', '_')}-{i:03d}",
            "source": "LOGIC",
            "text": text,
            "ground_truth_label": label,
            "task": "detect_fallacy"
        })

print(f"LOGIC: {len(corpus)} examples across {len(by_label)} fallacy types")

# --- LogicBench dataset ---
import subprocess

lb_dir = Path("data/LogicBench")
if not lb_dir.exists():
    subprocess.run([
        "git", "clone", "--depth", "1",
        "https://github.com/Mihir3009/LogicBench.git",
        str(lb_dir)
    ], check=True)

# Discover the actual structure
lb_count = 0

# Try LogicBench(Eval)/BQA first
for eval_dir_name in ["LogicBench(Eval)", "LogicBench_Eval", "logicbench_eval"]:
    lb_eval = lb_dir / "data" / eval_dir_name / "BQA"
    if lb_eval.exists():
        break
else:
    # Search for BQA directory
    import glob
    bqa_dirs = list(lb_dir.rglob("BQA"))
    if bqa_dirs:
        lb_eval = bqa_dirs[0]
    else:
        # Fallback: find all JSON files
        lb_eval = None
        print("WARNING: Could not find BQA directory. Searching for JSON files...")

if lb_eval and lb_eval.exists():
    for logic_type_dir in sorted(lb_eval.iterdir()):
        if not logic_type_dir.is_dir():
            continue
        logic_type = logic_type_dir.name

        for pattern_dir in sorted(logic_type_dir.iterdir()):
            if not pattern_dir.is_dir():
                continue
            pattern = pattern_dir.name

            json_files = list(pattern_dir.glob("*.json"))
            if not json_files:
                json_files = list(pattern_dir.glob("**/*.json"))

            # LogicBench format: {type, axiom, samples: [{id, context, qa_pairs: [{question, answer}]}]}
            qa_examples = []
            for jf in json_files:
                try:
                    with open(jf) as f:
                        data = json.load(f)
                    if isinstance(data, dict) and "samples" in data:
                        for sample in data["samples"]:
                            context = sample.get("context", "")
                            for qa in sample.get("qa_pairs", []):
                                if context and qa.get("question"):
                                    qa_examples.append({
                                        "context": context,
                                        "question": qa["question"],
                                        "answer": qa["answer"]
                                    })
                    elif isinstance(data, list):
                        for item in data:
                            context = item.get("context", item.get("premise", ""))
                            question = item.get("question", item.get("query", ""))
                            answer = item.get("answer", item.get("label", ""))
                            if context and question:
                                qa_examples.append({"context": context, "question": question, "answer": answer})
                except Exception as e:
                    print(f"  Warning: could not parse {jf}: {e}")

            sampled = random.sample(qa_examples, min(3, len(qa_examples))) if qa_examples else []
            for i, ex in enumerate(sampled):
                corpus.append({
                    "id": f"LB-{logic_type[:4]}-{pattern}-{i:03d}",
                    "source": "LogicBench",
                    "logic_type": logic_type,
                    "reasoning_pattern": pattern,
                    "context": ex["context"],
                    "question": ex["question"],
                    "ground_truth_answer": ex["answer"],
                    "task": "answer_question"
                })
                lb_count += 1

print(f"LogicBench: {lb_count} examples")
print(f"Total corpus: {len(corpus)} examples")

with open(output, "w") as f:
    for item in corpus:
        f.write(json.dumps(item) + "\n")

print(f"Written to {output}")
