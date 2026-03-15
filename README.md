# Single-Round Debate Degrades LLM Reasoning in Symmetric Settings

**Steven M. Ledbetter** | March 2026

## Key Finding

Every single-round adversarial debate condition tested makes LLM reasoning worse in symmetric settings (same model, same information for debaters and judge). The degradation persists when frontier-model debaters replace cheap ones — the problem is the format, not the capability.

| | Baseline (C1) | Best Debate (C5) | Complementary (C8) |
|---|---|---|---|
| Fallacy Detection | **97.7%** | 92.3% | **97.7%** |
| Formal Reasoning | **62.7%** | 14.7% | 66.7% |
| Cost | $3.16 | $55.64 | $25.00 |

## Results at a Glance

![LOGIC Detection Accuracy](figures/fig1_detection.png)
*Figure 1: Fallacy detection accuracy across 11 conditions. Every debate condition (red/orange) falls below the single-pass baseline (green dashed line).*

![LogicBench Accuracy](figures/fig2_logicbench.png)
*Figure 2: Formal reasoning accuracy. Free-form debate (C2, C5) collapses to ~15%. Argdown structure rescues cheap-model debate by 3.5x (C2→C3: 16%→56%).*

![Heatmap](figures/fig3_heatmap.png)
*Figure 3: Detection accuracy by fallacy type and condition. Appeal to emotion and intentional fallacies are most vulnerable to debate-induced degradation.*

![Cost vs Accuracy](figures/fig4_cost_accuracy.png)
*Figure 4: Cost-accuracy tradeoff. C1 (single-pass baseline) dominates on cost. C8 (complementary) is the only multi-agent architecture on the Pareto frontier.*

![Degradation Pattern](figures/fig5_degradation.png)
*Figure 5: The core finding — debate degrades both benchmarks relative to baseline, while complementary coverage preserves performance.*

![Routing Analysis](figures/fig6_routing.png)
*Figure 6: C9 routing analysis. The classifier over-routes to formal analysis (112/130), missing informal fallacies.*

## Paper

The full paper is [`draft-2.md`](draft-2.md) (the current and canonical draft).

**Abstract:** The dominant proposal for scalable AI oversight is adversarial debate. I tested it in the symmetric setting across 2,100 evaluations, 11 conditions, two benchmarks, and two LLMs. Every single-round debate condition scores lower than single-pass baseline. Debater capability does not explain the degradation. Structure partially rescues what capability cannot — Argdown notation improves cheap-model debate on formal reasoning by 3.5x. The only architecture that reliably matches baseline is complementary coverage, a non-adversarial synthesis of specialist analyses. Debate requires information or capability asymmetry to provide net benefit.

## Study Design

- **2,100 evaluations** across 11 experimental conditions
- **Two benchmarks:** LOGIC (130 fallacy detection problems, 13 types) and LogicBench (75 formal reasoning problems)
- **Two LLMs:** Claude Opus 4.6 (judge + frontier debater), Mercury 2 (cheap debater)
- **Total cost:** $208.04
- **Pre-registered conditions:** C1–C4. **Exploratory:** C5–C9 (added post-hoc, documented transparently)

| Condition | Type | Description |
|---|---|---|
| C1 | Baseline | Single-pass Opus analysis |
| C1.5 | Control | Multi-pass: 3 Opus analyses + judge |
| C2 | Debate | Mercury free-form debate |
| C2.5 | Debate | Mercury debate with warrant decomposition |
| C3 | Debate | Mercury debate with Argdown notation |
| C4 | Debate | Mercury Argdown debate with quality gate |
| C5 | Debate | Opus free-form debate (frontier debaters) |
| C6 | Debate | Opus Argdown debate (50-example subset) |
| C7 | Structure | Argdown analysis without debate |
| C8 | Cooperative | Complementary coverage (formal + informal specialists) |
| C9 | Cooperative | Task-type routing to specialists |

## Five Contributions

1. **Debate degrades symmetric reasoning.** Every debate condition scores below baseline on both benchmarks (Cochran's Q > 220, p < 0.000001).
2. **Capability doesn't explain it.** Frontier debaters produce no detectable improvement over cheap debaters (LogicBench: 14.7% vs 16.0%, n.s.).
3. **Structure rescues capability.** Argdown notation improves cheap-model debate 3.5x on formal reasoning (16%→56%) while hurting informal detection (-11.5pp).
4. **Complementary coverage works.** Non-adversarial specialist synthesis matches baseline without degradation.
5. **Reusable tool released.** The complementary coverage architecture is available as a Claude Code skill.

## Repository Structure

```
├── draft-2.md                 # Full paper (canonical draft)
├── STUDY_SPEC.md              # Pre-registered study specification
├── LIMITATIONS.md             # Comprehensive limitations accounting
├── data/
│   ├── corpus.jsonl           # 205 evaluation examples (130 LOGIC + 75 LogicBench)
│   └── LogicBench/            # LogicBench dataset files
├── results/
│   ├── raw_results.jsonl      # All 2,100 evaluation results with full API responses
│   ├── analysis_full.txt      # Per-condition accuracy breakdowns
│   ├── per_example.csv        # Per-example results for reanalysis
│   └── statistical_tests.txt  # Full statistical analysis (Cochran's Q, McNemar's, CIs)
├── figures/
│   ├── fig1_detection.png/svg # LOGIC detection accuracy by condition
│   ├── fig2_logicbench.png/svg# LogicBench accuracy by condition
│   ├── fig3_heatmap.png/svg   # Detection accuracy heatmap (fallacy type x condition)
│   ├── fig4_cost_accuracy.png/svg # Cost vs accuracy scatter
│   ├── fig5_degradation.png/svg   # Grouped bar: baseline vs debate vs complementary
│   └── fig6_routing.png/svg   # C9 routing analysis
├── scripts/
│   ├── run_study.py           # Main experiment runner
│   ├── analyze.py             # Results analysis
│   ├── generate_figures.py    # Figure generation (matplotlib)
│   ├── statistical_tests.py   # Statistical analysis (Cochran's Q, McNemar's)
│   ├── export_csv.py          # Export per-example CSV
│   ├── fallacy_taxonomy.py    # Fallacy classification taxonomy
│   ├── sample_corpus.py       # Corpus construction
│   └── validate_argdown.js    # Argdown parser wrapper
├── prompts/                   # All 34 prompt templates used across conditions
│   ├── c1_single_pass.md
│   ├── c2_proposer.md
│   ├── c2_attacker.md
│   ├── c2_defender.md
│   ├── c2_judge.md
│   ├── c8_formal_analyst.md
│   ├── c8_informal_analyst.md
│   ├── c8_synthesis_judge.md
│   └── ... (34 total)
├── logs/                      # Experiment execution logs
├── requirements.txt           # Python dependencies
└── LICENSE                    # MIT
```

## Reproducing

```bash
pip install -r requirements.txt
npm install @argdown/core  # for Argdown validation

# Run the full study (requires ANTHROPIC_API_KEY and INCEPTION_API_KEY)
python scripts/run_study.py

# Analyze results
python scripts/analyze.py
python scripts/statistical_tests.py
python scripts/export_csv.py

# Generate figures
python scripts/generate_figures.py
```

## Key Limitations

- **Single-round debate only.** Multi-round debate might overcome the degradation. The theoretical guarantee of Irving et al. (2018) depends on sufficient rounds.
- **Mechanism not isolated.** Five candidate explanations (judge overweighting attacks, position bias, role-assignment artifacts, sycophancy, prompt artifacts) are listed but not disentangled.
- **C8 confound.** Complementary coverage removes adversarial framing AND adds task specialization. Cannot attribute advantage to either alone.
- **Single replication.** No within-condition variance estimates.
- **Near-ceiling LOGIC baseline.** 97.7% leaves little room for improvement — any perturbation is expected to degrade.

See [`LIMITATIONS.md`](LIMITATIONS.md) for the full accounting.

## Related Work

This paper establishes a boundary condition for the debate literature:

- **Information-asymmetric** (Khan et al., 2024 ICML Best Paper): Debate helps. Debaters reveal information the judge lacks.
- **Capability-asymmetric** (Kenton et al., 2024 NeurIPS): Debate helps. Stronger debaters transfer capability to weaker judges.
- **Symmetric** (this study): Debate hurts. Same model, same information — format degrades performance.

Companion study: [Structure Beats Scale](https://github.com/smledbetter/structure-beats-scale) — convergent findings on structured cooperation vs. brute-force scaling in code generation.

## Citation

```
Ledbetter, S. M. (2026). Single-round debate degrades LLM reasoning in symmetric
settings. GitHub: https://github.com/smledbetter/debate-degrades-reasoning.
```

## License

MIT
