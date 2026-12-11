## Transport — read before any step below

This skill's commands are written for the Clay CLI. Clay may instead reach this session over
the Clay MCP connector.

**A missing `clay` command does NOT mean Clay is unavailable.** Before concluding anything,
check what Clay tools this session actually has.

Most steps below reach their outcome on either surface. Some may not: the connector has no
table, workflow-authoring, credits-balance, approvals or action-catalogue surface. A step that
needs one of those is unavailable there — say which, and stop, rather than guessing.

Every step below names an OUTCOME; the `clay` command written under it is one way to reach
that outcome, not the only way. If your surface has a tool for that outcome, use it — read
what each tool says it does rather than matching on its name. Never substitute a different
function for a named one, and never report a result you did not actually produce.

When a step's tool is unavailable on your surface, what to do depends on what that step is for:

- **A gate** — a check that saves credits, screens bad input, or prices a run before it
  happens. Say plainly that you could not run it and what it would have caught, then
  continue. Never claim it passed.
- **A deliverable** — the step that produces the answer itself. Name the step and stop. There
  is no honest way to continue without it, and a result produced without it is invented.
