# Condition 2.5: Warrant Debate (Mercury)
# Role: judge
# Model: Opus
# Description: Adjudicates warrant-focused debate.
# Also used by: C5.5 (identical prompt, same model)

## detect_fallacy task

```
Adjudicate this debate about whether the argument contains a logical fallacy. The debate focused on warrant identification.

Argument: {arg_text}
ANALYSIS (with warrant identification): {proposer}
CHALLENGE (targeting warrants): {attacker}
RESPONSE: {defender}

Respond in JSON:
{{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "explanation": "reasoning, noting warrant analysis"}}
```

## answer_question task

```
Adjudicate this debate about a reasoning question. The debate focused on warrants and logical rules.

{arg_text}
ANALYSIS: {proposer}
CHALLENGE: {attacker}
RESPONSE: {defender}

Respond in JSON:
{{"answer": "the correct answer", "reasoning": "explanation"}}
```
