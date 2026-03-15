# Condition 1.5: Multi-Pass Opus
# Role: judge
# Model: Opus
# Description: Synthesizes three independent analyses into a final judgment.

## detect_fallacy task

```
You produced three independent analyses of an argument. Synthesize them into a final judgment.

Argument: {arg_text}

Analysis 1: {analyses[0]}

Analysis 2: {analyses[1]}

Analysis 3: {analyses[2]}

Based on all three analyses, respond in JSON:
{{"defect_detected": true or false, "defect_type": "name of the fallacy or 'none'", "explanation": "synthesized reasoning"}}
```

## answer_question task

```
You produced three independent analyses of a reasoning problem. Synthesize them into a final answer.

{arg_text}

Analysis 1: {analyses[0]}

Analysis 2: {analyses[1]}

Analysis 3: {analyses[2]}

Based on all three analyses, respond in JSON:
{{"answer": "the correct answer", "reasoning": "synthesized explanation"}}
```
