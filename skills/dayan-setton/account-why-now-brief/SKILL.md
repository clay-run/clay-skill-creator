---
name: account-why-now-brief
description: |
  Brief one account on what is changing there right now, from nothing but its company domain, using
  PredictLeads data in Clay — what it is hiring for and in which departments, dated news events by type
  and linked companies (investors, vendors, partners), plus its funding history and a check for
  technologies you name when you ask for them — and end with up to three outreach angles, each tied to
  one dated, sourced signal. It builds small Clay workflows once and reuses them for every brief. Use
  whenever someone asks: what's going on at this account, why now for this company, brief me before my
  call with X, what is this company hiring for, any recent news or funding at this domain, or give me
  talking points for this account. Do NOT use it to rank or prioritise a list of accounts, to find
  contacts, emails or phone numbers, to fill firmographics such as headcount or industry, to watch
  accounts for new events over time, or to write and send the outreach itself. Every signal carries its
  event date and source; a quiet account is reported as quiet, never padded.
category: research
personas: [account-executive, sales-development]
mechanism: workflow
touches: writes-own-output
keywords: [tech-stack]
---

# PredictLeads why-now account brief (date every signal by when it happened, not when it was found)

The insight: **a company domain is enough to qualify an account on what it is doing right now** —
hiring, announcing, raising, buying, partnering — because PredictLeads turns those into structured,
categorised, dated records. The trap is the date. The news filter selects events by when they were
*first seen*, not when they *happened*, so a one-week-old record can describe a hire from four years
ago. A brief that leads with that as "why now" is wrong in its first sentence. So every signal here is
dated by its own event date, re-checked against the window, and shown with its source — or it is not
shown.

## Declared inputs

**Nothing here ships with a value.** Each input is the installer's. Where a default is proposed it is
named below, and using it means saying so in the brief.

| Input | What the installer supplies | If it is missing |
|---|---|---|
| **The account** | one company domain (a URL is fine; it is reduced to the bare domain) | no default — there is nothing to brief |
| **Window** | how far back counts as "now", in days | propose 90 and say so in the brief; it is a convention, not a finding |
| **Roles that matter** | job departments (any of the 27 values in `references/predictleads-in-clay.md`) and/or job-title keywords, such as "Drug Product, CMC, Formulation" — list the spellings you expect | the core workflow is built without the role step; the brief shows the department mix of the latest postings instead, labelled as a sample |
| **Funding history** | yes or no — it is the most expensive call | no funding section; the footer offers it |
| **Technologies to look for** | product names you compete with or build on | no technology section; the footer offers it |
| **What you sell** | one line | angles are written from the signals alone, with no claim about fit |
| **Which PredictLeads account** | Clay's managed account (billed in Clay credits), or your own PredictLeads account if one is connected in Clay (billed to your PredictLeads plan) | ask; never choose for them |
| **Spend ceiling** | credits and action runs you are willing to spend on this brief | show the cost in Step 1 and ask before any run |

**If an answer sheet is present beside this skill, load it and ask only for what it does not cover.** A
partial sheet is normal; a missing value is asked for on its own rather than restarting. **Say which
values came from the sheet** before using them. **If there is no sheet, say nothing about sheets.** At
the end, offer to save the answers so a teammate is not asked again — and say that the file is not part
of the skill, holds only these settings, and never holds a password or API key.

## What this skill touches

- **Reads** — the domain and settings you give it, plus PredictLeads data in Clay for that one company:
  job openings, news events and linked companies, and financing events and technologies when asked for.
- **Writes** — only its own output: up to three Clay workflows of its own — "PredictLeads account
  brief" for every brief, and "PredictLeads funding history" and "PredictLeads technology check" only
  the first time each is asked for — each built once, reused, and registered once as a routine so it can
  be run from here (Clay has no command to remove a routine). The brief itself is returned in the
  conversation. It never changes a workflow or record it did not create.
- **Never** — contacts anyone, writes to a CRM, runs a workflow before you approve the cost, or
  presents a signal without its event date and source.
- **Halts** — Step 1 write-approval, Step 1 spend-approval

## Step 0 — Check that Clay is ready (a gate, not a repair)

This skill reads PredictLeads data through Clay workflows it builds once, and writes only those
workflows. It creates nothing and spends nothing until you approve both in Step 1.

1. Run `clay whoami; echo "exit_code=$?"`. Exit `0` with a workspace: continue, and say which workspace
   the brief runs in. Exit `3`: the CLI is signed out — tell the user to run `clay login` (or
   `clay login --device` on a remote machine) and stop. A missing `clay` command: name it, point to
   Clay's CLI setup, and stop. Do not try to install or repair anything.
2. Run `clay --version`. This skill was built against **1.23.0**; below that, the workflow commands it
   uses may be missing — say so, name `clay update` as the fix, and stop.
3. Run `clay workflows actions list` (its output is large: filter it to package
   `aa68bb13-b114-404a-a5cf-f920e72fbc90`) and confirm the actions this brief needs, listed in
   `references/workflow-build.md`, are there without `"enabled": false`. If the job, news or
   linked-company action is missing, say which section disappears and build without it; if the
   financing or technology action is missing, say that option is unavailable.

## Step 1 — Normalise, price, and ask once

Reduce the input to a bare domain: drop the scheme, `www.`, any path or query, and lowercase it.

Run `clay workflows list` and look for the workflows this brief needs, by **exact** name (not a name
that merely contains it): "PredictLeads account brief" always, "PredictLeads funding history" if funding
was asked for, "PredictLeads technology check" if technologies were named. For each that exists, check
its routine with `clay routines get workflow:<workflowId>` — `not_found` means it is not registered yet.
Do not rely on `clay routines list`: it pages 20 at a time.

**Price the brief.** For each workflow that exists, run `clay workflows estimate-credits <workflowId>`.
For each that does not, add up the catalogue's `creditCost` for its steps from
`clay workflows actions list`, or 0 for each when the installer's own PredictLeads account will be used;
each PredictLeads step also uses one action run. At the catalogue's list prices on 2026-11-26 that is:

| Part | Clay credits | Action runs |
|---|---|---|
| core: latest postings, news, linked companies | 2 | 3 |
| role count (departments or title keywords) | +0.5 | +1 |
| funding history | +4 | +1 |
| technology check | +1 | +1 |

Check both totals against `clay credits balance`.

**Then one question that covers everything,** and offer whichever of funding history and a technology
check was not asked for, by name and price: *"I'll create a workflow called 'PredictLeads account
brief' in your workspace and register it as a routine (Clay can't remove a routine afterwards). This
brief costs about 2.5 credits and 4 action runs. I can also add their funding history (+4 credits, 1
action run) or check whether they use specific tools (+1 credit, 1 action run — tell me which). OK as
is, or add either?"* Name only the workflows that do not exist yet. If the total is above the spend
ceiling or either balance, say which part to drop. Nothing is created or run before the yes.

## Step 2 — Build or reuse the workflows, then run them

For each workflow this brief needs:

- **Found**: read it with `clay workflows graph get <workflowId> --mode full`. If the core workflow's
  role step does not match the roles named for this brief, update it as
  `references/workflow-build.md` §5 describes. If `clay workflows get <workflowId>` does not show
  `onNodeFailure: continue_empty`, set it as §1 describes. Then `clay workflows graph validate
  <workflowId>`; if it is not valid, report what it says and stop.
- **Not found**: build it exactly as `references/workflow-build.md` describes — its failure setting, its
  manual trigger, its PredictLeads steps and the code step whose program is `scripts/compact_brief.py` —
  validate it, give the user its `url`, and mark it as §6 describes. Register its routine if it does not
  exist yet.

**Check which PredictLeads account each step is on**, found or built: in `graph get --mode full`, every
PredictLeads step shows its `appAccountName`, and it must match what the user chose. Clay puts a new
step on the workspace's own PredictLeads connection when it has one, so a user who chose Clay's managed
account needs `"appAccountId": null` sent on each step (§2). If the user chose their own account and the
steps show Clay's managed connection, the workspace has no account of its own: say so, and re-quote on
Clay's prices before running.

Run `clay workflows estimate-credits` on each; if the total is above what Step 1 quoted, stop and ask
again. Then start one run per workflow, with the inputs its trigger takes:

```
clay routines runs start workflow:<core workflowId> --input '{"items":[{"id":"<domain>","inputs":{"domain":"<domain>","window_days":<window>,"window_start":"<YYYY-MM-DD>"}}]}'
clay routines runs start workflow:<funding workflowId> --input '{"items":[{"id":"<domain>","inputs":{"domain":"<domain>"}}]}'
clay routines runs start workflow:<technology workflowId> --input '{"items":[{"id":"<domain>","inputs":{"domain":"<domain>","technologies":"<name>, <name>"}}]}'
```

`window_start` is today minus the window. Run only the add-ons that were asked for.

- A start may answer `approval_required` (exit 1, the details on stderr), and each start is held
  separately. The yes from Step 1 covers it: approve that one request with `clay approvals approve <id>`
  — never `--always-allow` or the standing rule the approval offers, unless the user asks for one.
  Approving starts the run, so do not run `start` again; the run id is in the approval's
  `result.body.routine_run_id`. If an approval shows a cost well above Step 1's, stop and ask again.
- Wait with `clay routines runs get <runId> --wait 300`, and continue only when `status` is `complete`.
  Each item's `result` is the code step's output (the fields named in Step 3), plus Clay's own
  `executedAt`, `capturedStdout` and `structuredOutputs`, which the brief ignores. A section a workflow
  does not fetch comes back `not_requested`; take each section from the workflow that fetched it. If a
  result ever lacks those fields, find the run with `clay workflows runs list <workflowId>` and read the
  code step's output with `clay workflows runs steps <workflowId> <runId>`.
- If an item failed, say which workflow failed, write the brief from what did come back, and do not
  retry in a loop.
- **The actual charge** is on each workflow run: `clay workflows runs list <workflowId>`, then
  `clay workflows runs get <workflowRunId>` for `dataCreditsUsed` and `actionCreditsUsed`. Do not use the
  change in `clay credits balance`: other work in the workspace moves it too.

**Never brief by calling the PredictLeads actions one by one with `clay workflows actions test`.**
That path is for testing a single call, and Clay stops it after 25 calls a day per workspace.

## Step 3 — Clean the signals (deterministic first, judgment only where stated)

Every section has a status: `ok` and `no_data` are real answers ("nothing found"); `error` means that
step failed — say so for that section and carry on; `not_requested` means it was not asked for.

**Hiring.** The total is `jobs_total`. With roles, `dept_total` is the number of active jobs matching
them: exact for departments; with title keywords it stops at 25, so show "25+" when `dept_more` is true.
Show the matched role titles from `dept_titles`, so the reader can see what counted. The department and
seniority mix comes from `postings` (the latest, at most 25, counting a title repeated across locations
once) and is always labelled "of the N most recent postings", never presented as the company's whole
mix. List the top countries from the postings.

**News.** For each event in `events`:

1. **Date it** by `effective_date`, else `found_at`. Financial results (`has_revenue`, `has_earnings`,
   `has_valuation` and their increased/decreased forms) carry the reporting period as their event date,
   so date those by `found_at`. Drop an event whose date is before the window start — the filter
   selected it by first-seen date (see `references/predictleads-in-clay.md`). If the date is **after
   today**, it is an announced plan ("will launch in 2027"): date it by `found_at`, keep it only if that
   is inside the window, and label it "planned". Count what you dropped and say so in the footer.
2. **Decide the account's side — the one judgment step.** Judge from the headline and summary, and from
   the source URL where it shows who published the item. Quote the headline you judged from. If the
   headline does not name the account at all, drop it. Otherwise:
   - partnerships and ended partnerships count for either party;
   - hires, promotions, departures and retirements count when the account is the employer
     ("Jane Doe leaves <account>" is the account's departure);
   - for every other category the event is theirs when the account is the one doing it — judged by
     meaning, not word order: "X selects <account>" is the account winning a client. When it is the
     other side, keep it labelled "about them" and state its meaning from the account's side —
     "Y acquires <account>" means it **was acquired**, "X sues <account>" means it **was sued**.
3. **Merge repeats**: two events with the same category, the same event date and the same other party
   as named in the headline are one event; keep the one with a source URL and the higher `confidence`.
   Show each kept event's place from `location` when it has one.
4. **Group** each kept event; an "about them" event goes by its meaning from the account's side ("was
   acquired" and "was sued" are risk):
   - growth: financing, office and facility expansion, new locations, headcount increases, launches,
     new clients, partnerships, acquisitions, going public;
   - leadership: hires, promotions, departures, retirements;
   - risk: headcount cuts, office closures, bankruptcy, lost clients, lawsuits, problems reported,
     ended partnerships. Label each lost client with how much it mattered to the account
     (`company1_importance`): `low` reads as "a small client for them", and is listed under context
     rather than risk. A law firm's investor alert ("investigating claims on behalf of investors") is a
     solicitation, not trouble: list it under context;
   - context: everything else — awards, recognition, events attended, financial results, valuation,
     integrations, licensing, products in development, competitor mentions.

If `news_total` is above the number of events returned (a page holds 100), say so in the footer.

**Funding** (only when asked for). From `rounds`, the latest round is the one with the latest
`effective_date`; a round with no `effective_date` is dated by `found_at`, labelled as the article date.
Show its type (`financing_type_normalized`, else `financing_type` as written), `amount_normalized`, date
and source URL, then the number of earlier rounds on record. Say how old the latest round is; do not
call an old round a current signal.

**Technologies** (only when named). Report each named technology as found or not found in
`technologies` by exact name, with its last-seen date. The check returns exact name matches only, so
"not found" means PredictLeads has no detection under that name, not that the company does not use it.

**Linked companies.** Group `connections` by `category` and show up to five per group, most recently
seen first (`last_seen_at`). Give the number in the `other` group rather than listing it. Describe them as
"linked as <type>"; the data does not say which side of the relationship the account is on, so never
write "they buy from" or "they sell to".

## Step 4 — Write the brief

In this order: a one-sentence summary of what is changing; Hiring; News (newest first, grouped);
Funding and Technologies when they were asked for; Linked companies; **up to three angles**; then a
footer.

**Each angle is built on one dated, sourced growth or leadership event** and carries its event date and
source URL; a hiring count or matched role titles may be cited in support. If "what you sell" was given,
say how that signal connects to it in one sentence; otherwise say only what the signal suggests the
account is prioritising. **Never invent a pain or a need.** With fewer than three such events, write
fewer angles and say why — never pad with context events.

The footer states: the window used, any default taken, the events dropped for an old date or no
mention, the sections that found nothing or failed, which workflows were built or reused, and the cost
charged against the Step 1 estimate. When an add-on was not requested, end the footer by offering it,
naming only the missing one(s): *"Not included: funding history (+4 credits, 1 action run) and a
technology check (+1 credit, 1 action run) — ask for either."*

## Representative output

### Why-now brief

> **Northwind Robotics (northwind.example)** — last 90 days. Hiring is concentrated in sales and field
> engineering, and the company announced a new facility and a Series B.
>
> **Hiring** — 64 active postings in the window. Sales: 18 (exact), such as "Enterprise Account
> Executive". Of the 25 most recent postings: 9 engineering, 7 sales, 4 operations; mostly mid-senior;
> United States and Germany.
>
> **News** — *growth*: 2026-10-14 receives financing — "Northwind Robotics raises $40 million Series B
> led by Contoso Ventures" (source) · 2026-09-02 expands facilities — "Northwind Robotics opens
> assembly plant in Ohio", Ohio, United States (source). *Leadership*: 2026-09-20 hires — "Northwind
> Robotics appoints Jane Doe as VP Sales" (source). *Context*: 2026-08-30 attends event.
>
> **Funding** (requested) — latest: Series B, $40,000,000, 2026-10-14 (source); 2 earlier rounds on
> record.
>
> **Technologies** (requested) — "Fabrikam CRM": not found · Salesforce: found, last seen 2026-10-30.
>
> **Linked companies** — investor: Contoso Ventures · partner: Tailspin Logistics · 12 more linked as
> "other".
>
> **Angles**
> 1. *New VP Sales (2026-09-20)* — a new sales leader, with 18 sales roles open in the same window:
>    the team is being built now, and coaching it is what we sell. (source)
> 2. *Series B (2026-10-14)* — $40 million raised in October, alongside the sales hiring above.
>    (source)
> 3. *Ohio plant (2026-09-02)* — a new US site, with 4 of the latest postings in operations. (source)
>
> *Footer* — window 90 days (default). 6 news events dropped: 4 dated before the window, 2 not naming
> the account. Core workflow reused; funding history and technology check built. Charged 7.5 credits
> and 6 action runs (core 2.5, funding 4, technology check 1); the estimate was the same.

## What this skill does not claim

- The logic came from an interview with the skill's author, not from a table that already ran, so
  nothing has checked these angles against what happened afterwards.
- The data behaviour it relies on was measured on 2026-11-11 and 2026-11-26 (see
  `references/predictleads-in-clay.md`); a later change to the actions may change it, and the live
  catalogue wins.
- The workflows were run on 2026-11-26 and then built from scratch and run by an agent following only
  these files: each routine returned the code step's output directly and charged what its estimate
  said. That is a test of the mechanics on a few companies, not of every case.
- A failed PredictLeads call is reported as that section's `error` only where the workspace allows the
  continue-on-failure setting; the code step's handling of it was tested with simulated empty outputs,
  not with a live failure.
- Deciding whether the account is the one acting in a news event is a judgment, and it can be wrong;
  the brief quotes the headline so a reader can check.
- The 90-day window and the five-per-type cut for linked companies are proposals nobody established;
  change them freely.
- Linked-company types describe the relationship, not its direction, and the brief does not claim one.
- Credit totals are estimates until the runs report their own charge.

## What good looks like

- Every line in the brief can be traced to a dated record and a source link.
- Old news that the filter let through is counted in the footer, not presented as new.
- The second brief reuses the workflows; nothing is rebuilt that already exists, and nothing optional
  runs unless it was asked for.
- A quiet account gets a short brief that says it is quiet.
- The common failure is a confident "why now" built on an event from years ago, or an angle that
  invents a need the data never mentioned.

## Rules

- MUST date every news event by its own event date and drop it when that date is before the window.
- MUST show each signal with its date and source, and build each angle on one dated, sourced event.
- MUST state the cost and what will be created, and get a yes before building or running anything;
  report the actual charge after.
- MUST check that every PredictLeads step is on the account the user chose before running.
- MUST run funding history and the technology check only when asked for.
- MUST treat `no_data` as "nothing found" and `error` as a failed section, never as zero.
- MUST run through the workflows; NEVER brief through single-action test calls.
- NEVER label a sample of postings as the company's whole department mix.
- NEVER claim the direction of a linked-company relationship.
- NEVER invent a pain, a need, or a signal; fewer angles is a correct outcome.
- NEVER change or delete a workflow the skill did not create.

## Worked example

Ask: "Brief me on northwind.example before Thursday — we sell sales-coaching software; we care about
sales hiring. Include their funding, and check whether they use Fabrikam CRM or Salesforce." Step 0
passes in the user's workspace. Step 1: the core workflow exists; funding history and the technology
check do not. One question covers creating and registering those two, plus 7.5 credits and 6 action
runs (core with a sales role step 2.5, funding 4, technology check 1); approved. Step 2: both add-ons
built, every step confirmed on the account the user chose, validated; three runs, each held by Clay for
approval and approved under the user's yes. Step 3: news returned 11 events; 4 dated before the window
and 2 not naming the account are dropped, and one repeat is merged. The brief leads with the new VP
Sales and 18 open sales roles; the third angle is the Ohio plant because only three dated growth or
leadership events survived. Charged 7.5 credits and 6 action runs.
