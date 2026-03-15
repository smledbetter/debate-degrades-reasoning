# Condition 3: Argdown-Structured Mercury Debate
# Role: attacker
# Model: Mercury
# Description: Attacks the weakest warrant in the Argdown reconstruction.
# Also used by: C6 (identical prompt, Opus model)
# Note: C4 uses a slightly shorter version of this prompt.

## Both tasks (shared prompt — task-agnostic)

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
