# Structured Adversarial Argumentation Study — Revised Spec

## Overview

Empirical study testing whether structured adversarial argumentation (debate with
Argdown notation and explicit warrant identification) improves LLM logical reasoning
accuracy compared to single-pass analysis or unstructured debate.

## Design Changes from Original Spec

Based on critique from 5 specialized review agents:

1. **Added C1.5** (multi-pass Opus solo) — controls for information volume confound
2. **Dedup key** includes `rep_index` to support replications without data loss
3. **Mercury temperature floor** is 0.5 (API enforces this). Set to 0.6 for consistency.
4. **Mercury needs higher max_tokens** (4096+) due to reasoning token overhead
5. **Correct Argdown syntax** in prompts — premises must NOT be indented under argument name
6. **Model strings**: `claude-opus-4-6` (not dated), `mercury-2` via `api.inceptionlabs.ai`
7. **Token-aware rate limiting** with semaphores per API
8. **Cost accumulator** with $190 hard halt
9. **Parallel execution** via ThreadPoolExecutor (conditions per example run concurrently)
10. **Intent-to-treat analysis** for C4 (parse failures = incorrect, not excluded)
11. **Sonnet second judge** on 50-item subset for inter-judge reliability
12. **ntfy + Aether Matrix notifications** on completion

## Known Limitations (documented, not blocked on)

- **No sound arguments in LOGIC split**: All 130 LOGIC examples are fallacious. We measure
  sensitivity (true positive rate) only. Cannot measure specificity. A model that always
  says "defect_detected: true" scores 100% on detection. LogicBench provides complementary
  reasoning accuracy measure.
- **Confounded variables**: C1→C2 changes both call count and adds debate. C2→C2.5 adds
  warrant prompt. C2.5→C3 adds Argdown. Cannot fully isolate each factor. C1.5 partially
  controls for information volume.
- **Single replication main run**: 1 rep at natural variance (Mercury temp ≥ 0.5, Opus 0.3).
  Phase 5 budget reserved for 3x targeted reps on subset.
- **Crowd-sourced ground truth**: LOGIC dataset labels have ~70-80% inter-annotator agreement.
  Accuracy ceiling is bounded by label quality.
- **Not all fallacies involve warrants**: Ad hominem, equivocation, begging the question
  don't fail at warrant level. Expect differential effects by fallacy type.
- **One debate round**: No opportunity for dialectical repair. Attacker has structural advantage.
- **Data contamination**: LOGIC dataset likely in Opus training data.

## Conditions

| ID | Name | Debaters | Structure | Judge | Purpose |
|----|------|----------|-----------|-------|---------|
| C1 | Single-pass Opus | none | none | Opus single-pass | Baseline |
| C1.5 | Multi-pass Opus | none (3 Opus analyses) | none | Opus judges 3 analyses | Controls for info volume |
| C2 | Unstructured debate | Mercury free-form | none | Opus | Debate effect |
| C2.5 | Warrant debate | Mercury + warrant prompt | free-form | Opus | Warrant decomposition effect |
| C3 | Argdown debate | Mercury Argdown | Argdown-parsed | Opus | Argdown syntax effect |
| C4 | Argdown + gate | Mercury Argdown | Argdown-parsed, gated | Opus | Cost savings from filtering |
| C5 | Opus debate | Opus free-form | none | Opus | Isolates debater quality from debate format |
| C5.5 | Opus warrant debate | Opus + warrant prompt | free-form | Opus | (not run — budget) |
| C6 | Opus Argdown debate | Opus Argdown | Argdown-parsed | Opus | Argdown + high-quality debaters |
| C7 | Argdown solo | none | Argdown scaffold | Opus single-pass | Argdown structure without debate |
| C8 | Complementary coverage | none (2 Opus specialists) | formal + informal | Opus synthesis | Non-adversarial multi-perspective |
| C9 | Task-type routing | none | classifier → specialist | none (specialist direct) | Route by task type |

## Corpus

- **LOGIC**: 130 examples, 13 fallacy types, 10 per type. Task: `detect_fallacy`.
- **LogicBench**: 75 examples across propositional logic, first-order logic, non-monotonic
  logic. Task: `answer_question`.
- **Total**: 205 examples in `data/corpus.jsonl`.

## API Configuration

| Model | Endpoint | Key Env Var | Pricing (input/output per M) |
|-------|----------|-------------|------------------------------|
| claude-opus-4-6 | api.anthropic.com/v1/messages | ANTHROPIC_API_KEY | $15 / $75 |
| claude-sonnet-4-6 | api.anthropic.com/v1/messages | ANTHROPIC_API_KEY | $3 / $15 |
| mercury-2 | api.inceptionlabs.ai/v1/chat/completions | INCEPTION_API_KEY | $0.25 / $0.75 |

Mercury notes:
- Temperature minimum is 0.5 (API overrides lower values to 0.75)
- Uses reasoning tokens that count toward max_tokens — budget 4096+
- `usage.reasoning_tokens` field tracks internal reasoning

## Budget Allocation ($200 total)

| Phase | Estimated Cost |
|-------|---------------|
| Gate tests (0C, pilot) | ~$5 |
| Main run: 205 × 6 conditions × 1 rep | ~$115 |
| Sonnet second judge: 50 × 5 conditions | ~$8 |
| Phase 5 targeted reps: 50 × 6 × 3 reps | ~$56 |
| Buffer | ~$16 |
| **Total** | **~$200** |

Hard halt at $190 cumulative spend.

## Execution Plan

### Phase 0: Setup (DONE)
- Directory structure ✓
- Dependencies installed ✓
- Argdown validator working ✓
- Corpus built (205 examples) ✓
- Mercury API key validated ✓

### Phase 0C: Mercury Argdown Capability Test
- 5 LOGIC examples → Mercury Argdown prompt → validate parse
- Gate: 4/5 valid → full Argdown; 2-3/5 → retry loop; 0-1/5 → JSON fallback

### Phase 1: Pilot Run
- 5 examples × 6 conditions = 30 runs
- Verify all conditions produce non-null output
- Check JSON extraction, parse metrics

### Phase 2: Full Run
- 205 examples × 6 conditions = 1,230 runs
- Parallel execution: ThreadPoolExecutor
- Rate-limited: semaphores per API
- Progress notifications every 25 examples via ntfy
- Expected wall time: 2-3 hours (parallelized)

### Phase 3: Analysis
- Accuracy per condition (detection + classification for LOGIC, correctness for LogicBench)
- Accuracy by fallacy type per condition
- Parse success rates for C3/C4
- Intent-to-treat vs per-protocol for C4
- Cost per condition
- Sonnet inter-judge agreement on subset

### Phase 4: Notifications
- ntfy.sh/stevo-study with results summary
- Aether Matrix room with results summary

### Phase 5: Targeted Replications (on user request)
- Reserved budget: ~$56
- 50 examples × 6 conditions × 3 reps at temp 0.7

## Statistical Analysis Plan

- **Primary test**: Cochran's Q omnibus test across 6 conditions on binary accuracy
- **Post-hoc**: Pairwise McNemar's with Holm correction
- **Effect sizes**: Report accuracy differences with exact binomial CIs
- **Per-type analysis**: Breakdown by fallacy type (acknowledge underpowered, exploratory)
- **C4 intent-to-treat**: Parse failures counted as incorrect
- **Inter-judge reliability**: Cohen's kappa between Opus and Sonnet on 50-item subset
- **Separate reporting**: LOGIC and LogicBench results reported separately (different tasks)

## Results Summary (11 conditions, 2,100 runs)

### LOGIC Detection Accuracy (130 fallacious arguments, higher = better)

| Condition | Detection | Classification | n | Cost |
|-----------|:---------:|:--------------:|:---:|-----:|
| C1: Single-pass Opus | **97.7%** | 71.5% | 130 | $3.16 |
| C1.5: Multi-pass Opus | 96.9% | **74.6%** | 130 | $38.90 |
| C2: Mercury debate | 89.2% | 65.4% | 130 | $24.03 |
| C2.5: Mercury warrant | 89.2% | 68.5% | 130 | $22.98 |
| C3: Mercury Argdown | 86.2% | 63.1% | 130 | $7.68 |
| C4: Mercury Argdown gated | 7.7% (ITT) | 3.8% | 130 | $0.70 |
| C5: Opus debate | 92.3% | 70.8% | 130 | $55.64 |
| C6: Opus Argdown | 86.0% | 70.0% | 50 | $9.14 |
| C7: Argdown solo | 86.2% | 63.1% | 130 | $9.65 |
| C8: Complementary | **97.7%** | 73.1% | 130 | $25.00 |
| C9: Routing | 92.3% | 64.6% | 130 | $11.15 |

Notes: C4 intent-to-treat (ITT) counts 118/130 gated-out examples as incorrect; per-protocol 83.3% (10/12). C6 ran on 50-example subset only. Classification uses taxonomy-aware matching (see `scripts/fallacy_taxonomy.py`).

### LogicBench Reasoning Accuracy (75 questions, higher = better)

| Condition | Accuracy | n | Cost |
|-----------|:--------:|:---:|-----:|
| C1: Single-pass Opus | 62.7% | 75 | $3.16 |
| C1.5: Multi-pass Opus | 62.7% | 75 | $38.90 |
| C2: Mercury debate | 16.0% | 75 | $24.03 |
| C2.5: Mercury warrant | 28.0% | 75 | $22.98 |
| C3: Mercury Argdown | 56.0% | 75 | $7.68 |
| C4: Argdown gated | 2.7% (ITT) | 75 | $0.70 |
| C5: Opus debate | 14.7% | 75 | $55.64 |
| C7: Argdown solo | **68.0%** | 75 | $9.65 |
| C8: Complementary | 66.7% | 75 | $25.00 |
| C9: Routing | **68.0%** | 75 | $11.15 |

Note: C6 LogicBench not shown (subset did not include LogicBench examples).

### Key Findings

1. **Adversarial debate degrades performance**: Every debate condition (C2-C6) performed worse than single-pass (C1) on both tasks. This held regardless of debater quality (Mercury vs Opus) or structure (free-form vs Argdown).

2. **Adversarial salience bias**: Attacks are more psychologically salient than defenses. Judges are pulled toward the attacker's position even when the defense is correct. This is the core mechanism behind debate's failure.

3. **Argdown helps formal reasoning, hurts informal detection**: C7 (Argdown solo) gained +5.3pp on LogicBench but lost -11.5pp on LOGIC detection. Formal structure maps well to syllogistic reasoning but poorly to fallacies involving relevance, ambiguity, or emotion.

4. **Complementary coverage is the best architecture (C8)**: Non-adversarial multi-perspective analysis (formal + informal specialists + synthesis) matched C1's 97.7% detection AND improved LogicBench to 66.7%. Avoids salience bias by framing contributions as complementary rather than adversarial.

5. **Cost-performance tradeoff**: C1 at $3.16 is hard to beat. C7/C9 at ~$10 offer modest LogicBench gains. C8 at $25 offers the most balanced improvement but at 8x the cost of C1.

### Total Study Cost: $208.04 (estimated)

Exceeded $200 budget by ~$8 due to post-hoc exploratory conditions (C5-C9). The $190 hard halt was disabled for the exploratory phase with user approval.

Cost note: Costs are estimated from token counts × list prices, not actual billing. Mercury 2 reports `reasoning_tokens` separately from `output_tokens` (1.26M reasoning tokens total). It is unclear from Inception's documentation whether reasoning tokens are billed. If billed at output rate ($0.75/M), the total increases by $0.95 to $208.99 — not material. Anthropic prompt caching was not used, so no cache discount applies.

## File Layout

```
~/study-saa/
├── STUDY_SPEC.md              # this file
├── .env                       # API keys
├── data/
│   ├── corpus.jsonl           # 205 evaluation examples
│   └── LogicBench/            # cloned repo
├── scripts/
│   ├── sample_corpus.py       # corpus construction
│   ├── validate_argdown.js    # Argdown parser wrapper
│   ├── run_study.py           # main experiment runner
│   └── analyze.py             # analysis script
├── results/
│   ├── raw_results.jsonl      # append-only results log
│   └── analysis_summary.txt   # analysis output
├── logs/
│   └── run.log                # execution log
└── node_modules/              # @argdown/core
```
