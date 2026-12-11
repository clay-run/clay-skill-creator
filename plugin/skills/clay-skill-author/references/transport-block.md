## Transport — read before any step below

This skill's commands are written for the Clay CLI. Clay may instead reach this session over
the Clay MCP connector.

**A missing `clay` command does NOT mean Clay is unavailable.** Before concluding anything,
check what Clay tools this session actually has.

Most steps below reach their outcome on either surface. Some may not: the connector has no
table, workflow-authoring, credits-balance, approvals or action-catalogue surface. A step that
needs one of those is unavailable there — say which, and stop, rather than guessing.

Every step below names an OUTCOME; the `clay` command written under it is one way to reach that
outcome, not the only way. **Substitute the transport, never the provider.**

- **The transport** is how you reach Clay — a sign-in check, a workspace lookup, a people or
  company search, reading a record. If your surface has a tool that reaches the same outcome,
  use it: read what each tool says it does rather than matching on its name, and name the tool
  you actually used.
- **The provider** is a named function that computes a paid answer — a specific email finder,
  validator or enrichment action. That name is part of the result. A different function
  returning a similar-looking value is a different claim, with different provenance and no
  validation behind it. If the named one is unreachable, the step did not run.

Never report a result you did not actually produce.

When a step's tool is unavailable on your surface, what to do depends on what that step is for.
This decides it even for a step the skill lists under **Halts**: a halt you cannot reach is not
a halt you can claim.

- **A gate** — a check that saves credits, screens bad input, or prices a run before it
  happens. Say plainly that you could not run it and what it would have caught, then
  continue. Never claim it passed.
- **A deliverable** — a step that produces the answer, or part of it. Stop that step and name
  it. Hand over what the rest of the skill genuinely produced, with the missing part visibly
  empty and labelled as not produced — never filled from another source, never inferred, and
  never a value that reached you some other way presented as this step's output.
