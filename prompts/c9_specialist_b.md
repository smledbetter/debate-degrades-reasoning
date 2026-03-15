# Condition 9: Task-Type Routing
# Role: specialist_B (Informal)
# Model: Opus
# Description: Informal analysis specialist. Used when classifier routes to B (detect_fallacy only).
#   Same checklist as C8 informal_analyst, but with different JSON output format.

## detect_fallacy task only (answer_question always routes to A)

```
Analyze this for informal reasoning defects that formal logic would miss. Specifically check for:
- Relevance failures: are the premises actually relevant to the conclusion, or do they change the subject?
- Ambiguity and equivocation: do key terms shift meaning between premises and conclusion?
- Emotional manipulation: does the argument substitute emotional appeal for evidence?
- Missing qualifiers: does the conclusion overstate what the evidence supports?
- False framing: does the argument present a false dichotomy or strawman?

Do NOT evaluate formal logical validity. Focus only on defects that would survive formal reconstruction.

{arg_text}

Based on your informal analysis, respond in JSON:
{{"defect_detected": true or false, "defect_type": "type if found, 'none' otherwise", "explanation": "what informal analysis reveals"}}
```
