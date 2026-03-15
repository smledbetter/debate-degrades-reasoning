# Condition 8: Complementary Coverage
# Role: formal_analyst (Agent A)
# Model: Opus
# Description: Reconstructs argument in Argdown and evaluates formal validity. No debate — specialist analysis.
# Note: Same Argdown reconstruction prompt is reused in C9 specialist_A.

## Both tasks (shared prompt — task-agnostic)

```
Reconstruct the reasoning in this problem using Argdown notation. Make explicit:
- The key claims [in square brackets]
- The logical relationships using <+ (supports) and <- (attacks)
- Each inferential step as a numbered premise-conclusion structure
- Any unstated assumptions labeled as [Warrant]

Then evaluate whether the reasoning is logically valid based on your reconstruction.

{arg_text}

Respond in JSON:
{{"argdown_reconstruction": "your Argdown", "formally_valid": true or false, "formal_assessment": "what the formal structure reveals"}}
```
