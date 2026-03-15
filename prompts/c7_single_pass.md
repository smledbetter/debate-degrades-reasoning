# C7 — Argdown Solo (Opus, single call)

> Unique prompts — not reused from any other condition.
> Single Opus call with Argdown scaffold, no debate.

## detect_fallacy variant

```
Reconstruct the reasoning in this argument using Argdown notation before analyzing it. Make explicit:
- The key claims [in square brackets]
- The logical relationships using <+ (supports) and <- (attacks)
- Each inferential step as a numbered premise-conclusion structure
- Any unstated assumptions labeled as [Warrant]

Then, based on your reconstruction, determine if the argument contains a logical fallacy.

Argument: {arg_text}

First produce your Argdown reconstruction, then respond in JSON:
{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "explanation": "how your Argdown reconstruction led to this conclusion"}
```

## answer_question variant

```
Reconstruct the reasoning in this problem using Argdown notation before answering. Make explicit:
- The key claims [in square brackets]
- The logical relationships using <+ (supports) and <- (attacks)
- Each inferential step as a numbered premise-conclusion structure
- Any unstated assumptions labeled as [Warrant]

Then, based on your reconstruction, answer the question.

Context: {example['context']}

Question: {example['question']}

First produce your Argdown reconstruction, then answer in JSON:
{"answer": "your answer", "reasoning": "how your Argdown reconstruction led to this answer"}
```
