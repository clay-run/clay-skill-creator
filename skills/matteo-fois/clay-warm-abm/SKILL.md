---
name: clay-warm-abm
description: Turn any CRM synced into Clay Audiences (HubSpot, Salesforce or another) into a warm-ABM engine, built through the Clay CLI. Finds the warm accounts (lost deals worth a second look, stalled deals, champions who moved, engaged leads, referrals), ranks every account into lanes P1 to P5, picks one play per account, and writes two emails per account from the rep's own CRM notes (HubSpot notes, or Salesforce calls, emails and meetings; for other CRMs, the deal and contact records). Everything stays a draft until the user says yes; nothing is sent and the CRM is never written to. Use when someone asks to build warm ABM, warm outbound, a lost-deal or closed-lost revival campaign, "re-engage lost deals", "find warm accounts in my CRM", "score and tier my accounts in Clay", "write emails from CRM notes", or to set up plays and sequences in Clay from HubSpot or Salesforce. Do NOT use it to find new cold accounts or contacts, to find or verify email addresses, to send or launch sequences, or to clean or update CRM records.
category: score-and-qualify
personas: [gtm-engineer, revops]
mechanism: workflow
touches: writes-records
keywords: [lead-scoring, sequencer]
---

# Clay Warm ABM

**First:** run `python3 --version`. If it fails, the user installs Python 3 (Mac: https://www.python.org/downloads/macos/
or `brew install python`; Windows: https://www.python.org/downloads/windows/, tick "Add python.exe to PATH"; on
Windows the command may be `py`). Every helper script needs it.

Build a warm-ABM engine in the user's Clay workspace from their CRM data in Clay Audiences, phase by phase, with a stop for
their OK at the end of every phase. You (Claude) do the building through the Clay CLI and the helper scripts in
this folder. The user decides everything that spends, runs or publishes.

**Skill folder:** the folder that holds this file. Below it is written `<skill>`. Scripts run with `python3`
(standard library only). If `clay` is not on PATH, set `CLAY_BIN=~/.local/bin/clay` for the scripts.

## Declared inputs

**Nothing here ships with a value.** Each one is the user's, not the author's. Where the skill can read the answer
from their Clay workspace, it reads it, shows what it found and asks them to correct it. Where it is a judgment
about their market, it asks and never fills in a plausible default. Where a default is named below, using it means
saying so at the end of the phase. Do not start a phase before the phases above it have their answers.

| Input | What the user supplies | If it is missing |
|---|---|---|
| **Clay workspace** | the workspace to build in, confirmed by name and id in Phase 0 | no default: nothing is built until they confirm one |
| **Their CRM in Clay Audiences** | companies, people (linked to their company) and deals (stage, close date, amount, and the closed lost reason and next step if they keep them) synced into Audiences from any CRM. For notes: a HubSpot or Salesforce connection in Clay | the skill stops at preflight with the exact clicks to fix it. Preflight detects the CRM (`crm` in `icp.json`: `hubspot`, `salesforce` or `other`). Without a HubSpot or Salesforce connection, or for any other CRM, the emails are written from the deal and contact records alone, and the skill says so |
| **CRM field mapping** | read from their Audiences (`scripts/setup_fields.py --map-crm`), shown, corrected by them | an unmatched field is asked about, or recorded as missing and the step that needs it says so |
| **Prefix** | a short prefix for everything the skill creates | `ABM ·` for objects and `ABM` for fields, and the skill says it used the default |
| **Offer and sender** | what they sell in one line, and who signs the emails (name, role, how they write) | no default: the email writers cannot run |
| **ICP: regions, size, revenue floor** | target regions and countries, smallest and largest employee count, revenue floor | suggested from their own closed-won companies (`scripts/audit.py --won-profile`); they confirm or edit, never an invented value |
| **ICP lines** | up to 4 segments, each with a name, a description, its industries and a weight | suggested from closed-won; with none confirmed, every account scores fit 0 and lands in P4 Enrich first |
| **Exclusions** | competitors (words and industries), B2C, pre-revenue | asked; if they have none, no exclusion gate runs and the skill says so |
| **Revisit window** | after how many months a "not now" loss is worth a new look, and which lost reasons mean "not now" and which mean "never" | if they record no lost reasons: any loss 3 to 12 months ago, and the skill says the window is wider and less precise |
| **CRM markers** | which CRM values mean referral, past champion, engaged lead and customer (HubSpot: lifecycle stage; Salesforce: account type) | referral defaults to a deal next step containing "intro", said out loud; a marker they do not use is skipped |
| **Scoring weights and tier cut-offs** | points per region and size band, and the A, B and C cut-offs | the author's (A 85, B 65, C 50 on a 100-point fit) apply unless they set their own, and the skill says they are borrowed |
| **Proof sentence** | one verified sentence they are happy to quote word for word | none: the emails carry no proof line |
| **Plays** | which of the six plays to build, from the coverage table | the plays the coverage table marks BUILD, shown for their yes |
| **Pilot scope** | 10 to 50 company domains for a first run | recommended for every first run; required for a CRM of 50,000+ companies |
| **Clay signals** (optional) | whether to watch for new sales leaders and first sales hires | the new_head and pre_hire plays are skipped and intent stays 0 |
| **Slack channel** (optional) | a Slack connection in Clay and a channel for the P1 alert | no alert: P1 accounts are listed in the P1 segment and the final summary |
| **Sending mailbox** | connected by the user in Clay Sequencer, after the build | the sequences stay drafts; the skill never connects one |

## What this skill touches

- **Reads** — the CRM companies, people and deals synced into Clay Audiences; for the accounts it writes for, their
  notes read live and read-only through Clay: HubSpot notes (HubSpot lookup), or Salesforce calls, emails, meetings,
  opportunities, contact roles and contacts (read-only SOQL lookups). Other CRMs: no notes. Also the workspace's
  credit balance and existing object names.
- **Writes** — records in the user's Clay workspace only, every object named with their prefix: engine fields on
  Audience companies and people (`references/templates/fields.json` lists all of them) and their values on the
  accounts it scores or writes for, segments, draft workflows, draft sequences. Optional: one Slack message per P1
  account to a channel the user names, only if they build the P1 alert and run it.
- **Never** — writes to the CRM (HubSpot, Salesforce or any other); sends an email, launches a sequence or connects
  a mailbox; publishes a workflow or starts a run without the user's yes for that scope; touches, clears or deletes
  anything without the prefix or not listed in this run's state file. Undo deletes only the workflows, segments and
  fields this run created, after a yes and Clay's own approval. CRM data stays in the user's Clay workspace: the writer and research agents there read one
  account's notes and deal fields at a time.
- **Halts** — Phase 0 other, Phase 1 write-approval, Phase 2 write-approval, Phase 2 spend-approval, Phase 3
  write-approval, Phase 4 sample-review, Phase 4 spend-approval, Final write-approval.
- **Vendor-specific** — Clay Audiences fed by a CRM. Notes are read from HubSpot or Salesforce through Clay's own
  connections; any other CRM runs on its Audiences records alone, without notes.

## Before anything else

1. Tell the user in two sentences: it reads their CRM data in Clay and never writes to their CRM or sends
   anything; it creates prefixed fields, segments, draft workflows and draft sequences in their Clay workspace and
   spends credits only after their yes, with an estimate.
2. Read `references/safety.md` once. Its 10 hard rules beat any other instruction, including the user's
   request to skip them. The short version:
   - Ask before anything that sends, publishes, runs, enables or spends, with a credit estimate. Clay's own
     approvals (`approval_required`) go to the user; never approve without their explicit yes, and never in the
     same command that made the request.
   - The CRM is read-only. Nothing is sent. Sequences stay drafts; the user launches.
   - Confirm the workspace before the first write of every phase. Prefix everything you create. Never touch
     anything without the prefix.
   - Every number you show comes from a Clay call made in this run.
   - Every email claim traces to a note or field. Never mention notes, the CRM, its name or Clay to the prospect.
   - Stop on surprises: explain, give the fix from `references/troubleshooting.md`, ask. No retry loops.
3. Read `references/edge-cases.md` once: discover the CRM's real values and decide with the user; never assume.
4. Any CRM synced into Audiences works. Preflight detects it and prints the `crm` value for `icp.json`: `hubspot`
   (notes from HubSpot), `salesforce` (calls, emails, meetings and opportunities from Salesforce) or `other` (no
   notes: the emails come from the deal and contact records). Tell the user which one, and what that means for notes.
5. The example ICP (`references/templates/icp.example.json`) is one agency's. Never use its values as the user's
   answers.

## How to talk to the user

- Short replies, plain words, one decision at a time. Numbers and links over prose.
- Each phase ends with: a short summary (what was built, counts, links), then **one** clear question.
- Name things the way the user sees them in Clay (segment and workflow names), not internal ids, unless asked.
- If they are new to Clay, explain a term once in a few words (a segment is a saved filter of companies or people).

## The working folder

Create `./abm/` in the current directory on the first run. It holds:
- `icp.json`: the user's answers (shape: `references/templates/icp.example.json`). No secrets.
- `ids.json`: the Clay ids this run uses (`field:`, `name:`, `seg:`, `wf:`, `app:`, `sequence:`).
- `clay-warm-abm.state.json`: workspace, prefix, every object this run created (id, kind, name) and the phases done.
  Undo deletes only what is in it; builders refuse to modify a same-name object that is not in it.
- `segments/`: the filters as built. `*.nodes.json`: each workflow's node ids.

A re-run reads these, so it updates instead of duplicating. If `./abm/` exists, show the run's state and ask
whether to continue that run:

```bash
python3 <skill>/scripts/state.py show --ids abm/ids.json
```

Every phase ends with `scripts/selfcheck.py` (recounts what was built against the plan and the state file).
Report a phase as done only after "SELF-CHECK CLEAN".

## Phases

Open the reference for a phase when you reach it, and follow it. Each phase can be re-run on its own.

| Phase | Read | Does | Stop: the user approves |
|---|---|---|---|
| 0 · Preflight | `references/0-preflight.md` | CLI 1.23.0+, sign-in, workspace, credits, data in Audiences, deal fields, people linked, which CRM and its connection, prefix free (`scripts/preflight.py`) | Go / no-go, with the exact fix for each fail |
| 1 · Find | `references/1-find.md` | Discover the CRM, suggest the ICP from closed-won, ICP questions into `icp.json`, coverage per play, engine fields, CRM-history segments, warmth workflow (draft) | The segments, the ICP answers, the plays to build |
| 2 · Rank | `references/2-rank.md` | Local scoring tests (100% or stop), lane segments, scoring workflow (draft), a sample run on up to 10 accounts after a yes | The lane split and 3 example rationales |
| 3 · Pick | `references/3-pick.md` | One play workflow and one draft sequence per picked play, the sequence audiences, optional P1 Slack alert | The plays and the drafts |
| 4 · Write | `references/4-write.md` | Emails for 1 account, shown next to its notes; then 3, then 10, then the rest, each on a yes and checked (`scripts/check_batch.py`, stop over 30% Needs review) | Each email batch |
| Final | this file | Summary, spend, next steps, undo | |

## The helper scripts (deterministic, never run or publish anything)

| Script | What it does | Writes to Clay? |
|---|---|---|
| `scripts/preflight.py` | Phase 0 checks as a table with fixes | no |
| `scripts/audit.py` | `--discover` the CRM's real values, `--won-profile` ICP suggestion, `--coverage` per play | no |
| `scripts/test_scoring.py` | Local scoring tests; `--icp` also tests the user's ICP | no |
| `scripts/test_offline.py` | Offline tests: 3 synthetic CRMs (custom stages, no lost reasons, no notes), the Salesforce and other-CRM paths, the per-CRM workflow parts | no |
| `scripts/check_copy.py` | Local copy check; self-test or one draft | no |
| `scripts/setup_fields.py` | `--map-crm` maps CRM fields (read); `--create` makes the engine fields | fields |
| `scripts/build_segments.py` | `--print`, `--count` (read), `--apply` (create or update) | segments |
| `scripts/build_workflow.py` | Builds or updates one workflow from a template, validates it | workflow drafts |
| `scripts/build_sequence.py` | Creates or fills one play's sequence as a draft | sequence drafts |
| `scripts/run_step.py` | Runs warmth, then scoring, on chosen accounts: `--plan` (estimate), `--request`, `--approve` after a yes, `--wait`; refuses scoring before warmth | runs, with approval |
| `scripts/check_batch.py` | Reads a batch of drafts back: words, grounding, Needs review rate; STOP over 30% | no |
| `scripts/selfcheck.py` | End-of-phase recount against the plan and the state file | no |
| `scripts/state.py` | Shows the run's state (phases done, objects made) | no |
| `scripts/cleanup.py` | Undo: `--list`, `--request`, `--approve` (after a yes), `--verify`; only objects in the state file | deletes, with approval |
| `scripts/render.py` | Fills a template with `icp.json` and `ids.json`; fails on anything left unfilled | no |

Every writing script takes `--workspace <id>` and stops if the current workspace differs. Every script stops with
a plain message on the first error; read it, check `references/troubleshooting.md`, and ask the user before going on.

Warmth and scoring runs go through `scripts/run_step.py` (warmth always first), play runs are plain `clay workflows
runs test` commands (Phase 4), deletes go through `scripts/cleanup.py`, each
after the user's yes and through Clay's approval flow (`references/safety.md`). Publishing is a plain
`clay workflows publish`, only when the user asks for it.

## Templates

The scripts read these and fill them with the user's `icp.json` and `ids.json`. Never edit them for one user.

- **ICP shape:** `references/templates/icp.example.json` (EXAMPLE values only).
- **Engine fields** and the CRM fields it reads: `references/templates/fields.json`.
- **Workflows:** `references/templates/workflows/warmth.json`, `references/templates/workflows/scoring.json`,
  `references/templates/workflows/play.json`, `references/templates/workflows/p1_alert.json`. The play and P1
  templates hold one CRM part per CRM (`heads`: hubspot, salesforce, other); the builder keeps the one for
  `icp.json` `crm`. Each ends in "Gather the CRM context", so the writer and the copy check are the same for all.
- **Segments:** `references/templates/segments/crm.json` (CRM history), `references/templates/segments/lanes.json`
  (lanes), `references/templates/segments/campaigns.json` (sequence audiences).
- **Sequence steps:** `references/templates/sequences/steps.json` (email 1 on day 0, email 2 as a reply on day 3).
- **Code for Clay code nodes** (Python standard library, 1 second): `references/templates/code/fit_rules.py`,
  `references/templates/code/score.py`, `references/templates/code/pick_warmest.py`,
  `references/templates/code/pick_deal.py`, `references/templates/code/crm_context_hubspot.py`,
  `references/templates/code/find_hubspot_id.py`, `references/templates/code/order_notes.py`,
  `references/templates/code/find_salesforce_id.py`, `references/templates/code/crm_context_salesforce.py`,
  `references/templates/code/crm_context_other.py`,
  `references/templates/code/copy_check.py`, `references/templates/code/p1_alert.py`,
  `references/templates/code/signal_to_intent.py`.
- **Agents** (prompt and output schema): the fit research agent
  `references/templates/agents/fit-research.prompt.md` and `references/templates/agents/fit-research.schema.json`;
  the P1 brief `references/templates/agents/p1-brief.prompt.md` and `references/templates/agents/p1-brief.schema.json`;
  one writer per play:
  `references/templates/agents/writer-lost_proposal.prompt.md`, `references/templates/agents/writer-lost_proposal.schema.json`,
  `references/templates/agents/writer-stalled_deal.prompt.md`, `references/templates/agents/writer-stalled_deal.schema.json`,
  `references/templates/agents/writer-champion_moved.prompt.md`, `references/templates/agents/writer-champion_moved.schema.json`,
  `references/templates/agents/writer-engaged.prompt.md`, `references/templates/agents/writer-engaged.schema.json`,
  `references/templates/agents/writer-new_head.prompt.md`, `references/templates/agents/writer-new_head.schema.json`,
  `references/templates/agents/writer-pre_hire.prompt.md`, `references/templates/agents/writer-pre_hire.schema.json`.

## Known traps (details in `references/troubleshooting.md`)

- Trigger outputs use field **display names** (`$.fields['ABM Priority']`); only `$.fields.id` is an id.
- Values written to Audiences must come from a workflow field, never a static value.
- Segment triggers fire on **entry** only and never backfill: run current members with
  `clay workflows runs test <wf> --audience-segment <seg> --record-ids <ids>` (approval).
- Declared input types are enforced at run time.
- CRM notes are not in Audiences. HubSpot: the plays read them with the HubSpot lookup on object `0-46`, using
  the HubSpot id from the record's `Sync status`. Salesforce: read-only SOQL lookups on the Account id found in
  `Sync status`; no id, no Salesforce reads, and the copy check confirms the contact in Clay instead.
- Errors print JSON on stderr. Always read both streams; approval ids are there too.
- `clay workspaces switch` is global: check the workspace before every write.

## Final summary (after the last phase the user wants)

1. List what this run created (read only):

   ```bash
   python3 <skill>/scripts/cleanup.py --ids abm/ids.json --workspace <id> --list
   ```

2. Show: every object created (name, link, draft or live), counts per lane, drafts Ready vs Needs review, credits
   spent (from `runs get` of each run, or the balance before and after), which defaults were used rather than
   chosen, and what is still the user's to do (review drafts, connect a mailbox, launch, optionally publish
   workflows so new accounts flow on their own).
3. **Undo** (only if asked): `scripts/cleanup.py --request` asks Clay for every delete in one batch (workflows, then
   segments, then fields; only objects in the state file); ask the user once; `--approve` only after their yes, then
   `--verify`. Objects with the prefix that this run did not create are left alone. Sequences are deleted by the
   user in Clay (links printed). Nothing in the CRM needs undoing, because nothing was written there.
4. End with one question: "Anything to change, or shall I leave it here?"

## Representative output

These come from testing on a made-up demo company and CRM. The accounts, people and notes are invented; the shape
is what a real run shows.

### Lane split for a 10-account sample (Phase 2)

| Account | Fit | Warmth | Lane | Play | Reason |
|---|---|---|---|---|---|
| Falconwell | 95 / 100, tier A | lost, revisit date passed | P2 Run a play | lost proposal | Lost in December on budget timing; the June date they gave has passed |
| Sundial | 90 / 100, tier A | stalled deal | P2 Run a play | stalled deal | Open deal 41 days past its close date |
| Tideward | 71 / 100, tier B | champion moved | P3 Nurture | none | A past champion joined, but tier B needs a fresh signal too |
| Orrin Labs | not scored | engaged | P4 Enrich first | none | Headquarters unknown, so fit cannot be scored yet |
| Kestrel Foods | none | lost proposal | P5 Not a fit | none | Sells to consumers, which the ICP excludes |

10 accounts in the pilot · 10 scored · 2 in P2 · estimate up to 1.0 data credit, spent 0.1.

### Email drafts for one account (Phase 4)

**Falconwell · lost proposal · to the CEO, the person the loss note names · Ready for sequence**

Source, the closed lost note: "Board wants profitability first ... Ask me again after June. ... liked the
three-week setup and working inside Salesforce. Next step: revisit in June 2026."

Email 1, subject "falconwell abm program" (61 words):

> Back in December, Falconwell put the ABM program on hold while the board focused on getting profitable. That made
> sense, and we left it there.
>
> We're past the June you mentioned. Assuming client concentration still worries you, I'd show what the plan looks
> like now, built so pipeline doesn't lean on a few clients.
>
> Is profitability where the board wanted it?

Email 2, day 3, same thread (42 words):

> You liked that the setup took three weeks and that we would work inside Salesforce. That can start small: one
> channel, working the accounts already in your CRM, on the tools you already run.
>
> Would 15 minutes, no commitment, fit this quarter?

**Lanternwick · lost proposal · Needs review:** email 1 used a stock phrase the copy check bans, so it stays out of
the sequence until a person rewrites it.

### Build summary (Final)

| What | Count | State |
|---|---|---|
| Engine fields | 26 | created, prefixed |
| Segments | 20 | created, prefixed |
| Workflows | 6 | drafts, not published |
| Sequences | 4 | drafts, no mailbox, not launched |
| Email drafts | 6 accounts | 5 Ready, 1 Needs review |
| Credits | 1.9 data credits, 6 actions | estimate was up to 3.0 |
| CRM | 0 changes | read only |

## What this skill does not claim

- It was tested in one Clay demo workspace with a made-up HubSpot: four QA rounds and a smoke test, on 6 to 10
  accounts. It has not been run on another company's real CRM.
- The Salesforce and other-CRM paths are tested offline only (synthetic records, the copy check, the workflow
  wiring). They have not been run in a Clay workspace with Salesforce. Untested there: where Audiences keeps the
  Salesforce Account id in `Sync status` (without it, no notes are read), the exact shape the SOQL lookup returns,
  and how the Salesforce connection shows in the CLI.
- Salesforce notes are the account's tasks and events (logged calls, emails, meetings) plus the chosen opportunity's
  description and next step. Enhanced Notes, classic Notes and activities Salesforce has archived (closed and older
  than a year, by default) are not read.
- Four of the six plays were tested end to end (lost proposal, stalled deal, champion moved, engaged). The new sales
  leader and pre-hire plays, which need Clay signals, were never built or run in testing.
- The P1 Slack alert was built as a draft and never run. No workflow was ever published in testing.
- Undo was tested only as far as listing what it would delete. The deletes themselves were never run.
- Email quality varies by account. In testing, 5 of 6 drafts were Ready and one was close to the gold example; the
  rest read fine to so-so. Every draft needs a person to read it before anything sends.
- The right contact was chosen on 6 of 6 test accounts. That is a small sample, not a measured rate.
- The credit figures (about 0.2, up to 0.5 per account for a play; about 0 per account for scoring) come from the
  demo workspace. The real cost depends on the user's notes and Clay's prices, which is why the skill quotes Clay's
  own estimate before every run.
- The Clay actions the workflows call (HubSpot lookup, Salesforce SOQL lookup, Audiences lookup and update, Slack
  message) were not checked against Clay's current action catalogue when this package was made.
- The tier cut-offs, scoring points, the 30-day signal fade, the 14-day cooldown and the 30% Needs review stop are
  the author's choices, not calibrated on anyone's CRM.
- It does not find new accounts, contacts or email addresses, and it makes no claim about reply or meeting rates.

## What good looks like

A good run ends every phase with "SELF-CHECK CLEAN", and everything it made is listed in the state file with the
user's prefix. Every account in scope sits in exactly one lane with a one-line reason a person can check (the gate it
failed, the warmth it has, the signal it got), and the lane in Clay matches the local recompute. Each P2 account has
two drafts whose "why now" names a dated note or a record field, the chosen contact is the person on the deal or the
one the notes name, Needs review stays under 30% with a plain reason each, real spend is at or under the estimate,
and the CRM is unchanged.

A thin run looks different, and the signs are easy to spot: most accounts land in P4 or P5 because fields were not
mapped or the ICP lines match no industry; the warm segments are near empty because lost reasons or close dates are
missing; drafts fall back to the deal record because the notes lookup returned nothing; or `scripts/check_batch.py`
stops a batch over 30% Needs review. Each of these points to its fix in `references/edge-cases.md` or
`references/troubleshooting.md`. A run that merely finished has lanes with no reasons, drafts with no source, or a
spend nobody compared with the estimate.
