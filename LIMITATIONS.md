# Limitations

Comprehensive accounting of study limitations for white paper transparency.

## Measurement Limitations

### No specificity measure for LOGIC
All 130 LOGIC examples are fallacious arguments. We measure **sensitivity only** (true positive rate for fallacy detection). A model that always outputs `defect_detected: true` would score 100%. We cannot measure false positive rate because there are no sound arguments in the corpus. LogicBench provides a complementary measure of reasoning accuracy on non-fallacious logical problems.

### Crowd-sourced ground truth
The LOGIC dataset labels have approximately 70-80% inter-annotator agreement in the original annotation study. Our accuracy ceiling is bounded by label quality. Some "incorrect" model outputs may reflect genuine label errors.

### Single replication
The main run uses 1 replication per (example, condition). Mercury temperature was 0.6 (above the 0.5 API floor), Opus was 0.3. We have no estimate of within-condition variance. The planned Phase 5 targeted replications (3 reps on 50-example subset) were not executed.

### Data contamination
The LOGIC dataset (from `tasksource/logical-fallacy`) is publicly available on HuggingFace and was likely in Claude Opus's training data. LogicBench is from a GitHub repository also likely seen during training. We cannot rule out memorization effects. This affects all conditions equally, so relative comparisons remain valid, but absolute accuracy numbers may be inflated.

## Design Limitations

### Confounded variables
- C1→C2 changes both call count AND adds debate framing
- C2→C2.5 adds warrant prompt (single factor change)
- C2.5→C3 adds Argdown structure (single factor change)
- C1.5 partially controls for information volume but uses a different prompt structure than debate conditions
- Post-hoc conditions (C5-C9) were not pre-registered and should be treated as exploratory

### One debate round
All debate conditions use a single round: proposer → attacker → defender → judge. There is no opportunity for dialectical repair (debaters cannot respond to each other's points across rounds). The attacker has a structural advantage because they speak after the proposer but before the defender, and the defender must address the attacker's points without seeing the judge's reasoning.

### Not all fallacies involve warrants
The Toulmin warrant model (C2.5, C5.5) assumes fallacies fail at the warrant level. But ad hominem, equivocation, begging the question, and other fallacy types don't primarily involve warrant failure. Expect (and observe) differential effects by fallacy type.

### Mercury as debater quality
Mercury 2 (diffusion LLM by Inception Labs) is substantially less capable than Claude Opus at structured reasoning. The Mercury debate conditions (C2-C4) conflate debate format effects with debater quality effects. C5 (Opus debates Opus) was added post-hoc to disentangle these, but the sequence is exploratory.

### C6 subset
C6 (Opus Argdown debate) ran on only 50 examples (5 of 13 fallacy types). Results are not directly comparable to full-corpus conditions on overall metrics and have wider confidence intervals.

## Statistical Limitations

### Multiple comparisons
With 11 conditions, there are 55 pairwise comparisons. Even with Holm-Bonferroni correction, the family-wise error rate is a concern given the small sample sizes per condition.

### Small per-type samples
Each fallacy type has only 10 examples. Per-type breakdowns are exploratory and severely underpowered. A 20-percentage-point difference (e.g., 80% vs 60%) is not statistically significant at n=10.

### No inter-judge reliability
The spec called for Cohen's kappa between Opus and Sonnet judges on a 50-item subset. This was not executed. We cannot assess whether Opus judge ratings are idiosyncratic.

### Post-hoc condition proliferation
C5-C9 were added iteratively based on observed results. This is hypothesis-generating, not hypothesis-confirming. The decision to add each condition was motivated by specific patterns in prior results, introducing researcher degrees of freedom.

## Practical Limitations

### Cost asymmetry
Conditions vary dramatically in cost ($0.70 for C4 to $55.64 for C5 at full corpus). Cost-effectiveness comparisons must account for this. C1 at $3.16 sets a very high bar for any multi-call architecture to justify its added cost.

### API-dependent reproducibility
Results depend on specific model versions (claude-opus-4-6, mercury-2) at a specific point in time. Model behavior may change with updates. The study captures a snapshot, not a stable benchmark.

### Argdown parse failure rates
Mercury's Argdown parse rates were very low (attacker: 4.4-8.3%, defender: 0.5-1.0%). Even Opus Argdown parse rates for attacker/defender were moderate (52%/18% in C6). The Argdown conditions are partially measuring prompt compliance, not just reasoning quality.

### No human evaluation
All evaluation is automated (JSON extraction + string matching for detection, normalized answer comparison for LogicBench). No human reviewed model outputs for quality, coherence, or reasoning validity beyond the binary correct/incorrect labels.
