# Building the ranker's Clay workflow (exact specs)

> **Built, checked and run on 2026-11-26 with Clay CLI 1.23.0**, including one build from scratch by an
> agent following only these files. With a role step, `clay workflows estimate-credits` priced one
> account at 1.5 data credits and 3 action runs on Clay's managed PredictLeads account, and 0 data
> credits and 3 action runs on a workspace's own PredictLeads account. Where these specs and the live CLI
> help disagree, the help is right.

The workflow takes one account per run and returns one compact record:

```
Manual trigger (domain, window_days, window_start)
  → Active jobs, all departments      (job openings, limit 1)
  → Active jobs, your roles           (job openings, your departments and/or title keywords, limit 25) — only if roles were named
  → News events                       (news events, found since window_start, the 22 scored categories)
  → Compact for scoring               (code: scripts/compact_signals.py)
```

Steps run one after another; each later step reads the earlier outputs it needs by node id, so
nothing is copied forward.

## 1. Create the workflow, its failure setting and its trigger

1. Run `clay budgets list`. If it lists budgets, the workflow must be created with `--budget-id`: use
   the only one, or ask the user which when there are several. If it answers `plan_upgrade_required`,
   the workspace has no budgets; create without one.
2. `clay workflows create --name "PredictLeads account ranker" [--budget-id <id>]`
3. `clay workflows update <workflowId> --on-node-failure continue_empty` — a PredictLeads call that
   fails (it happens: timeouts on large companies were seen in testing) then finishes with empty output
   and the run carries on, so the account is still scored on what did come back. The code step reports
   that part as `error`. If this answers `auth_forbidden` with "Node failure policies are not enabled for this workspace" (seen in testing; signing in again, which the message suggests, does not change it), the setting is not enabled for the workspace:
   carry on without it, and a failed call fails that account's run instead.
4. `clay workflows triggers create <workflowId> --input trigger.json`

`trigger.json`:

```json
{"triggerType": "manual",
 "inputSchema": {"type": "object",
   "properties": {
     "domain": {"type": "string", "description": "Company domain, e.g. acme.com"},
     "window_days": {"type": "number", "description": "Lookback window in days, e.g. 90"},
     "window_start": {"type": "string", "description": "First day of the window, YYYY-MM-DD"}},
   "required": ["domain", "window_days", "window_start"]}}
```

The create response carries `workflowNodeId` — the trigger's canvas node. Wire the first step to it,
never to `resourceId`. A manual trigger is created with `snapshotId: "latest"`, so routine runs use the
current draft and nothing needs publishing.

## 2. The PredictLeads steps

Create each with `clay workflows nodes create <workflowId> --input <file>` and keep the returned
`nodeId`; each step's `incomingEdges` points at the step before it.

```json
{"nodeType": "tool", "name": "Active jobs, all departments",
 "incomingEdges": [{"sourceNode": "<trigger workflowNodeId>"}],
 "tools": [{"toolType": "clay_action",
   "actionPackageId": "aa68bb13-b114-404a-a5cf-f920e72fbc90", "actionKey": "predict-leads-get-job-openings-for-company-v3",
   "inputMappingConfig": {
     "unparsedDomain": {"type": "reference", "expression": "{{domain}}"},
     "days_since_posted": {"type": "reference", "expression": "{{window_days}}"},
     "limit": {"type": "static", "value": 1}}}]}
```

The role step — create it **only when roles were named** — is the same action with `incomingEdges` from
the step above, and one or both of the filters:

```json
{"nodeType": "tool", "name": "Active jobs, your roles",
 "incomingEdges": [{"sourceNode": "<all-departments step nodeId>"}],
 "tools": [{"toolType": "clay_action",
   "actionPackageId": "aa68bb13-b114-404a-a5cf-f920e72fbc90", "actionKey": "predict-leads-get-job-openings-for-company-v3",
   "inputMappingConfig": {
     "unparsedDomain": {"type": "reference", "expression": "{{domain}}"},
     "days_since_posted": {"type": "reference", "expression": "{{window_days}}"},
     "categories": {"type": "static", "value": ["<department>", "<department>"]},
     "jobTitleFilter": {"type": "static", "value": ["<title keyword>", "<title keyword>"]},
     "limit": {"type": "static", "value": 25}}}]}
```

Leave out `categories` or `jobTitleFilter` when it is not used. `jobTitleFilter` matches any of the
words or phrases in job titles, such as `["Drug Product", "CMC", "Formulation"]`; a list is accepted
although the action describes the field as comma-separated text. **Give the role step `limit` 25, not
1.** With the department filter alone, `total_job_count` is the exact filtered total whatever the page
size; with title keywords it counts only the postings returned (measured: 1 at `limit` 1, 19 at `limit`
25 and 100 for the same filter). At 25 the count is exact up to 25, and
`more_matches_than_we_can_display` comes back true beyond that (seen on three companies). The
`fieldPathFilters` input did not trim the postings in a direct test, so it is not used.

The news step, with `incomingEdges` from the last job step:

```json
{"nodeType": "tool", "name": "News events",
 "incomingEdges": [{"sourceNode": "<previous step nodeId>"}],
 "tools": [{"toolType": "clay_action",
   "actionPackageId": "aa68bb13-b114-404a-a5cf-f920e72fbc90", "actionKey": "predict-leads-get-events-for-company-v3",
   "inputMappingConfig": {
     "unparsedDomain": {"type": "reference", "expression": "{{domain}}"},
     "found_at_from": {"type": "reference", "expression": "{{window_start}}"},
     "categories": {"type": "static", "value": [
       "receives_financing", "expands_offices_to", "expands_offices_in", "expands_facilities",
       "opens_new_location", "increases_headcount_by", "launches", "signs_new_client",
       "partners_with", "acquires", "goes_public",
       "hires", "promotes", "leaves", "retires",
       "decreases_headcount_by", "closes_offices", "declares_bankruptcy", "loses_client",
       "files_suit_against", "has_issues_with", "ends_partnership_with"]}}}]}
```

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

`inputSchema` pins each step's **whole** output (`"$"`), which is `{"result": …, "success": …}`;
`code` is the full text of `scripts/compact_signals.py`. The role step's output is pinned as `dept`;
leave that pin out when there is no role step.

```json
{"nodeType": "code", "name": "Compact for scoring",
 "incomingEdges": [{"sourceNode": "<news step nodeId>"}],
 "inputSchema": {"type": "object", "properties": {
   "domain": {"type": "string", "sourceNodeId": "<trigger workflowNodeId>", "sourcePath": "$.domain"},
   "jobs":   {"type": "object", "sourceNodeId": "<all-departments step>", "sourcePath": "$"},
   "dept":   {"type": "object", "sourceNodeId": "<role step>", "sourcePath": "$"},
   "news":   {"type": "object", "sourceNodeId": "<news step>", "sourcePath": "$"}}},
 "code": "<contents of scripts/compact_signals.py>",
 "outputSchema": {"type": "object", "properties": {
   "domain": {"type": "string"},
   "jobs_total": {"type": "number"}, "jobs_status": {"type": "string"},
   "dept_total": {"type": "number"}, "dept_status": {"type": "string"},
   "dept_more": {"type": "boolean"},
   "dept_titles": {"type": "array", "items": {"type": "string"}},
   "news_total": {"type": "number"}, "news_returned": {"type": "number"},
   "news_status": {"type": "string"},
   "events": {"type": "array", "items": {"type": "object"}}}}}
```

**Use the full JSON Schema form for `outputSchema`.** The short form (field → type, without the outer
`"type": "object", "properties"`) rejects the list fields with `validation_error`.

**Leave the `"$"` pins as they are.** Once the workflow has run, `graph validate` warns
`inputref_tool_node_path_missing_result_prefix` for each one and suggests `$.result`. Do not follow that
suggestion: the code step reads both `result` and `success`, and a pin to `$.result` alone would make
every step look failed.

## 4. Check, price, register

```
clay workflows graph validate <workflowId>          # expect "valid": true
clay workflows estimate-credits <workflowId>        # one run = one account
clay routines get workflow:<workflowId>              # not_found = not registered yet
clay routines create workflow <workflowId> --name "PredictLeads account ranker"
```

Registering is permanent — Clay has no command to remove a routine — so say so before doing it.
Check with `routines get`, not `routines list`, which pages 20 at a time.

## 5. Changing it later

- **Roles changed**: `clay workflows nodes update <workflowId> <role step> --input
  '{"tools":[…same tool, new "categories" and/or "jobTitleFilter" value…]}'` — send the whole `tools`
  entry back, keeping its `appAccountId`; leave out a filter that no longer applies.
- **Roles added where there were none**: create the role step (spec in §2) with `incomingEdges` from
  the all-departments step, then `nodes update` the news step to `{"incomingEdges": [{"sourceNode":
  "<role step>"}]}`, then add the `dept` pin to the code step's `inputSchema` (send the whole
  `inputSchema` back). `clay workflows nodes insert` with target `after-node` is the CLI's atomic
  alternative.
- **Roles removed**: remove the `dept` pin from the code step's `inputSchema` first, then
  `clay workflows nodes delete` the role step. In testing Clay reconnected the steps on either side;
  check with `graph get`, and if the news step was left without an incoming edge, point it at the
  all-departments step.
- After any change: `graph validate`, and check the accounts as in §2.
- **The workflow was edited by hand** and validation fails: report what `graph validate` says and
  stop. Do not delete or rebuild a workflow the skill did not create.

## 6. Marking the workflow as built by this skill

If this skill's own `SKILL.md` frontmatter carries `marketplace_slug` and `marketplace_revision`,
the marker is `Sourced from marketplace skill: <marketplace_slug>@<marketplace_revision>`. When those
fields are absent — any copy that has not been published — skip the marker and say so; nothing needs to
be written then.

The description is set after creating, with `clay workflows update <workflowId> --description "<text>"`.
Read the current description first with `clay workflows get <workflowId>`:

| What `get` returns | Do this |
|---|---|
| `null` (a fresh workflow) | write "Ranks accounts by PredictLeads hiring and news signals." then a newline and the marker |
| a description without a marker | append a newline and the marker, keeping what is there |
| this same marker | write nothing |
| any other marker | write nothing and report the conflict |
| the update fails | say the workflow exists and the marker could not be written |

Read it back after writing and check both the marker and any earlier text are there.
