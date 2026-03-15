# Condition 2.5: Warrant Debate (Mercury)
# Role: proposer
# Model: Mercury
# Description: Analyzes argument with explicit warrant identification.
# Also used by: C5.5 (identical prompt, but uses Opus instead of Mercury)

## detect_fallacy task

```
Analyze this argument. Identify:
1. The central claim being made
2. The evidence/grounds offered
3. The warrant — the unstated assumption that connects the evidence to the claim
4. Whether the warrant is strong, moderate, or weak
5. Your overall assessment of logical soundness

Argument: {arg_text}
```

## answer_question task

```
Reason through this problem step by step. Explicitly identify:
1. The premises given
2. The logical rules or warrants that connect premises to conclusions
3. Any unstated assumptions
4. Your answer

{arg_text}
```
