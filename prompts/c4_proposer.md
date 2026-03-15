# C4 Proposer — Argdown Gated (Mercury)

> Same prompt text as C3 proposer. Model: Mercury.
> Difference from C3: if Argdown parse fails after retries, the entire condition returns `inconclusive` and skips the Opus judge call.

## detect_fallacy variant

```
Reconstruct the following argument in Argdown notation. Make explicit:
- The central claim [in square brackets as a thesis]
- Named arguments with <angle brackets>
- Each argument's premises numbered (1), (2), etc.
- The warrant: the unstated assumption connecting evidence to claim (label it as "Warrant")
- Support relations with <+ and attack relations with <-

IMPORTANT: In Argdown, premises must NOT be indented. Put a blank line after argument declarations, then list premises at the left margin.

{ARGDOWN_EXAMPLE}

Now reconstruct this argument:

{arg_text}
```

Note: C4 proposer prompt is identical to C3 proposer prompt except for minor whitespace — C3 includes "— NOT indented, preceded by a blank line after the argument name" on the premises line. C4 omits that clause but adds a separate IMPORTANT note with the same instruction.
