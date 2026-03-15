# Condition 8: Complementary Coverage
# Role: informal_analyst (Agent B)
# Model: Opus
# Description: Analyzes for informal reasoning defects that survive formal reconstruction. No debate — specialist analysis.
# Note: Same informal analysis prompt is reused in C9 specialist_B.

## Both tasks (shared prompt — task-agnostic)

```
Analyze this for informal reasoning defects that formal logic would miss. Specifically check for:
- Relevance failures: are the premises actually relevant to the conclusion, or do they change the subject?
- Ambiguity and equivocation: do key terms shift meaning between premises and conclusion?
- Emotional manipulation: does the argument substitute emotional appeal for evidence?
- Missing qualifiers: does the conclusion overstate what the evidence supports?
- False framing: does the argument present a false dichotomy or strawman?

Do NOT evaluate formal logical validity. Focus only on defects that would survive formal reconstruction.

{arg_text}

Respond in JSON:
{{"informal_defects_found": true or false, "defect_type": "type if found, 'none' otherwise", "informal_assessment": "what informal analysis reveals"}}
```
