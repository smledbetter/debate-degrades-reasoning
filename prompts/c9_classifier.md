# Condition 9: Task-Type Routing
# Role: classifier
# Model: Opus
# Description: Classifies argument's defect mechanism to route to formal (A) or informal (B) specialist.
#   Only used for detect_fallacy tasks. LogicBench (answer_question) always routes to A without calling classifier.

## detect_fallacy task only

```
Classify this argument's primary defect mechanism (if any). Don't analyze it fully yet — just determine which analytical lens is most appropriate.

Argument: {arg_text}

Is the core issue:
(A) A formal logical structure problem — invalid inference, missing premise, incorrect deduction
(B) An informal reasoning problem — irrelevance, ambiguity, emotional manipulation, false framing, overgeneralization

Respond with just A or B and a one-sentence reason.
```
