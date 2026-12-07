# Building the owner-finder workflow

The graph is two nodes: a manual trigger, then one agent node. There is no branch, no merge, no
tool node and no write node. The agent node reads the trigger's fields through pins and returns six
flat fields.

```
Manual trigger (bid, name, url, city, state, industry)
        │
        ▼
Agent node "Find owner" (Claygent, web search on) → bid, owner_name, owner_role,
                                                     co_owner_name, evidence_urls, confidence
```

**Before anything else, run `clay workflows --help`, `clay workflows triggers create --help` and
`clay workflows nodes create --help`.** Their help text is the spec for the CLI you actually have.
The JSON shapes below are what worked on CLI 1.13.0 in November 2026; if the help text disagrees,
follow the help text.

## 1. Create the workflow and its trigger

```
clay budgets list                     # pass --budget-id if the workspace uses budgets
clay workflows create --name "WORKFLOW_NAME"
```

The trigger is manual, with six string inputs:

```json
{"triggerType": "manual",
 "inputSchema": {"type": "object",
   "properties": {
     "bid":      {"type": "string", "description": "Row id, echoed back"},
     "name":     {"type": "string", "description": "Business name as listed"},
     "url":      {"type": "string", "description": "Business website"},
     "city":     {"type": "string"},
     "state":    {"type": "string"},
     "industry": {"type": "string"}},
   "required": ["bid", "name", "url", "city", "state", "industry"]}}
```

`clay workflows triggers create WORKFLOW_ID --input trigger.json` returns `workflowNodeId`. That is the
trigger's canvas node id, and the agent node's pins point at it.

## 2. Find the OpenAI connection

```
clay app-accounts list --filter type=gpt-3
```

Clay files OpenAI connections under the type `gpt-3`. The list includes a Clay-managed one and any the
installer connected themselves; use the id (`aa_…`) of the one they confirmed as
`OPENAI_CONNECTION_ID` below. If `authAccountId` is rejected, the error names the connections that
are available, so use one of those rather than guessing.

## 3. Create the agent node

Send the name, the prompt and the model **in one call**. Sending them separately can blank the
prompt.

```json
{"nodeType": "agent",
 "name": "Find owner",
 "agentName": "Local owner finder",
 "agentPrompt": "the prompt from references/claygent-prompt.md, verbatim",
 "agentModel": "MODEL",
 "agentInternetSearchEnabled": true,
 "authAccountId": "OPENAI_CONNECTION_ID",
 "inputSchema": {"type": "object", "properties": {
   "bid":      {"type": "string", "sourceNodeId": "TRIGGER_NODE_ID", "sourcePath": "$.bid"},
   "name":     {"type": "string", "sourceNodeId": "TRIGGER_NODE_ID", "sourcePath": "$.name"},
   "url":      {"type": "string", "sourceNodeId": "TRIGGER_NODE_ID", "sourcePath": "$.url"},
   "city":     {"type": "string", "sourceNodeId": "TRIGGER_NODE_ID", "sourcePath": "$.city"},
   "state":    {"type": "string", "sourceNodeId": "TRIGGER_NODE_ID", "sourcePath": "$.state"},
   "industry": {"type": "string", "sourceNodeId": "TRIGGER_NODE_ID", "sourcePath": "$.industry"}}},
 "incomingEdges": [{"sourceNode": "TRIGGER_NODE_ID"}]}
```

Then send the output schema from `references/claygent-prompt.md` as a **separate**
`clay workflows nodes update` call.

## 4. Read it back before going further

```
clay workflows nodes get WORKFLOW_ID NODE_ID
clay workflows graph validate WORKFLOW_ID
```

Check all of these on the read-back. Each one has gone wrong on a real build:

| Check | What went wrong when it was skipped |
|---|---|
| `outputSchema` has all six keys | an update that touches the prompt can wipe a schema that was already set |
| every `inputSchema` property has `sourceNodeId` and `sourcePath` | properties without a pin are dropped on save |
| the prompt has no angle brackets and contains all five double-brace tokens | angle-bracket placeholders are removed on save, without any error |
| `agentModel` is the model the installer chose | the field accepts any string, so a misspelt model id is saved without complaint |
| `authAccountId` is the OpenAI connection the installer confirmed (or null only if they chose Clay data credits) | a stale or wrong connection failed every OpenAI-model run with "The API key is invalid" |
| `graph validate` returns `valid: true` | — |

If you have to change the prompt later, resend the output schema afterwards and read the node back
again.

## 5. Make it runnable in batches

```
clay workflows publish WORKFLOW_ID
clay routines create workflow WORKFLOW_ID --name "WORKFLOW_NAME"
```

The routine id is `workflow:WORKFLOW_ID`. Inline runs take 1 to 100 items as
`{"items": [{"id": "...", "inputs": {...}}]}`. Larger sets go in a JSONL file with one
`{"id": ..., "inputs": {...}}` per line, passed with `--bulk`. A bulk run's results come back as a
`resultUrl` that expires after about 15 minutes; download the file as soon as the run completes.

## 6. Read the cost from the platform, not from the balance

```
clay workflows analysis aggregate --workflow WORKFLOW_ID --input '{"groupBy":["status"],"versionScope":"all"}'
```

This returns run counts, data credits and action credits per status for this workflow only. The
workspace balance is the wrong instrument: other activity in the workspace moves it too. On the
installer's own OpenAI key, data credits should read 0; the model cost appears only in their OpenAI
usage page.
