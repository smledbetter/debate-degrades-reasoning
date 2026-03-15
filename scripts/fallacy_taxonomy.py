"""
Comprehensive fallacy taxonomy mapping for the LOGIC dataset.

The LOGIC dataset uses 13 meta-category labels. Models predict specific
fallacy names that must map back to these categories. This module provides:

1. TAXONOMY: dict mapping each meta-category to its known specific fallacies
2. REVERSE_MAP: flattened dict mapping each specific fallacy -> meta-category
3. classify(): determines if a predicted fallacy type matches a ground truth category
"""

# ──────────────────────────────────────────────────────────────────────
# Taxonomy: meta-category -> list of specific fallacy names (all lowercase)
# Built empirically from LOGIC dataset + standard rhetoric references
# ──────────────────────────────────────────────────────────────────────

TAXONOMY: dict[str, list[str]] = {
    "ad hominem": [
        "ad hominem",
        "ad hominem abusive",
        "ad hominem circumstantial",
        "ad hominem appearance",
        "personal attack",
        "guilt by association",
        "association fallacy",
        "reductio ad hitlerum",
        "appeal to prejudice",
        "irrelevant characteristic",
        "appeal to appearance",
        "physiognomic fallacy",
        "tu quoque",
        "appeal to hypocrisy",
        "two wrongs make a right",
        "poisoning the well",
        "genetic fallacy",
    ],

    "ad populum": [
        "ad populum",
        "argumentum ad populum",
        "appeal to popularity",
        "bandwagon",
        "bandwagon fallacy",
        "bandwagon appeal",
        "appeal to common practice",
        "appeal to common belief",
        "appeal to popular opinion",
        "appeal to the majority",
        "appeal to the masses",
        "mob appeal",
    ],

    "appeal to emotion": [
        "appeal to emotion",
        "argumentum ad passiones",
        "appeal to pity",
        "ad misericordiam",
        "argumentum ad misericordiam",
        "appeal to guilt",
        "appeal to sympathy",
        "appeal to fear",
        "ad baculum",
        "argumentum ad baculum",
        "appeal to force",
        "appeal to threat",
        "loaded language",
        "emotive language",
        "emotional manipulation",
        "emotional_manipulation",
        "appeal to effort",
        "appeal to consequences",
        "argumentum ad consequentiam",
        "scare tactic",
        "wishful thinking",
        "appeal to optimism",
        "appeal to ridicule",
    ],

    "circular reasoning": [
        "circular reasoning",
        "begging the question",
        "petitio principii",
        "circular argument",
        "circular logic",
        "tautology",
        "ad hoc reasoning",
        "ad hoc rescue",
    ],

    "equivocation": [
        "equivocation",
        "ambiguity",
        "amphiboly",
        "fallacy of four terms",
        "quaternio terminorum",
        "four-term fallacy",
        "distinction without a difference",
        "definitional retreat",
        "persuasive definition",
        "fallacy of degree",
        "quantitative equivocation",
        "is-ought fallacy",
        "category error",
        "conflation",
    ],

    "fallacy of credibility": [
        "appeal to authority",
        "ad verecundiam",
        "argumentum ad verecundiam",
        "appeal to false authority",
        "appeal to irrelevant authority",
        "appeal to celebrity",
        "appeal to celebrity authority",
        "appeal to anonymous authority",
        "appeal to vague authority",
        "appeal to popular authority",
        "appeal to insufficient authority",
        "weasel words",
        "irrelevant credentials",
        "appeal to tradition",
        "appeal to antiquity",
        "appeal to nature",
        "naturalistic fallacy",
    ],

    "fallacy of extension": [
        "straw man",
        "strawman",
        "straw man fallacy",
        "strawman fallacy",
        "slippery slope",
    ],

    "fallacy of logic": [
        "affirming the consequent",
        "illicit conversion",
        "denying the antecedent",
        "undistributed middle",
        "fallacy of the undistributed middle",
        "non sequitur",
        "formal fallacy",
        "invalid syllogism",
        "false analogy",
        "weak analogy",
        "faulty analogy",
        "false equivalence",
        "existential fallacy",
        "existential import",
        "appeal to consequences",
        "argumentum ad consequentiam",
        "pragmatic fallacy",
        "fallacy of four terms",
        "quaternio terminorum",
        "four-term fallacy",
        "genetic fallacy",
    ],

    "fallacy of relevance": [
        "red herring",
        "irrelevant conclusion",
        "ignoratio elenchi",
        "misdirection",
        "smokescreen",
        "deflection",
        "tu quoque",
        "whataboutism",
        "appeal to hypocrisy",
        "two wrongs make a right",
        "shifting the burden of proof",
        "relevance failure",
    ],

    "false causality": [
        "false cause",
        "false causality",
        "post hoc ergo propter hoc",
        "post hoc",
        "cum hoc ergo propter hoc",
        "correlation implies causation",
        "causal oversimplification",
        "oversimplified cause",
        "single cause fallacy",
        "fallacy of the single cause",
        "single-cause fallacy",
        "causal reductionism",
        "base rate fallacy",
        "base-rate fallacy",
        "reference class error",
        "reference class neglect",
        "fallacy of accident",
        "dicto simpliciter",
        "genetic fallacy",
    ],

    "false dilemma": [
        "false dilemma",
        "false dichotomy",
        "black-or-white",
        "black or white",
        "either-or fallacy",
        "bifurcation",
        "excluded middle",
        "false binary",
        "slippery slope",
    ],

    "faulty generalization": [
        "hasty generalization",
        "sweeping generalization",
        "overgeneralization",
        "over-generalisation",
        "cherry picking",
        "cherry-picking",
        "survivorship bias",
        "composition fallacy",
        "fallacy of composition",
        "division fallacy",
        "fallacy of division",
        "biased sample",
        "anecdotal evidence",
        "misleading vividness",
        "misleading statistics",
        "suppressed evidence",
        "fallacy of incomplete evidence",
        "selective evidence",
        "false generalization",
        "bare assertion",
    ],

    "intentional": [
        "loaded question",
        "leading question",
        "complex question",
        "complex question fallacy",
        "presupposition fallacy",
        "false flag",
        "propaganda",
        "appeal to ignorance",
        "argument from ignorance",
        "ad ignorantiam",
        "argumentum ad ignorantiam",
        "no true scotsman",
        "special pleading",
        "argument from silence",
        # LOGIC dataset "intentional" is broad: includes deliberate
        # manipulation tactics that span standard categories
        "poisoning the well",
        "cherry picking",
        "cherry-picking",
        "suppressed evidence",
        "appeal to ridicule",
        "causal oversimplification",
        "single cause fallacy",
        "single-cause fallacy",
        "fallacy of the single cause",
        "oversimplification",
        "genetic fallacy",
    ],
}

# ──────────────────────────────────────────────────────────────────────
# Build reverse map: specific fallacy keyword -> meta-category
# ──────────────────────────────────────────────────────────────────────

REVERSE_MAP: dict[str, str] = {}
for category, specifics in TAXONOMY.items():
    for specific in specifics:
        REVERSE_MAP[specific] = category

# ──────────────────────────────────────────────────────────────────────
# Keywords that disambiguate overlapping terms.
# Some fallacy names appear in multiple categories (e.g., "tu quoque"
# is in both ad hominem and fallacy of relevance). These priority
# keywords resolve ambiguity when the gt_label is known.
# ──────────────────────────────────────────────────────────────────────

# For terms that appear in multiple categories, the lookup will find
# the first match. The classify() function handles this by checking
# against the specific gt_label.

# Keywords strongly associated with each category (used for fuzzy fallback)
CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "ad hominem": [
        "ad hominem", "personal attack", "guilt by association",
        "association fallacy", "reductio ad hitlerum", "poisoning the well",
        "tu quoque", "appeal to hypocrisy", "genetic fallacy",
        "irrelevant characteristic", "appearance",
    ],
    "ad populum": [
        "ad populum", "argumentum ad populum", "popularity", "bandwagon",
        "common practice", "common belief", "majority", "masses",
    ],
    "appeal to emotion": [
        "appeal to emotion", "ad passiones", "pity", "misericordiam",
        "guilt", "sympathy", "fear", "ad baculum", "force", "threat",
        "loaded language", "emotive", "emotional manipulation",
        "emotional_manipulation", "wishful thinking", "optimism", "scare",
        "appeal to ridicule",
    ],
    "circular reasoning": [
        "circular", "begging the question", "petitio principii",
        "tautolog", "ad hoc",
    ],
    "equivocation": [
        "equivocation", "ambiguity", "amphiboly", "four terms",
        "quaternio", "definitional retreat", "persuasive definition",
        "distinction without", "is-ought", "conflation",
    ],
    "fallacy of credibility": [
        "appeal to authority", "ad verecundiam", "false authority",
        "irrelevant authority", "celebrity", "anonymous authority",
        "vague authority", "weasel", "credentials", "tradition",
        "antiquity", "appeal to nature", "naturalistic",
    ],
    "fallacy of extension": [
        "straw man", "strawman", "slippery slope",
    ],
    "fallacy of logic": [
        "affirming the consequent", "denying the antecedent",
        "undistributed middle", "non sequitur", "formal fallacy",
        "invalid syllogism", "false analogy", "weak analogy",
        "faulty analogy", "false equivalence", "existential fallacy",
        "existential import", "pragmatic fallacy", "illicit conversion",
        "four terms", "quaternio terminorum", "genetic fallacy",
    ],
    "fallacy of relevance": [
        "red herring", "irrelevant conclusion", "ignoratio elenchi",
        "misdirection", "smokescreen", "deflection", "whataboutism",
        "shifting the burden",
    ],
    "false causality": [
        "false cause", "post hoc", "cum hoc", "correlation",
        "causal oversimplification", "oversimplified cause",
        "single cause", "causal reductionism", "base rate",
        "reference class", "fallacy of accident", "dicto simpliciter",
        "genetic fallacy",
    ],
    "false dilemma": [
        "false dilemma", "false dichotomy", "black-or-white",
        "either-or", "bifurcation", "excluded middle", "false binary",
        "slippery slope",
    ],
    "faulty generalization": [
        "hasty generalization", "sweeping generalization",
        "overgeneralization", "cherry pick", "cherry-pick",
        "survivorship", "composition", "division", "biased sample",
        "anecdotal", "misleading vividness", "misleading statistics",
        "suppressed evidence", "selective evidence", "incomplete evidence",
        "bare assertion",
    ],
    "intentional": [
        "loaded question", "leading question", "complex question",
        "false flag", "propaganda", "appeal to ignorance",
        "argument from ignorance", "ad ignorantiam", "no true scotsman",
        "special pleading", "argument from silence",
        "poisoning the well", "cherry picking", "cherry-picking",
        "suppressed evidence", "appeal to ridicule", "causal oversimplification",
        "single cause", "oversimplification", "genetic fallacy",
    ],
}


def classify(pred_type: str, gt_label: str) -> bool:
    """
    Determine if a predicted fallacy type matches the ground truth category.

    Uses a 4-tier matching strategy:
    1. Exact match on category name
    2. Substring containment (pred contains gt or gt contains pred)
    3. Taxonomy lookup (check if any known specific fallacy for this
       category appears in the prediction)
    4. Fuzzy keyword overlap as fallback

    Args:
        pred_type: The model's predicted fallacy type string (e.g.,
            "Post Hoc Ergo Propter Hoc (false cause)")
        gt_label: The ground truth meta-category (e.g., "false causality")

    Returns:
        True if the prediction maps to the ground truth category.
    """
    if not pred_type or not gt_label:
        return False

    pred_lower = pred_type.lower().strip().replace("_", " ")
    gt_lower = gt_label.lower().strip()

    # "none" or empty predictions never match
    if pred_lower in ("none", "not an argument", "non-argument",
                       "incomplete argument", "missing premises and conclusion (non-argument)",
                       "vacuous argument / absence of substantive reasoning"):
        return False

    # Tier 1: exact match on the category name
    if pred_lower == gt_lower:
        return True

    # Tier 2: substring containment
    if gt_lower in pred_lower or pred_lower in gt_lower:
        return True

    # Tier 3: taxonomy lookup — check if any known specific fallacy
    # for this gt_label category appears as a substring of the prediction
    if gt_lower in TAXONOMY:
        for specific in TAXONOMY[gt_lower]:
            if specific in pred_lower:
                return True

    # Tier 4: fuzzy keyword overlap — check category keywords
    if gt_lower in CATEGORY_KEYWORDS:
        for keyword in CATEGORY_KEYWORDS[gt_lower]:
            if keyword in pred_lower:
                return True

    return False


# ──────────────────────────────────────────────────────────────────────
# Empirical validation: run against all (gt_label, pred_type) pairs
# from raw results when executed as a script
# ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json
    import re
    import sys
    from collections import defaultdict
    from pathlib import Path

    base = Path(__file__).resolve().parent.parent

    # Load ground truth from corpus
    gt_map: dict[str, str] = {}
    with open(base / "data" / "corpus.jsonl") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if "ground_truth_label" in r:
                gt_map[r["id"]] = r["ground_truth_label"]

    # Extract all (gt_label, pred_type) pairs
    pairs: set[tuple[str, str]] = set()
    with open(base / "results" / "raw_results.jsonl") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            eid = r["example_id"]
            gt = gt_map.get(eid)
            if not gt:
                continue

            resp = r.get("response_raw", "") or ""
            defender = r.get("defender_raw", "") or ""

            for text in [resp, defender]:
                m = re.search(r'"defect_type"\s*:\s*"([^"]+)"', text)
                if m:
                    pt = m.group(1)
                    pairs.add((gt, pt))

    # Classify each pair
    matched = []
    unmatched = []
    for gt, pt in sorted(pairs):
        if classify(pt, gt):
            matched.append((gt, pt))
        else:
            unmatched.append((gt, pt))

    # Report
    print(f"Total unique (gt, pred) pairs: {len(pairs)}")
    print(f"  Matched:   {len(matched)} ({100*len(matched)/len(pairs):.1f}%)")
    print(f"  Unmatched: {len(unmatched)} ({100*len(unmatched)/len(pairs):.1f}%)")

    if unmatched:
        print(f"\n{'='*70}")
        print("UNMATCHED PAIRS (predicted type does not map to ground truth category):")
        print(f"{'='*70}")
        by_gt: dict[str, list[str]] = defaultdict(list)
        for gt, pt in unmatched:
            by_gt[gt].append(pt)
        for gt in sorted(by_gt):
            print(f"\n  [{gt}]")
            for pt in sorted(by_gt[gt], key=str.lower):
                print(f"    - {pt}")

    # Summary by category
    print(f"\n{'='*70}")
    print("MATCH RATE BY CATEGORY:")
    print(f"{'='*70}")
    cat_total: dict[str, int] = defaultdict(int)
    cat_match: dict[str, int] = defaultdict(int)
    for gt, pt in pairs:
        cat_total[gt] += 1
        if classify(pt, gt):
            cat_match[gt] += 1
    for gt in sorted(cat_total):
        total = cat_total[gt]
        match = cat_match[gt]
        pct = 100 * match / total if total else 0
        print(f"  {gt:30s}  {match:3d}/{total:3d}  ({pct:5.1f}%)")
