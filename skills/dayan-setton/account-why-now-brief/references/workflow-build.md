# Building the brief's Clay workflows (exact specs)

> **Built, checked and run on 2026-11-26 with Clay CLI 1.23.0**, including one build of all three
> workflows from scratch by an agent following only these files. `clay workflows estimate-credits`
> priced the core workflow with a role step at 2.5 data credits and 4 action runs on Clay's managed
> PredictLeads account (2 and 3 without the role step), funding history at 4 and 1, and the technology
> check at 1 and 1; on a workspace's own PredictLeads account the data credits were 0. Where these specs
> and the live CLI help disagree, the help is right.

The brief uses one core workflow every time and two small add-ons only when they are asked for:

```
PredictLeads account brief        (every brief)
  Manual trigger (domain, window_days, window_start)
  → Active jobs, latest postings      (job openings, limit 25)
  → Active jobs, your roles           (job openings, your departments and/or title keywords, limit 25) — only if roles were named
  → News events                       (news events, found since window_start, every category)
  → Linked companies                  (connections, every type)
  → Compact for the brief             (code: scripts/compact_brief.py)

PredictLeads funding history      (only when funding history is asked for)
  Manual trigger (domain) → Financing events → Compact for the brief

PredictLeads technology check     (only when technologies are named)
  Manual trigger (domain, technologies) → Named technologies (exact names only) → Compact for the brief
```

All three end in the same code step program. It reports any section the workflow does not fetch as
`not_requested`, so each workflow returns the same fields and the skill merges them by section.

## 1. Create each workflow, its failure setting and its trigger

1. Run `clay budgets list`. If it lists budgets, each workflow must be created with `--budget-id`: use
   the only one, or ask the user which when there are several. If it answers `plan_upgrade_required`,
   the workspace has no budgets; create without one.
2. `clay workflows create --name "<workflow name>" [--budget-id <id>]`
3. `clay workflows update <workflowId> --on-node-failure continue_empty` — a PredictLeads call that
   fails then finishes with empty output and the run carries on, so the brief keeps the sections that
   did come back; the code step reports the failed one as `error`. If this answers `auth_forbidden` with "Node failure policies are not enabled for this workspace" (seen in testing; signing in again, which the message suggests, does not change it), the
   setting is not enabled for the workspace: carry on without it, and a failed call fails the whole run.
4. `clay workflows triggers create <workflowId> --input trigger.json`

Core trigger:

```json
{"triggerType": "manual",
 "inputSchema": {"type": "object",
   "properties": {
     "domain": {"type": "string", "description": "Company domain, e.g. acme.com"},
     "window_days": {"type": "number", "description": "Lookback window in days, e.g. 90"},
     "window_start": {"type": "string", "description": "First day of the window, YYYY-MM-DD"}},
   "required": ["domain", "window_days", "window_start"]}}
```

Funding history trigger: the same with `domain` only. Technology check trigger: `domain` plus
`"technologies": {"type": "string", "description": "Technology names to look for, separated by commas"}`,
both required.

The create response carries `workflowNodeId` — the trigger's canvas node. Wire the first step to it,
never to `resourceId`. A manual trigger is created with `snapshotId: "latest"`, so routine runs use the
current draft and nothing needs publishing.

## 2. The PredictLeads steps

Create each with `clay workflows nodes create <workflowId> --input <file>`, keep the returned `nodeId`,
and point each step's `incomingEdges` at the step before it. Every step is a tool step of this shape:

```json
{"nodeType": "tool", "name": "<name>",
 "incomingEdges": [{"sourceNode": "<previous nodeId>"}],
 "tools": [{"toolType": "clay_action",
   "actionPackageId": "aa68bb13-b114-404a-a5cf-f920e72fbc90", "actionKey": "<actionKey>",
   "inputMappingConfig": { … }}]}
```

| Workflow | Step name | Action | `inputMappingConfig` |
|---|---|---|---|
| core | Active jobs, latest postings | job openings | `unparsedDomain` ← `{{domain}}`, `days_since_posted` ← `{{window_days}}`, `limit` = 25 |
| core | Active jobs, your roles | job openings | `unparsedDomain` ← `{{domain}}`, `days_since_posted` ← `{{window_days}}`, `limit` = 25, plus `categories` = your departments and/or `jobTitleFilter` = your title keywords (static lists) — only if roles were named |
| core | News events | news events | `unparsedDomain` ← `{{domain}}`, `found_at_from` ← `{{window_start}}` |
| core | Linked companies | linked companies | `unparsedDomain` ← `{{domain}}`, `categories` = `[]` |
| funding history | Financing events | financing events | `unparsedDomain` ← `{{domain}}` |
| technology check | Named technologies | technologies | `unparsedDomain` ← `{{domain}}`, `technologyNameFilter` ← `{{technologies}}`, `useExactTechnologyMatch` = `true` |

"← `{{x}}`" is `{"type": "reference", "expression": "{{x}}"}`; "= value" is
`{"type": "static", "value": …}`.

The actions as `actionPackageId` and `actionKey` pairs:

- job openings — `aa68bb13-b114-404a-a5cf-f920e72fbc90` `predict-leads-get-job-openings-for-company-v3`
- news events — `aa68bb13-b114-404a-a5cf-f920e72fbc90` `predict-leads-get-events-for-company-v3`
- linked companies — `aa68bb13-b114-404a-a5cf-f920e72fbc90` `get-connections-for-company`
- financing events — `aa68bb13-b114-404a-a5cf-f920e72fbc90` `predict-leads-get-financing-events-for-company-v3`
- technologies — `aa68bb13-b114-404a-a5cf-f920e72fbc90` `predict-leads-get-tech-stack-for-company-v3`

**The role step's count.** `jobTitleFilter` matches any of the words or phrases in job titles; a list is
accepted although the action describes the field as comma-separated text. With the department filter
alone, `total_job_count` is the exact filtered total; with title keywords it counts only the postings
returned (measured), so `limit` 25 keeps it exact up to 25 and `more_matches_than_we_can_display` marks
anything beyond.

**Which PredictLeads account — check it, never assume it.** A step created without `appAccountId` is
put on the workspace's own PredictLeads connection when the workspace has one, and on Clay's managed
connection otherwise (seen in testing, and stated in the CLI's help for waterfall providers). So after
creating the steps, read `clay workflows graph get <workflowId> --mode full` and look at each
PredictLeads step's `appAccountId` and `appAccountName`:

- **The user chose Clay's managed account** and a step shows another account: update that step with its
  whole `tools` entry and `"appAccountId": null`. The step then shows no account of its own, and
  `estimate-credits` shows the catalogue price.
- **The user chose their own account** and the steps show Clay's connection (the catalogue's
  "Clay-managed Predict Leads account"): the workspace has no PredictLeads account of its own. Say so and
  re-quote on Clay's prices. Never attach the catalogue's Clay-managed account id as if it were theirs.
- The account the steps show is the way to find the workspace's own account id; an existing workflow's
  PredictLeads step shows it the same way.

## 3. The code step

Every workflow ends in a code step whose `code` is the full text of `scripts/compact_brief.py`.
`inputSchema` pins `domain` from the trigger and each PredictLeads step's **whole** output (`"$"`),
under these names: `jobs`, `dept` (the role step, only when there is one), `news`, `connections` in the
core workflow; `financing` in funding history; `tech` in the technology check.

```json
{"nodeType": "code", "name": "Compact for the brief",
 "incomingEdges": [{"sourceNode": "<last PredictLeads step>"}],
 "inputSchema": {"type": "object", "properties": {
   "domain": {"type": "string", "sourceNodeId": "<trigger workflowNodeId>", "sourcePath": "$.domain"},
   "jobs":   {"type": "object", "sourceNodeId": "<latest postings step>", "sourcePath": "$"}}},
 "code": "<contents of scripts/compact_brief.py>",
 "outputSchema": {"type": "object", "properties": {
   "domain": {"type": "string"},
   "jobs_status": {"type": "string"}, "jobs_total": {"type": "number"}, "jobs_more": {"type": "boolean"},
   "postings": {"type": "array", "items": {"type": "object"}},
   "dept_status": {"type": "string"}, "dept_total": {"type": "number"}, "dept_more": {"type": "boolean"},
   "dept_titles": {"type": "array", "items": {"type": "string"}},
   "news_status": {"type": "string"}, "news_total": {"type": "number"},
   "events": {"type": "array", "items": {"type": "object"}},
   "financing_status": {"type": "string"}, "financing_total": {"type": "number"},
   "rounds": {"type": "array", "items": {"type": "object"}},
   "tech_status": {"type": "string"}, "tech_total": {"type": "number"},
   "technologies": {"type": "array", "items": {"type": "object"}},
   "connections_status": {"type": "string"}, "connections_total": {"type": "number"},
   "connections": {"type": "array", "items": {"type": "object"}}}}}
```

(Add one pin per PredictLeads step in that workflow; the example shows one.) **Use the full JSON
Schema form for `outputSchema`** — the short form rejects the list fields with `validation_error`.

**Leave the `"$"` pins as they are.** Once a workflow has run, `graph validate` warns
`inputref_tool_node_path_missing_result_prefix` for each one and suggests `$.result`. Do not follow that
suggestion: the code step reads both `result` and `success`, and a pin to `$.result` alone would make
every step look failed.

## 4. Check, price, register

```
clay workflows graph validate <workflowId>          # expect "valid": true
clay workflows estimate-credits <workflowId>        # one run = one account
clay routines get workflow:<workflowId>              # not_found = not registered yet
clay routines create workflow <workflowId> --name "<workflow name>"
```

Registering is permanent — Clay has no command to remove a routine — so say so before doing it.
Check with `routines get`, not `routines list`, which pages 20 at a time.

## 5. Changing it later

- **Roles changed**: `clay workflows nodes update <workflowId> <role step> --input
  '{"tools":[…same tool, new "categories" and/or "jobTitleFilter" value…]}'` — send the whole `tools`
  entry back, keeping its `appAccountId`; leave out a filter that no longer applies.
- **Roles added where there were none**: create the role step with `incomingEdges` from the
  latest-postings step, then `nodes update` the news step to `{"incomingEdges": [{"sourceNode":
  "<role step>"}]}`, then add the `dept` pin to the code step's `inputSchema` (send the whole
  `inputSchema` back). `clay workflows nodes insert` with target `after-node` is the CLI's atomic
  alternative.
- **Roles removed**: remove the `dept` pin from the code step's `inputSchema` first, then
  `clay workflows nodes delete` the role step. In testing Clay reconnected the steps on either side;
  check with `graph get`, and if the news step was left without an incoming edge, point it at the
  latest-postings step.
- After any change: `graph validate`, and check the accounts as in §2.
- **The workflow was edited by hand** and validation fails: report what `graph validate` says and
  stop. Do not delete or rebuild a workflow the skill did not create.

## 6. Marking a workflow as built by this skill

If this skill's own `SKILL.md` frontmatter carries `marketplace_slug` and `marketplace_revision`,
the marker is `Sourced from marketplace skill: <marketplace_slug>@<marketplace_revision>`. When those
fields are absent — any copy that has not been published — skip the marker and say so; nothing needs to
be written then.

The description is set after creating, with `clay workflows update <workflowId> --description "<text>"`.
Read the current description first with `clay workflows get <workflowId>`:

| What `get` returns | Do this |
|---|---|
| `null` (a fresh workflow) | write one plain sentence on what the workflow fetches, then a newline and the marker |
| a description without a marker | append a newline and the marker, keeping what is there |
| this same marker | write nothing |
| any other marker | write nothing and report the conflict |
| the update fails | say the workflow exists and the marker could not be written |

Read it back after writing and check both the marker and any earlier text are there.
