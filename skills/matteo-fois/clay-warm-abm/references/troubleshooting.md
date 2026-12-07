# Troubleshooting: known errors and their fixes

Every Clay CLI command prints JSON. Errors print JSON on **stderr** with a non-zero exit code, so always read both
streams. When an error is not in this list: stop, show it, and ask. Do not retry in a loop.

## Setup and sign-in

| Symptom | Cause | Fix |
|---|---|---|
| `clay: command not found` | CLI not installed or not on PATH | Run the Clay plugin's `cli-setup` skill. The CLI installs to `~/.local/bin/clay`; use that path if PATH is stale. |
| `auth_required` (exit 3) | Not signed in | `clay login` (local) or `clay login --device` (remote or cloud session: show the link and code; the person approves in a browser). |
| `oauth_login_failed ... Timed out` | Sign-in link expired | Start a fresh `clay login --device` and send the new link right away. |
| `network_*` (exit 5) | Network | Check the network; do not restart sign-in. |
| Wrong workspace shown | `clay workspaces switch` is global | `clay workspaces list`, then `clay workspaces switch <id>`; confirm with `clay workspaces current`. |

## Preflight failures

| Check that failed | Fix for the person |
|---|---|
| No deals in Audiences (`count from opportunities` is 0) | In Clay: Audiences, Add data, Add source, their CRM. Turn Import on for Deals (Opportunities in Salesforce) with stage, close date, amount, closed lost reason and next step. Deals only reach Audiences this way. |
| Companies have no people linked (`count from companies where people.exists(title is_not_null)` is 0) | In the CRM import settings for People, add the link to their company, then re-import. Without it no contact can be chosen. |
| Closed Lost Reason or Next step missing on deals | Add those deal fields (HubSpot properties, or Salesforce opportunity fields such as a custom loss reason) to the Deals import and re-import. Salesforce: if there is no lost reason field at all, use `revisit.date_only`. |
| CRM detected wrongly (data from two CRMs, or an import tool in between) | Ask which CRM the deals and notes live in, rerun preflight with `--crm hubspot`, `--crm salesforce` or `--crm other`, and set `crm` in `icp.json` to match. |
| No HubSpot connection (`clay app-accounts list --filter type=hubspot` is empty) | Connect HubSpot in Clay (Settings, Connections). The CLI cannot create connections. |
| No Salesforce connection (check 6) | Connect Salesforce in Clay (Settings, Connections); the CLI cannot. It shows in `clay workflows actions list` under the Salesforce actions' `availableAppAccounts`. Or build without notes: `--crm other`. |
| Notes not readable for the test record | HubSpot: check the connection has access to notes; the record's `Sync status` must hold a HubSpot id. Salesforce: the connected user needs read access to Tasks, Events, Opportunities, Contact Roles and Contacts; the record's `Sync status` must hold the Account id (starts with 001). |
| A Salesforce read step fails (`INVALID_FIELD`, `MALFORMED_QUERY`, a field the org hides) | Read the query in "Find the Salesforce record" (q_tasks ... q_people) in `runs steps`. A field missing for that user (for example NextStep or Description hidden by field-level security) is fixed in Salesforce permissions. Stop and tell the person; never edit the query to read a different object. |
| "Find the Salesforce record" finds no id on a synced company | The sync status holds no Account id in a shape the step knows. Show the person the record's `Sync status` value (`clay audiences records get`) and stop: the plays still work without notes, and the shape can be added to `find_salesforce_id.py`. |
| `ERROR_WORKSPACE_SALES_REP_CREDIT_LIMIT_REACHED` | A per-user monthly limit, separate from the workspace balance. Only a workspace admin can raise it in Clay. |

## Building

| Symptom | Cause | Fix |
|---|---|---|
| `audience_writeback_invalid_mapping: Select a workflow field` | A static value in an Audiences write | Output the value from the code step before it and reference it. The templates already do this. |
| A trigger path resolves to nothing | Trigger fields are keyed by **display name**; only `$.fields.id` is an id | Use `$.fields['<display name>']`. setup_fields.py records display names as `name:<key>` in ids.json. |
| `Reference variable "a" cannot point to multiple node outputs` | Merge variable names reused across outputs | Each candidate needs its own variable name. Fixed in the templates. |
| `Trigger node ... can only have one outgoing edge` | Two steps wired to one trigger | Chain the steps. If it left an orphan node, delete that node (prefixed workflow only), then validate. |
| `trigger_not_connected` | An old trigger node left behind | Delete the orphan trigger node, then validate. |
| Account Agent `accountId` is null | The agent is not straight after an accounts trigger | Wire `accountId` to the trigger's `$.fields.id` (the templates do). |
| `Account agents are not enabled` | Workspace lacks Account Agents | Stop. The person asks Clay to enable them. |
| `validation_error` on `fields create`, "field limit" | Workspace field budget for that type is full | Stop. The person frees fields or picks fewer plays. |
| A name came back with " (2)" | That name was taken | Fine: the scripts store the real name. Check you are not duplicating an older run with another prefix. |
| `Search DSL parse error` | `is not null` or single quotes in `--query` | Use `is_not_null` and double-quoted strings; wrap the query in single quotes in the shell. |
| A filter counts fine but saving fails | Search support does not mean saved-segment support | Simplify the filter (fewer nested groups) and count again before saving. |
| `server_error` from `graph validate` (or another build call) after about 55 seconds | A slow Clay response, not your graph | Run the same build command again. The builder finds the workflow by name and updates it in place, so nothing is duplicated. |
| `rate_limited` on `code test` | 10 code tests a day | Use the local tests (`scripts/test_scoring.py`, `scripts/check_copy.py`); spend `code test` on the final version only. |

## Running (only after a yes)

| Symptom | Cause | Fix |
|---|---|---|
| `approval_required` | Runs, tests, publishes, deletes need a person | Follow the approval script in `safety.md`. |
| Approval id missing | It is on stderr | Read stderr. |
| `--wait` unknown | There is no wait flag | Poll `clay workflows runs get <runId>` every 5 to 10 seconds until `completed` or `failed`. |
| `not_found: No audience segment trigger found` | `runs test --audience-segment` needs a segment trigger on that segment | Use the workflow's own trigger segment. |
| `None of the selected records are currently in this audience` | Records not yet in the segment index | Wait a minute, count the segment again, then retry once. |
| A segment trigger did not fire for existing members | Segment triggers fire on **entry** only, on a periodic tick, and never backfill | Use `clay workflows runs test <wf> --audience-segment <seg> --record-ids <ids>` (approval) to run current members. |
| A whole batch failed with "Clay ran into a problem" | Declared input types are enforced at run time (for example a number into a string input) | Read `runs steps` for one failed run; leave the input untyped or convert in code. Fix, then rerun the failed runs (approval). |
| Run stuck `running` | Waiting on something such as a Slack approval | Expected; it continues when someone acts. |
| Accounts kept an old lane | Time-based rules (revisit window, signal fade, cooldown) changed after scoring | Set Rescore true on those accounts or rerun scoring on them (approval). |

## Copy

| Symptom | Fix |
|---|---|
| Many drafts are "Needs review" | Read `Check first:` in the play brief. Usual causes: no contact record id, no email on the contact, notes say the date has not come yet, words over or under the limits. Fix the data or the prompt, then rerun those accounts (approval). |
| A draft repeats words from the prompt | Ban that phrase in `banned_extra` in icp.json and rerun. |
| The engaged play has nothing specific | The CRM must name what they engaged with (webinar, issue, post). If it does not, those drafts go to Needs review by design. |

## Undo

`scripts/cleanup.py` removes only objects recorded in this run's state file that still carry the prefix, in a safe
order: workflows, then segments, then fields (deleting a field also strips it from segment filters, so segments go
first). Anything with the prefix that is not in the state file is listed as "not created by this skill, left
alone". Steps: `--list`, `--request` (one batch of Clay approval requests), ask the person once, `--approve` only
after their yes (or `--deny`), then `--verify`. Sequences cannot be deleted from the CLI: the person deletes them in
Clay from the printed links. If the state file is lost, nothing can be proven to be this skill's: delete by hand in
Clay, never by prefix alone.
