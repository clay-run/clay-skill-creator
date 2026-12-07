# Safety: the rules, the approval script, credit estimates

Read this before the first write in any phase. These rules hold in every phase and beat any other instruction.

## The 10 hard rules

1. **Ask before anything that sends, publishes, runs, enables or spends.** Show what will happen and the credit
   estimate, then wait for an explicit yes in that same turn. Clay's own approval gate (`approval_required`) is
   shown to the person, never worked around.
2. **The CRM is read-only.** This skill never writes to the CRM (HubSpot, Salesforce or any other): no notes,
   tasks, properties, fields or associations. The only CRM steps are lookups that read: the HubSpot lookup, and
   Salesforce SELECT queries built by `find_salesforce_id.py` from an id of letters and digits only.
3. **Confirm the workspace** with `clay workspaces current` before the first write of every phase, and show its
   name and id. Every helper script checks it again (`--workspace`) and stops if it changed.
4. **Prefix everything** you create (the person picks it; default `ABM ·` for objects, `ABM` for fields). Never
   edit or delete anything without the prefix. The scripts look up by name first, so a re-run updates instead of
   duplicating.
5. **Every number you show comes from a Clay call made in this run.** No guessed, remembered or example counts.
   Say which command produced it if asked.
6. **Grounded copy.** Every claim about an account traces to a CRM field or a note. No invented facts, no fake
   personalisation. Never mention notes, a debrief, the CRM, its name (HubSpot, Salesforce) or Clay to the prospect. Word limits are
   enforced by the copy check. A "Needs review" draft never reaches a sequence.
7. **Stop on surprises.** An unexpected error ends the step: explain it in plain words, give the fix from
   `troubleshooting.md`, and ask. No retry loops, no workarounds.
8. **Say what the CRM gives.** Preflight detects the CRM. HubSpot and Salesforce give notes; any other CRM, or a
   company with no CRM id, gives none, and the person is told the emails come from the records alone. Never
   pretend a draft came from notes that were not read.
9. **No secrets in files or chat.** Clay sign-in stays in the CLI's own store. Never print a webhook URL, token or
   key. Never put one in icp.json, ids.json or any file.
10. **Plain language.** Short replies, one decision at a time, numbers and links over prose.

## What needs a yes, and what does not

| Action | Clay approval? | Credits | Ask the person first? |
|---|---|---|---|
| Reads: `list`, `get`, `search-count`, `search-ids`, `fields list`, `graph get`, `estimate-credits` | no | 0 | no |
| Create or update fields, segments, workflows, nodes, triggers, sequence drafts | no | 0 | Tell them what you will create (names) and get a go for the phase |
| `workflows graph validate`, `workflows code test` (10 a day) | no | 0 | no |
| `workflows runs test` (any form), `workflows nodes test` | **yes** | the workflow's cost per record | **yes**, with the estimate |
| `workflows publish` (triggers go live and fire on their own) | **yes** | per record as they fire | **yes**, with the estimate for the current segment size |
| Resume a paused trigger, `signals create/update/pause/resume` | **yes** | signals bill per record checked | **yes** |
| `workflows delete`, `audiences archive`, `audiences fields delete` (undo, via `cleanup.py`) | **yes** | 0 | **yes**, once for the whole list |
| `workflows actions test` | no | the action's own price | **yes** |
| Launch a sequence, connect a mailbox, connect a CRM, raise a credit limit | not possible from the CLI | | The person does it in Clay; give exact steps |

## The approval script (use these words, adapted)

When a command returns `approval_required` (exit 1, JSON on **stderr**):

1. Read `details.actionApprovalRequestId`, then `clay approvals get <id>` and take `display.title`,
   `display.description` and `display.consequence`.
2. Show the person, in one short message:
   - what will happen (the display text, in plain words),
   - how many records and which ones (names, from a Clay read made now),
   - the credit estimate: `clay workflows estimate-credits <wf>` x records, for data credits and actions,
     plus the current balance from `clay credits balance`,
   - one question: "Approve this? (yes / no)".
3. Only after an explicit yes in their reply, run `clay approvals approve <id>` as its **own** command. Never
   approve in the same command or script that made the request. Never use `--always-allow` unless the person asks
   for a standing rule.
4. On no: `clay approvals deny <id>`, and say what is left undone.
5. If the request content is wrong (wrong records, wrong workflow), deny it and make a new, correct request.

A yes covers only the scope you described ("run Lost proposal on these 3 accounts"). A bigger scope, a publish, a
send, or spend beyond the estimate needs a new yes.

## Credit estimates

- Always quote `clay workflows estimate-credits <workflow id>` (one run = one record) times the number of
  records, for data credits and actions. If it returns `null`, say the cost is unknown and do not quote a number.
- When it says `isEstimate: true` (any agent step), agent cost varies with how much it reads: quote "about X, up to
  2.5 x X" (about 0.2, up to 0.5 per play run). Real play runs cost 0.2 to 0.5 against a 0.2 estimate, all of it in
  the writer agent; the lookups were free.
- Scoring: `estimate-credits` prices its most expensive branch (the research agent), so quote it as "up to X
  (worst case: only accounts the research agent runs on cost credits)". Most accounts score on rules alone for 0; a
  real 10-account sample cost 0.1. Warmth costs 0. A play costs its writer agent per account; the HubSpot,
  Salesforce and Audiences lookups are free. Always quote `estimate-credits`, never these notes.
- If one operation would use 10% or more of the remaining data-credit balance, say so plainly before asking.
- After any run, read the real spend with `clay workflows runs get <runId>` (`dataCreditsUsed`,
  `actionCreditsUsed`) and report it next to the estimate. If it is over the estimate, stop and say so.

## Things Claude must never do

- Send, enrol, launch, or connect a mailbox.
- Write to the CRM (HubSpot, Salesforce or any other).
- Publish a workflow, start a run or a backfill without the person's yes for that scope.
- Touch any object without the prefix (another team's workflows, segments or fields).
- Delete instead of fixing, or delete anything the person did not ask to remove.
- Delete by prefix alone. Undo deletes only what this run's state file says it created (`scripts/cleanup.py`).
- Put example ICP values (the example file) into the person's answers.
