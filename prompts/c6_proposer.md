# C6 Proposer — Opus Argdown Debate (Opus)

> Same prompt text as C3 proposer. Model: Opus (C3 uses Mercury).

## Prompt (both task types)

```
Reconstruct the following argument in Argdown notation. Make explicit:
- The central claim [in square brackets as a thesis]
- Named arguments with <angle brackets>
- Each argument's premises numbered (1), (2), etc. — NOT indented, preceded by a blank line after the argument name
- The warrant: the unstated assumption connecting evidence to claim (label it as "Warrant")
- Support relations with <+ and attack relations with <-

IMPORTANT: In Argdown, premises must NOT be indented under the argument name. Put a blank line after the argument declaration, then list premises at the left margin.

{ARGDOWN_EXAMPLE}

Now reconstruct this argument:

{arg_text}
```
