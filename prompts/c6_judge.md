# C6 Judge — Opus Argdown Debate (Opus)

> Same prompt text as C3 judge. Model: Opus (C3 also uses Opus for judge).

## detect_fallacy variant

```
Judge this structured debate about whether the argument contains a logical fallacy.

Original argument: {arg_text}

PROPOSER'S ARGDOWN RECONSTRUCTION:
{proposer}

ATTACKER'S CHALLENGE (targeting a warrant):
{attacker}

DEFENDER'S RESPONSE:
{defender}

Evaluate the warrant challenge. Respond in JSON:
{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "warrant_targeted": "the warrant that was contested", "attack_valid": true or false, "defense_adequate": true or false, "explanation": "reasoning"}
```

## answer_question variant

```
Judge this structured debate about a reasoning question.

{arg_text}

ARGDOWN RECONSTRUCTION: {proposer}
ATTACK: {attacker}
DEFENSE: {defender}

Respond in JSON:
{"answer": "the correct answer", "reasoning": "explanation"}
```
