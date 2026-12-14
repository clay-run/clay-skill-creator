# Build stages

The workflow built in Step 6. One run per record. Confirm node syntax with `clay workflows nodes --help`
on the installed CLI before creating anything; the command forms change between versions.

**Every rule lives in the rulebook's structured file** (`references/rulebook-format.md`). Each code
node below is generated from that file at build time, with the rules it needs written into it. Never
hand-edit a rule inside a node: change the file, regenerate the node, and record the change in the
rulebook's change log.

## Stages, in dependency order

| # | Stage | Node kind | Reads | Produces |
|---|---|---|---|---|
| 1 | **Trigger** | segment trigger, one run per record | the in-scope segment | the record id and its input fields |
| 2 | **Identity screens** | code | stage 1 | normalized name and domain, the failure-mode screen results, a skip reason, and the record id passed through |
| 3 | **Identity lookup** | tool, the rung that won in Step 5 | stage 2 | candidate entity or person, with the response path it was read from |
| 4 | **Identity check** | AI step with web off, structured answer, run twice | stages 2 and 3 | the relation (own, unit, brand, successor, nothing; or same person, still there) from each run |
| 5 | **Identity decision** | code | stages 2, 3, 4 | the identity verdict from the rulebook's fixed set, the verified id only when the match holds, and review if the two AI runs disagree |
| 6 | **Identity gate** | conditional | stage 5 | verified → stage 7; not verified → stage 9b |
| 7 | **Field stages**, one per rulebook field | tool rungs in ladder order, then code | stage 5's verified id, stage 2's inputs | per field: the value, its evidence, its source, its age, and whether it obeys the field's format |
| 8 | **Field rules** | code, one per field | stage 7 | the value after the rule, tie-breakers, age limit and blank meaning, or a review reason |
| 9a | **Assemble, verified** | code | stages 5 and 8 | every output field, its reason, evidence and source, its state against the CRM, and the never-list check |
| 9b | **Assemble, not verified** | code | stage 5 | the identity verdict and its reason only |
| 10a, 10b | **Write** | the write step to the named output fields, one after each assemble | 9a or 9b | values in the named Clay-owned fields; **switched off until the Step 8 yes** |

Edges: 1 → 2 → 3 → 4 → 5 → 6; 6 → 7 → 8 → 9a → 10a; 6 → 9b → 10b.

**The two branches never merge.** An asymmetric merge node stays pending forever, so each branch ends
in its own assemble and its own write.

**Inside a field stage, each rung runs only when the rung before it returned nothing at its named
output field.** Gate on the field, never on the rung's completion status: a call can complete and
return nothing. Order the rungs as Step 5 measured them, and cache by the verified id so records that
share a company do not pay twice.

## Node traps

- **A tool node does not echo its own inputs.** Pass the record id and any trigger field a later stage
  needs through the code nodes, not through a tool node.
- **A pin two hops back resolves to null.** Each code node re-emits what the next stage needs.
- **Tool-node pins need `$.result`; code-node pins need `$`.**
- **AI steps classify; code decides.** An AI step returns a structured answer. A code node reads it,
  checks it against the rulebook's allowed values, and downgrades any verdict its own fields contradict.
  Never put a comparison, a route or an extraction in an AI step.
- **Web access off** on every AI step whose rule says it must not browse.
- **The write step writes only non-empty values to the named fields.** It never writes a blank over a
  populated value, and it never touches a field the installer did not name.

## The provenance line

Read the workflow's description before writing to it, and hold the workflow id that create returned:
`clay workflows create` takes only a name, and the description is set afterwards with
`clay workflows update <id> --description`.

| What the description holds | Do this |
|---|---|
| nothing (a new workflow returns null) | write a one-line description of the build, a newline, then the marker |
| a description with no marker | append a newline and the marker; keep what is there |
| this skill's marker at this revision | write nothing, and say so |
| any other marker, or this slug at another revision | stop and report a conflict; write nothing |
| the update failed | say the workflow exists and the provenance line could not be written; retry the update against the same id, never create a second workflow |

Read the description back after the update: the marker is there, and anything that was already there
still is. A copy of a workflow counts as created; the workflow it was copied from gets nothing.

## Run classification

After each batch, read every run's steps and put each record in one class: **failed**, **lost a step**
(the run completed but a step's items errored), or **clean**. Re-run failed and lost-a-step records
once, and report any that fail twice by name of the step that failed.
