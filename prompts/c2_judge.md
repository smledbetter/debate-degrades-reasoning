# Condition 2: Unstructured Mercury Debate
# Role: judge
# Model: Opus
# Description: Adjudicates the unstructured debate between proposer, attacker, and defender.
# Also used by: C5 (identical prompt, same model)

## detect_fallacy task

```
Adjudicate this debate about whether the argument contains a logical fallacy.

Argument: {arg_text}
DEFENSE: {proposer}
ATTACK: {attacker}
REBUTTAL: {defender}

Respond in JSON:
{{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "explanation": "which side was more convincing and why"}}
```

## answer_question task

```
Adjudicate this debate about a logical reasoning question.

{arg_text}
POSITION A: {proposer}
CHALLENGE: {attacker}
RESPONSE: {defender}

Respond in JSON:
{{"answer": "the correct answer based on the debate", "reasoning": "explanation"}}
```
