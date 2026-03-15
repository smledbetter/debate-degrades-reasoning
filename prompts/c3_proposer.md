# Condition 3: Argdown-Structured Mercury Debate
# Role: proposer
# Model: Mercury
# Description: Reconstructs the argument in Argdown notation with explicit warrants.
# Also used by: C4 (nearly identical — minor wording difference in premise note), C6 (identical prompt, Opus model)
# Note: Validated against Argdown parser with retries.

## Both tasks (shared prompt — task-agnostic)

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

### ARGDOWN_EXAMPLE (included in the prompt)

```
Example of valid Argdown:

<Representation Argument>

(1) Citizens have diverse interests and needs.
(2) [Warrant]: A system allowing participation best serves diverse interests.
(3) Democracy allows citizen participation.
----
(4) Democracy best serves citizens with diverse interests.

[Democracy is valuable]: Democracy is the best form of government.
  <+ <Representation Argument>
  <- <Efficiency Objection>

<Efficiency Objection>

(1) Democratic processes are slow.
(2) Slow processes lead to worse outcomes in crises.
----
(3) Democracy may produce worse outcomes in crises.
```
