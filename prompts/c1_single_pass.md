# Condition 1: Single-Pass Opus
# Role: single_pass
# Model: Opus
# Description: Single-pass analysis with no debate. One Opus call.

## detect_fallacy task

```
Analyze the following argument for logical fallacies.

Argument: {example['text']}

Respond in JSON:
{{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "explanation": "brief explanation"}}
```

## answer_question task

```
Given the following context and question, determine the correct answer using step-by-step logical reasoning.

Context: {example['context']}
Question: {example['question']}

Respond in JSON:
{{"answer": "your answer", "reasoning": "step-by-step explanation"}}
```
