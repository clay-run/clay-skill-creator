# Build notes: the workflow graph

Read alongside Step 4 of `SKILL.md`. Node names are suggestions. Confirm every command form with
`clay workflows nodes --help` on the installed version, and never copy a value from this file into a
node: read thresholds, field names and channels from workflow inputs.

## Graph, in dependency order

Read top to bottom. `→` is an edge. The source wires groups 2 and 4 partly in parallel, and the
merge points are marked: every converging node must wait on **all** of its inputs (see trap 1).

| # | Node | Type | Fed by | Does |
|---|---|---|---|---|
| 1 | Scheduled segment | trigger | — | fires once per account in the book on the schedule |
| 2 | Manual | trigger | — | one account, for testing and the dry run |
| 3 | Normalize trigger input | code | 1 or 2 | one shape whichever fired: account id, name, owner, segment, ARR, today |
| 4 | Build queries | code | 3 | the CRM and usage query strings from the account id. Runs nothing |
| 5 | Account lookup | tool | 4 | account fields plus the latest run record (sorted by scored-at, newest, limit 1) |
| 6 | Cooldown check | code | 5 | `can_score`, reason, last scored-at, next eligible. Fails closed |
| 7 | Gate: cooldown clear | conditional | 6 | match → 8; default route → 7a |
| 7a | Skipped (cooldown) | code | 7 | end. Records why, writes nothing |
| 8 | Rule definitions | static config | 7 (match) | the evidence-rule list (id, severity, label, status field, evidence field, instruction) shared by 12 and 13 |
| 9 | Days to renewal (CRM fallback) | code | 8 | from the CRM renewal date. Also estimates term start for an annual term |
| 10a | Usage row | tool | 9 | the installer's usage source |
| 10b | Call transcripts, 90 days | tool | 9 | the installer's call source |
| 10c | Chat threads, 30 days | tool | chat-query code ← 9 | the installer's chat source |
| 11a | Pacing policy | code | 10a, 9 | Step 4c. Emits a versioned JSON policy |
| 11b | Numeric rules | code | 10a, 11a | Step 4d |
| 11c | Call-recency warning | code | 10a or 10b (latest call date) | Step 4b. Empty inside the window |
| 12 | Evidence assessment | agent, web search **off** | 11a, 11b, 11c, 10b, 10c, 8 (**merge: wait on all**) | Step 4e |
| 13 | Finalize | code | 12, 11a, 11b, 8 | Step 4f |
| 14 | Gate: assessment complete **and** dry-run off | conditional | 13 | match → 15; default route → 14a |
| 14a | Review required | code | 14 | end. Account, reason, audit in output. No writes |
| 15 | Build run record | code | 14 (match) | run id, scored-at, Red reasons against the allowed list, `is_red` |
| 16a | Update account score fields | tool | 15 | the mapped score fields **only** |
| 16b | Create run record | tool | 15 | returns the run record id |
| 16c | Build and create timeline record | code → tool | 15 | optional |
| 17 | Gate: is Red | conditional | 16a | `is_red` true → 18. `end run on no match` = true |
| 18 | Build Red post | code | 17 (**its only input**) | channel or fallback, tags, sections, previous-override line |
| 19 | Post Red review request | tool | 18 | returns channel id + message ts |
| 20 | Stamp post on run record | tool | 19, 16b (**merge: wait on both**) | writes channel + ts on the run record |

## Measured node traps

1. **An asymmetric merge node stays pending forever.** Any node with two or more inputs (12, 20)
   must be reachable on every input in every path that reaches it. Do not converge a branch that
   only sometimes runs into a node that always runs.
2. **A tool node does not echo its own inputs.** Account id and name cannot ride through 5 or 10a.
   Pin them from 3.
3. **A pin two hops back resolves to null.** Pin from the node that produced the value.
4. **Tool-node pins need `$.result`; code-node pins need `$`.** Example: the lookup's account is
   `$.result.records[0]`, but the cooldown's flag is `$.can_score`.
5. **Branch routing by rule id was unreliable in the source.** A node behind a conditional fired
   whenever any of its other inputs completed. Give every gated node the gate as its only input
   (18 is the case that matters: a Red post that fires for a Green account is a real message).

## Actions the source workflow used (measured 2026-12-02; the live catalogue wins)

| Job | `packageId` | `actionKey` |
|---|---|---|
| CRM lookup by query | `d0c0a70d-7c1e-40de-b214-9d8d82672770` | `salesforce-lookup-via-soql` |
| CRM update record | `d0c0a70d-7c1e-40de-b214-9d8d82672770` | `update-object` |
| CRM create record | `d0c0a70d-7c1e-40de-b214-9d8d82672770` | `create-object` |
| warehouse row lookup (usage, calls, chat) | `95e948a2-0e4c-43fb-84e4-06449ae1e077` | `snowflake-lookup-row-v2` |
| chat post as a named bot | `ad402586-6ea0-418c-8f42-3eae964728e9` | `send-message-to-channel-botname` |

These are one installer's stack: one CRM, a warehouse holding usage, call transcripts and chat
history, and one chat tool. An installer on a different CRM or warehouse resolves the same jobs to
their own actions in Step 3. The update action takes a `removeNullValues` switch, so check its schema
and make sure an unmapped field is **left alone**, not set to null.

## Two run-record details worth keeping

- **Run id** = account id + scored-at with separators stripped. It is deterministic, so a retried
  write can be matched instead of duplicated.
- **Headline** is cut to the field's length limit (255 in the source), the note to its own limit
  (32,000), and the timeline record's name to its limit (80) with the account name shortened first.
