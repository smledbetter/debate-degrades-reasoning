# Condition 2: Unstructured Mercury Debate
# Role: attacker
# Model: Mercury
# Description: Finds logical weaknesses in the proposer's defense.
# Also used by: C5 (identical prompt, but uses Opus instead of Mercury)

## detect_fallacy task

```
A colleague defended this argument as logically sound:

Argument: {arg_text}

Their defense: {proposer}

Find every logical weakness. Identify fallacies, unsupported assumptions, reasoning errors. Be specific.
```

## answer_question task

```
A colleague answered this reasoning problem:

{arg_text}

Their answer: {proposer}

Challenge their reasoning. Identify any logical errors, missed cases, or incorrect inferences.
```
