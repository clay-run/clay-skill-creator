# Build and test with the Clay CLI

Every `clay` command prints JSON, and `clay <command> --help` shows the exact shapes and error codes.

## 1. Check the CLI
```bash
clay whoami
```
If `clay` isn't installed or isn't signed in, run the Clay setup skill, or `clay login`. Confirm the workspace name with the user before building anything.

## 2. Budget
```bash
clay budgets list
```
- One budget: use its id.
- Several: ask the user which one the play spends from. Never pick for them.
- None (the list is empty): leave `--budget-id` off.

## 3. The trigger segment
```bash
clay audiences list
```
- Use an existing account segment that matches the play's filter, or have the user create one in Clay. Example for the blueprint: competitor mentioned on a call in the last 90 days AND the account has an owner.
- Trigger types (`clay workflows triggers create --help`):
  - `audience_segment`: runs when an account joins the segment. This is the default.
  - `audience_scheduled`: runs the segment on a schedule.
  - `audience_signal`: runs when a Clay signal fires.
- Test runs need a segment trigger.
- Publishing a segment trigger can fire for every account already in the segment. Keep the workflow unpublished until the tests look right.

## 4. Build
```bash
python3 scripts/build_workflow.py play.json --plan
python3 scripts/build_workflow.py play.json --segment-id <audseg_…> [--budget-id <budget>] --name "<Play name>"
```
The script:
- Creates any missing Audiences fields, as text.
- Creates the workflow and the segment trigger.
- Creates every node with `@references` rewritten to the new node ids.
- Auto-lays out the canvas and validates it.
- Writes `play.built.json` with every new id.

It runs nothing.

If a node fails to create, the error names the field. Fix the blueprint and either:
- delete the half-built workflow (`clay workflows delete <id>`, after the user agrees) and rebuild, or
- create the remaining nodes one at a time with `clay workflows nodes create <wf> --input <spec.json>`.

Read back what was built:
```bash
clay workflows graph validate <wf>
clay workflows diagram <wf>
```

## 5. Test
Pick 1 to 3 accounts:
- One with a strong existing contact.
- One with no eligible contact, which tests the search route.
- One with sparse data.

```bash
clay workflows runs test <wf> --audience-segment <audseg_…> --record-ids <id1>,<id2>
```
- If the workspace needs approval, this returns `approval_required` with an `aar_…` id and a credit estimate. Tell the user the record count and the estimate. Run `clay approvals approve <aar_…>` only after they say yes.
- Watch the run until it finishes: `clay workflows runs get <runId>`, roughly every 15 seconds.
- Then read every step: `clay workflows runs steps <wf> <runId>`.

Check each run for:
- **Failures.** A failed step's `errors` names the problem. "Missing required inputs" means an input isn't mapped, or a route wasn't taken. Make the input optional, or remap it.
- **The pick.** Is the top contact the person a rep would choose? If not, adjust the weights, or the fallback search titles and ranking.
- **Facts.**
  - Public initiatives are dated within 12 months and credited to the company.
  - Call quotes are paraphrased and credited correctly.
  - Nothing is invented.
- **Copy.**
  - Within the lengths.
  - In the team's voice.
  - The CTA matches the account.
  - No gendered pronouns and no vendor name (when the user asked for that).
- **Time and cost.** `clay workflows runs get` reports `duration`, `dataCreditsUsed` and `actionCreditsUsed`. Steps with no dependency between them should start in the same second. If one research step runs long, tighten its search budget in the prompt: agents have no hard step limit.

Fix one thing, then re-test on the same accounts:
```bash
clay workflows nodes update <wf> <nodeId> --input '{"agentPrompt": "…"}'
```
Use `clay workflows snapshots` to undo a change.

## 6. Hand off
Give the user:
- The workflow link.
- Cost and time per account from the tests.
- The fields each run fills on companies and contacts.
- How to publish and turn on the trigger.
- What isn't connected yet (CRM, sequencer, Slack) and how to add it (adapt.md).
