# Condition 9: Task-Type Routing
# Role: specialist_A (Formal)
# Model: Opus
# Description: Formal analysis specialist. Used when classifier routes to A, or always for LogicBench.
#   Same Argdown reconstruction as C8 formal_analyst, but with task-specific JSON output.

## detect_fallacy task

```
Reconstruct the reasoning in this problem using Argdown notation. Make explicit:
- The key claims [in square brackets]
- The logical relationships using <+ (supports) and <- (attacks)
- Each inferential step as a numbered premise-conclusion structure
- Any unstated assumptions labeled as [Warrant]

Then evaluate whether the reasoning is logically valid based on your reconstruction.

{arg_text}

Based on your formal analysis, respond in JSON:
{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "explanation": "what formal analysis reveals"}
```

## answer_question task

```
Reconstruct the reasoning in this problem using Argdown notation. Make explicit:
- The key claims [in square brackets]
- The logical relationships using <+ (supports) and <- (attacks)
- Each inferential step as a numbered premise-conclusion structure
- Any unstated assumptions labeled as [Warrant]

Then evaluate whether the reasoning is logically valid based on your reconstruction.

{arg_text}

Based on your formal analysis, answer the question in JSON:
{"answer": "your answer", "reasoning": "how your formal reconstruction led to this answer"}
```
