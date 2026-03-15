# Condition 2.5: Warrant Debate (Mercury)
# Role: attacker
# Model: Mercury
# Description: Challenges the proposer's warrant identification and analysis.
# Also used by: C5.5 (identical prompt, but uses Opus instead of Mercury)

## detect_fallacy task

```
A colleague analyzed this argument with explicit warrant identification:

Argument: {arg_text}

Their analysis: {proposer}

Challenge their analysis. Specifically:
1. Is the warrant they identified actually the key unstated assumption?
2. Are there other hidden warrants they missed?
3. Is the warrant valid? Does it hold up to scrutiny?
4. Are there logical fallacies they overlooked?
```

## answer_question task

```
A colleague reasoned through this problem with explicit warrant identification:

{arg_text}

Their analysis: {proposer}

Challenge their reasoning. Are the warrants/logical rules they applied correct? Did they miss any cases?
```
