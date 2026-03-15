# C4 Judge — Argdown Gated (Opus)

> Similar to C3 judge but with minor wording differences. Model: Opus.
> The gate logic: this judge is only called if BOTH proposer and attacker Argdown parses succeed.

## detect_fallacy variant

```
Judge this structured debate about logical fallacies.

Original argument: {arg_text}

PROPOSER'S ARGDOWN: {proposer}
ATTACKER'S CHALLENGE: {attacker}
DEFENDER'S RESPONSE: {defender}

Respond in JSON:
{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "warrant_targeted": "the warrant contested", "attack_valid": true or false, "defense_adequate": true or false, "explanation": "reasoning"}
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

### Comparison to C3 judge

C3 detect_fallacy judge:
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

Differences:
- C4 says "about logical fallacies" vs C3 "about whether the argument contains a logical fallacy"
- C4 uses inline labels ("PROPOSER'S ARGDOWN:") vs C3 uses multi-line labels with extra context ("PROPOSER'S ARGDOWN RECONSTRUCTION:\n{proposer}")
- C4 omits "Evaluate the warrant challenge." preamble
- C4 says "the warrant contested" vs C3 "the warrant that was contested"
- answer_question variant is identical to C3

### Gate Logic (unique to C4)

C4 introduces early-exit logic not present in C3:
1. If proposer Argdown fails to parse after retries -> return `{"inconclusive": True, "reason": "proposer_parse_failed"}`
2. If attacker Argdown fails to parse after retries -> return `{"inconclusive": True, "reason": "attacker_parse_failed"}`
3. Only if both parse successfully does the Opus judge get called
