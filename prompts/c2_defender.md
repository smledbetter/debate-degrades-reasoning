# Condition 2: Unstructured Mercury Debate
# Role: defender
# Model: Mercury
# Description: Responds to the attacker's challenges, conceding or defending.
# Also used by: C5 (identical prompt, but uses Opus instead of Mercury)

## Both tasks (shared prompt)

```
Your reasoning has been challenged.

Original problem: {arg_text}
Your answer: {proposer}
The challenge: {attacker}

Respond to each challenge. Concede where the critic is right. Defend where they are wrong.
```
