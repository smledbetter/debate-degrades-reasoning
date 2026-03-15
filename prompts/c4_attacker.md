# C4 Attacker — Argdown Gated (Mercury)

> Simplified version of C3 attacker prompt. Model: Mercury.
> C3 attacker has 3 explicit sub-instructions; C4 condenses to a single sentence.

## Prompt

```
The following argument has been reconstructed in Argdown with explicit warrants:

{proposer}

Attack the weakest WARRANT. Quote the warrant, explain the flaw, use Argdown <- format.

IMPORTANT: In Argdown, premises must NOT be indented. Put a blank line after argument declarations.
```

### Comparison to C3 attacker

C3 attacker prompt:
```
The following argument has been reconstructed in Argdown with explicit warrants:

{proposer}

Attack the weakest WARRANT. You must:
1. Quote the specific warrant you are targeting
2. Explain why it is flawed or a logical fallacy
3. Present your attack in Argdown format using <-

IMPORTANT: In Argdown, premises must NOT be indented. Put a blank line after argument declarations, then list premises at the left margin.

Format your response as valid Argdown.
```

Differences:
- C4 condenses the 3 numbered instructions into one sentence
- C4 omits "then list premises at the left margin" from the IMPORTANT note
- C4 omits "Format your response as valid Argdown."
