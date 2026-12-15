---
name: rank-accounts-by-buying-signals
description: |
  Rank a list of accounts by what they are doing right now, from nothing but company domains, using
  PredictLeads job openings and news events in Clay — how much they are hiring, how much in the roles
  you care about (job departments or title keywords), and dated growth, leadership-change and risk news —
  into four tiers, with every score broken into visible, editable parts and up to three dated, sourced
  "why now" lines per account. It builds one small Clay workflow once and runs your whole list through
  it. Use whenever someone asks: which of these accounts should we work first, prioritise my account
  list by buying signals, score these domains on intent, who on my list is growing or hiring, rank my
  target accounts for outbound this month, or which of my accounts have trigger events. Do NOT use it to
  build a list from scratch, to score fit on firmographics such as industry or headcount, to brief one
  account in depth, to find contacts or emails, or to watch accounts for new events over time. A tier
  never ships without its parts and its evidence; an account with no signals is listed as such, never
  ranked.
category: score-and-qualify
personas: [sales-development, revops]
mechanism: workflow
touches: writes-own-output
keywords: [lead-scoring, csv]
---

# PredictLeads account ranker (judge hiring against company size, date news by when it happened)

The insight: **a company domain is enough to qualify an account on what it is doing right now** —
hiring, and announcing growth, new leaders or trouble — because PredictLeads turns those into
structured, categorised, dated records. Two things decide whether the ranking can be trusted. **Hiring
only means something against the company's size**, so the cutoffs below come from how many jobs
companies of each size actually post. And **news has to be dated by when it happened**: the news filter
selects by when an event was first seen, and an event first seen last week can describe something that
happened years earlier. Ranked on those, an account climbs on a hire from four years ago.

## Declared inputs

**Nothing here ships with a value.** Each input is the installer's. Where a default is proposed it is
named below, and using it means saying so in the output.

| Input | What the installer supplies | If it is missing |
|---|---|---|
| **The accounts** | a CSV or list with one company domain per row; an optional employee-count or LinkedIn size-band column | no default — there is nothing to rank |
| **Window** | how far back counts as "now", in days | propose 90 and say so; it is a convention, not a finding |
| **Roles you care about** | job departments (any of the 27 values in `references/predictleads-in-clay.md`) and/or job-title keywords, such as "Drug Product, CMC, Formulation" — list the spellings you expect, such as "Fill Finish" and "Fill/Finish" | the workflow is built without the role step and the weights renormalise over the rest |
| **Which PredictLeads account** | Clay's managed account (billed in Clay credits), or your own PredictLeads account if one is connected in Clay (billed to your PredictLeads plan) | ask; never choose for them |
| **Weights and tier cuts** | changes to the proposed table in Step 5 | use the proposed table and say so in the output |
| **Where to save the ranking** | a file path for the CSV | return the ranking in the conversation only |
| **Spend ceiling** | credits and action runs you are willing to spend on this run | show the cost in Step 2 and ask before any run |

**If an answer sheet is present beside this skill, load it and ask only for what it does not cover.** A
partial sheet is normal; a missing value is asked for on its own rather than restarting. **Say which
values came from the sheet** before using them. **If there is no sheet, say nothing about sheets.** At
the end, offer to save the window, roles, PredictLeads account choice, weights and cuts so a
teammate is not asked again — and say that the file is not part of the skill, holds only these
settings, and never holds a password or API key.

## What this skill touches

- **Reads** — your list of domains and the settings you give it, plus PredictLeads job openings and
  news events in Clay for each account.
- **Writes** — only its own output: a Clay workflow of its own, "PredictLeads account ranker", built
  once and reused on later runs, and registered once as a routine so it can take a list (Clay has no
  command to remove a routine); and the ranking, in the conversation and, if you name a path, as a new
  CSV file. It never changes a workflow, file or record it did not create.
- **Never** — writes to a CRM, contacts anyone, runs the workflow before you approve the cost, or ranks
  an account on an event dated outside the window.
- **Halts** — Step 2 write-approval, Step 2 spend-approval, Step 4 sample-review

## Step 0 — Check that Clay is ready (a gate, not a repair)

This skill reads PredictLeads data through a Clay workflow it builds once, and writes only that
workflow and its own ranking. It creates nothing and spends nothing until you approve both in Step 2.

1. Run `clay whoami; echo "exit_code=$?"`. Exit `0` with a workspace: continue, and say which workspace
   the run uses. Exit `3`: the CLI is signed out — tell the user to run `clay login` (or
   `clay login --device` on a remote machine) and stop. A missing `clay` command: name it, point to
   Clay's CLI setup, and stop. Do not try to install or repair anything.
2. Run `clay --version`. This skill was built against **1.23.0**; below that, the workflow commands it
   uses may be missing — say so, name `clay update` as the fix, and stop.
3. Run `clay workflows actions list` (its output is large: filter it by package id) and confirm both
   actions are listed without `"enabled": false`:
   - job openings — `aa68bb13-b114-404a-a5cf-f920e72fbc90` `predict-leads-get-job-openings-for-company-v3`
   - news events — `aa68bb13-b114-404a-a5cf-f920e72fbc90` `predict-leads-get-events-for-company-v3`

   If either is missing, stop and name it.

## Step 1 — Clean the list

Reduce every row to a bare domain: drop the scheme, `www.`, any path or query, and lowercase it; for an
email address, take the part after `@`. Drop rows with no domain or a free-mail domain (gmail.com,
outlook.com and the like), and dedupe, keeping the first size given for a domain. Read the size column if
there is one and map it to the bands in Step 5; a row without a size is scored on the all-companies
cutoffs and says so. Report: rows in, rows dropped and why, unique domains to score.

## Step 2 — Price it and ask once

Run `clay workflows list` and look for a workflow named **exactly** "PredictLeads account ranker" (not
one whose name merely contains it). If it exists, check its routine with
`clay routines get workflow:<workflowId>` — `not_found` means it is not registered yet. Do not rely on
`clay routines list`: it pages 20 at a time.

**Price one account.** If the workflow exists, run `clay workflows estimate-credits <workflowId>`.
If it does not, add up the catalogue's `creditCost` for the steps it will have — the job step, the
role step if roles were named, and the news step — or 0 for each when the installer's own PredictLeads
account will be used; each of those steps also uses one action run. Multiply both by the unique domains
from Step 1 and check each against its own balance in `clay credits balance`.

**Then one question that covers everything this run will do:** *"I'll create a workflow called
'PredictLeads account ranker' in your workspace and register it as a routine (Clay can't remove a
routine afterwards). Scoring 240 accounts will cost about 360 credits and 720 action runs; you have
2,000 credits and 5,000 action runs. I'll do the first 3 and show you before going on. OK?"* Leave out
the parts that already exist. If either total is above the balance or the spend ceiling, offer to
score the first N accounts that fit. Nothing is created or run before the yes.

## Step 3 — Build the workflow once, or reuse it

- **Found**: read it with `clay workflows graph get <workflowId> --mode full`. If its role step
  does not match the roles named for this run, update it as `references/workflow-build.md` §5
  describes. If `clay workflows get <workflowId>` does not show `onNodeFailure: continue_empty`, set it
  as §1 describes. Then `clay workflows graph validate <workflowId>`; if it is not valid, report what it
  says and stop.
- **Not found**: build it exactly as `references/workflow-build.md` describes — the failure setting, the
  manual trigger, the job step, the role step only if roles were named, the news step, and the code step
  whose program is
  `scripts/compact_signals.py` — validate it, give the user its `url`, and mark it as §6 describes.
  Register the routine if it does not exist yet.

**Check which PredictLeads account each step is on**, found or built: in `graph get --mode full`, every
PredictLeads step shows its `appAccountName`. It must match what the user chose. Clay puts a new step on
the workspace's own PredictLeads connection when it has one, so a user who chose Clay's managed account
needs `"appAccountId": null` sent on each step (§2). If the user chose their own account and the steps
show Clay's managed connection, the workspace has no account of its own connected: say so, and re-quote
on Clay's prices before running.

Run `clay workflows estimate-credits <workflowId>`. If one account now costs more than Step 2 quoted,
stop and ask again with the new number.

**Never call the PredictLeads actions one by one with `clay workflows actions test` for a list.** That
path is for testing a single call and Clay stops it after 25 calls a day per workspace (measured
2026-11-11); at three calls per account it scores about eight accounts.

## Step 4 — Run three accounts, show them, then the rest

Start each run with `clay routines runs start workflow:<workflowId> --input items.json`, where every
item is one account:

```json
{"items": [{"id": "acme.com", "inputs": {"domain": "acme.com", "window_days": 90, "window_start": "2026-08-28"}}]}
```

`window_start` is today minus the window, as `YYYY-MM-DD`. One run takes at most 100 items.

- A start may answer `approval_required` (exit 1, the details on stderr), and each start is held
  separately. The yes from Step 2 covers it: approve that one request with `clay approvals approve <id>`
  — never `--always-allow` or the standing rule the approval offers, unless the user asks for one.
  Approving starts the run, so do not run `start` again; the run id is in the approval's
  `result.body.routine_run_id`. If the approval shows a cost well above Step 2's, stop and ask again.
- Wait with `clay routines runs get <runId> --wait 300 --limit 100`, and treat the run as done only when
  `status` is `complete`. Each item's `result` is the code step's output — `domain`, `jobs_total`,
  `jobs_status`, `dept_total`, `dept_status`, `dept_more`, `dept_titles`, `news_total`,
  `news_returned`, `news_status`, `events` — plus Clay's own `executedAt`, `capturedStdout` and
  `structuredOutputs`, which the scoring ignores. If an item ever lacks those fields, get them with
  `clay workflows runs export start <workflowId> --created-after <run start time> --node <code step nodeId>
  --wait 600 --output runs.csv`.
- A failed item is listed as "not scored", with its error; never retry in a loop.
- **The actual charge** is on each workflow run, not on the routine result: `clay workflows runs list
  <workflowId>` lists the runs, and `clay workflows runs get <workflowRunId>` gives `dataCreditsUsed` and
  `actionCreditsUsed`. Sum them for the runs this skill started. Do not use the change in
  `clay credits balance`: other work in the workspace moves it too.

Run the first three accounts and show their rows with every part visible, including the matched role
titles (`dept_titles`) so the user can see whether the keywords catch the roles they meant. This is the
moment to correct the roles, the window or the weights — a change to roles or the window changes what
the workflow fetches, so re-run those three. Then run the rest in batches of up to 100.

## Step 5 — Score each account

Read `jobs_status`, `dept_status` and `news_status` first: `ok` and `no_data` are real answers (a
`no_data` count is 0); `error` means that part was not observed — say so in the row; `not_requested`
means no roles were named. If `news_status` is `error`, or no part is left to score, list the account as
not scored, with the reason.

**News, before any counting.** For each event in `events`:

1. **Date it** by `effective_date`, else `found_at`. Drop it if that date is before the window start —
   the filter picked it by its first-seen date. If the date is **after today**, the event is an
   announced plan ("will launch in 2027"): date it by `found_at` instead, keep it only if that is inside
   the window, label it "planned", and count it like any other event in its group.
2. **Decide the account's side — the one judgment step.** Judge from the headline and summary, and from
   the source URL where it shows who published the item. Quote the headline judged from. A headline that
   does not name the account is dropped. Otherwise, by category:

   | Category | The account counts when it is… | When it is the other side |
   |---|---|---|
   | `partners_with`, `ends_partnership_with` | either party | — |
   | `hires`, `promotes`, `leaves`, `retires` | the employer ("Jane Doe leaves <account>" counts) | drop |
   | `acquires` | the buyer | "was acquired" — count it as a risk event |
   | `files_suit_against` | the one suing | "was sued" — count it as a risk event |
   | every other category | the one doing it, judged by meaning rather than word order ("X selects <account>" is the account signing a client) | drop |

3. **Merge repeats**: same category, same event date, and the same other party as named in the
   headline → one event.
4. **Group** what remains:
   - growth — `receives_financing`, `expands_offices_to`, `expands_offices_in`, `expands_facilities`,
     `opens_new_location`, `increases_headcount_by`, `launches`, `signs_new_client`, `partners_with`,
     `acquires`, `goes_public`
   - leadership — `hires`, `promotes`, `leaves`, `retires`
   - risk — `decreases_headcount_by`, `closes_offices`, `declares_bankruptcy`, `loses_client`,
     `files_suit_against`, `has_issues_with`, `ends_partnership_with`

   **A law firm's investor alert is not a risk event.** PredictLeads may phrase it as "<account> faces
   an investigation"; when the source is a law firm "investigating claims on behalf of investors", it is
   a solicitation, not a finding. Show it as context.

   **A lost client counts as risk only when it mattered to the account.** Each event carries
   `company1_importance` and `company2_importance` (`high`, `medium` or `low`): how much the event
   matters to each company, from that company's side. For `loses_client`, company 1 is the company that
   lost the client, and its rating rises with the lost client's size relative to it. Count the event as
   risk only when `company1_importance` is `high` or `medium`. With `low` or no rating, keep it as context
   and show it in the evidence as "lost a small client", outside the score.

If `news_total` is above `news_returned`, the account had more events than one page holds; say so in
its row.

**The parts.** Each part gets a value from 0 to 1:

| Part | Weight | Value |
|---|---|---|
| Hiring | 25 | 0 with no active jobs; otherwise by the hiring cutoffs below: 0.25 below the median, 0.5 from the median, 0.75 from the 75th percentile, 1.0 from the 90th |
| Role hiring | 25 | 0 with none; 0.5 for 1–2 jobs; 1.0 for 3 or more. With title keywords the count stops at 25: show "25+" when `dept_more` is true |
| Growth news | 35 | 0 with none; 0.5 for 1; 0.75 for 2; 1.0 for 3 or more |
| Leadership change | 15 | 0 with none; 1.0 for 1 or more |

Hiring and news carry equal weight, 50 each, so a company that is announcing growth but not hiring
much can still rank high.

`score = 100 × Σ(weight × value) / Σ(weights in use) − 15 × min(risk events, 2)`, floored at 0 and
rounded half up to one decimal (93.75 → 93.8). A part that was not requested or came back `error` leaves
both sums.

**Hiring cutoffs** — active jobs posted in the window, among companies with at least one, measured
across PredictLeads over a 90-day window (`references/hiring-and-news-cutoffs.md`). With a different
window they are not rescaled; say so in the output.

| Size band (employees) | 0.5 from (median) | 0.75 from (75th pct) | 1.0 from (90th pct) |
|---|---|---|---|
| 1 | 2 | 5 | 16 |
| 2–10 | 1 | 3 | 9 |
| 11–50 | 2 | 3 | 7 |
| 51–200 | 2 | 5 | 10 |
| 201–500 | 4 | 10 | 20 |
| 501–1,000 | 8 | 18 | 38 |
| 1,001–5,000 | 14 | 39 | 83 |
| 5,001–10,000 | 30 | 85 | 185 |
| 10,001+ | 54 | 190 | 454 |
| size not given (all-companies cutoffs) | 3 | 7 | 22 |

A row with an exact employee count goes in the band that contains it; a row with no size uses the last
line and says so in its first "why now" line.

**Tiers**: **Act now** 60 and above · **Warm** 35–59.9 · **Watch** 15–34.9 · **Not now** below 15.
An account where both `jobs_status` and `news_status` are `no_data` is not ranked: it goes in **No
signals found**, because a quiet company and a company PredictLeads does not cover look the same here.

**Caveats come first.** An account with a risk event shows it in its "why now" lines; the penalty is
already in its score. An account that was acquired in the window says so in its first line.

## Step 6 — Deliver

Sort by score, highest first, within the tiers; break ties by the number of kept growth events, then
by role jobs. Active industries often max out the growth part, and the tie-break keeps the order
meaningful. For each account: the size band used, the tier, the score, every part with its raw count,
and up to three "why now" lines — each one a kept event with its date and source URL, or a hiring fact
(the count, the window, and up to three matched role titles, citing PredictLeads job openings). Under the
table, state the weights and cuts used. Then the run summary. If a path was named, write the same table
as a new CSV there (never overwrite an existing file; add a date to the name instead).

## Representative output

### Ranked accounts

| Rank | Account | Size | Tier | Score | Parts: hiring · role · growth · leadership · risk | Why now |
|---|---|---|---|---|---|---|
| 1 | northwind.example | 1,001–5,000 | Act now | 93.8 | 0.75 (64) · 1.0 (18) · 1.0 (3) · 1.0 (1) · 0 | 2026-10-14 raises Series B (source) · 2026-09-20 hires VP Sales (source) · 18 roles matching yours, such as "Senior CMC Scientist" |
| 2 | contoso.example | 501–1,000 | Warm | 48.8 | 0.75 (21) · 0.5 (2) · 0.5 (1) · 0 · 0 | 2026-09-02 opens London office (source) · 21 active jobs in 90 days |
| 3 | fabrikam.example | 201–500 | Watch | 23.8 | 0.25 (2) · 0 (0) · 0.5 (1) · 0 · 0 | 2026-08-28 launches new product line (source) |

Weights: hiring 25 · role 25 · growth 35 · leadership 15; −15 per risk event, at most 2. Tiers: Act now
60+ · Warm 35–59.9 · Watch 15–34.9 · Not now below 15.

### Run summary

| Item | Value |
|---|---|
| Accounts in / scored | 250 / 240 (6 free-mail, 4 duplicates) |
| By tier | Act now 31 · Warm 58 · Watch 74 · Not now 49 |
| No signals found / not scored | 28 / 0 |
| News events dropped | 312 dated before the window · 97 not naming the account |
| Workflow | reused "PredictLeads account ranker" |
| Cost | 360 credits and 720 action runs estimated · 360 credits and 720 action runs charged |

## What this skill does not claim

- The idea and the shape of the score came from an interview with the skill's author, not from a table
  that already ran; nothing has checked that higher-ranked accounts convert better.
- The hiring and news cutoffs were measured on PredictLeads data for one 90-day window
  (2026-08-08 to 2026-11-06); they move with the window and over time.
- The equal weight on hiring and news is the author's choice. The exact weights, the role and news
  value steps, the risk penalty and the tier cuts are proposals nobody established; they are meant to
  be changed.
- Using the 90th percentile as "full marks" for hiring is a choice, not a finding.
- Deciding whether the account is the one acting in a news event is a judgment, and it can be wrong;
  the evidence quotes the headline so a reader can check.
- Several title keywords match jobs with any of them (measured); whether several departments behave
  the same way was not tested. A keyword can miss a role spelled another way; the matched titles are
  shown so a reader can tell.
- The workflow was tested on 2026-11-26: on 18 companies across payments, data centers and biotech —
  with the sales department, with title keywords, and with no roles — and then built from scratch and
  run by an agent following only these files. Each routine returned the code step's output directly and
  charged what its estimate said. That is a test of the mechanics, not of whether the order predicts
  buying.
- During that testing the PredictLeads job-openings call sometimes timed out for large companies, and
  the account was then not scored; the same accounts worked when run again an hour later.
- Only lost clients rated `high` or `medium` for the account count as risk; this was decided after a
  small therapy practice, rated `low`, cost a large company 15 points in testing. The other risk types
  still count at full weight whatever their size.
- Credit totals are estimates until runs report their own charge.

## What good looks like

- Anyone can answer "why is this account Act now?" from its row: the parts, the counts, the dated lines.
- Re-tuning is editing a weight or a cut, not rebuilding.
- The second run reuses the workflow; nothing is rebuilt that already exists.
- "No signals found" and "not scored" are counted, never hidden in the bottom tier.
- The common failure is ranking on raw news volume — a large company tops every list on press
  coverage, and a years-old hire reads as this week's trigger.

## Rules

- MUST date every news event by its own event date and drop it when that date is before the window.
- MUST count only events where the account is the one acting, and quote the headline judged from.
- MUST show every part, its raw count and the weights with the ranking; NEVER deliver a bare tier.
- MUST state both costs and get a yes before the first run, and report the actual charge after.
- MUST check that every PredictLeads step is on the account the user chose before running.
- MUST run lists through the workflow; NEVER loop single-action test calls over a list.
- NEVER rank an account with no data from both calls; list it under "No signals found".
- NEVER change or delete a workflow, file or record the skill did not create, and NEVER write to a CRM.

## Worked example

Ask: "Rank these 250 domains for Q1 outbound — we sell to sales teams." Step 1: 240 unique domains
(6 free-mail, 4 duplicates); 180 rows carry a LinkedIn size band. Roles: the sales department. Step 2: no
ranker workflow yet; catalogue prices give 1.5 credits and 3 action runs per account on Clay's managed
account, so one question covers creating and registering it plus 360 credits and 720 action runs;
approved. Step 3: built with a sales role step, each step confirmed on Clay's managed account,
validated; its estimate matches. Step 4: Clay holds each run for approval and the user's yes approves
it; the first three show a 200-person company at hiring 1.0 off 21 jobs and a 10,000-person company at
0.25 off the same 21 — the size cutoffs doing their job — then three runs of up to 100 accounts finish
the list. Step 5 drops 312 news events dated before the window and 97 not naming the account.
Delivered: 31 Act now, 58 Warm, 74 Watch, 49 Not now, 28 No signals found; 360 credits and 720 action
runs charged.
