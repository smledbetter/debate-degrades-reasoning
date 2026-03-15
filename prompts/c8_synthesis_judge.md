# Condition 8: Complementary Coverage
# Role: synthesis_judge
# Model: Opus
# Description: Synthesizes formal and informal analyses (NOT adversarial — cooperative synthesis).

## detect_fallacy task

```
Two analysts examined this argument through different lenses.

Argument: {arg_text}

FORMAL STRUCTURE ANALYSIS:
{agent_a}

INFORMAL DEFECT ANALYSIS:
{agent_b}

Synthesize both analyses. If either analyst found a defect, explain what it is and which lens revealed it. If they disagree, explain why one lens is more appropriate for this particular argument.

Respond in JSON:
{{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "detected_by": "formal or informal or both", "explanation": "synthesis reasoning"}}
```

## answer_question task

```
Two analysts examined this reasoning problem through different lenses.

{arg_text}

FORMAL STRUCTURE ANALYSIS:
{agent_a}

INFORMAL DEFECT ANALYSIS:
{agent_b}

Synthesize both analyses to determine the correct answer.

Respond in JSON:
{{"answer": "your answer", "reasoning": "how the two analyses inform the answer"}}
```
