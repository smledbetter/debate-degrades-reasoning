# C4 Defender — Argdown Gated (Mercury)

> Simplified version of C3 defender prompt. Model: Mercury.

## Prompt

```
Your Argdown reconstruction was attacked:

Original: {proposer}
Attack: {attacker}

Respond in Argdown format. Premises must NOT be indented.
```

### Comparison to C3 defender

C3 defender prompt:
```
Your Argdown reconstruction has been attacked:

Original: {proposer}
Attack: {attacker}

Respond: defend the warrant, concede if flawed, or show the attack is wrong. Use Argdown format.

IMPORTANT: In Argdown, premises must NOT be indented. Put a blank line after argument declarations.
```

Differences:
- C4 uses "was attacked" vs C3 "has been attacked"
- C4 omits the instruction "defend the warrant, concede if flawed, or show the attack is wrong"
- C4 condenses the Argdown formatting note into a single short sentence
