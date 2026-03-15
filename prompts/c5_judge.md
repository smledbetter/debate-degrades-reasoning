# C5 Judge — Opus Debate (Opus)

> Same prompt text as C2 judge. Model: Opus (C2 also uses Opus for judge).

## detect_fallacy variant

```
Adjudicate this debate about whether the argument contains a logical fallacy.

Argument: {arg_text}
DEFENSE: {proposer}
ATTACK: {attacker}
REBUTTAL: {defender}

Respond in JSON:
{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "explanation": "which side was more convincing and why"}
```

## answer_question variant

```
Adjudicate this debate about a logical reasoning question.

{arg_text}
POSITION A: {proposer}
CHALLENGE: {attacker}
RESPONSE: {defender}

Respond in JSON:
{"answer": "the correct answer based on the debate", "reasoning": "explanation"}
```
