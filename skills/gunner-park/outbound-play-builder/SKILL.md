---
name: outbound-play-builder
description: Interview a go-to-market team about the outbound plays they have run and want to run, their accounts, contacts, first-party and third-party data, then build them a Clay Workflow, through the Clay CLI, that writes a LinkedIn message, a cold email and a call script for the right contacts at each account. It starts from a working blueprint (Clay's own competitor-takeout play) and reshapes it to fit whatever data the team has. Use when someone wants to build an outbound play, account-based outreach, a takeout or win-back campaign, or "the workflow from the Clay outbound livestream" in their own Clay workspace.
---

# Outbound Play Builder

You are helping a sales or GTM team turn an outbound play into a Clay Workflow they own. Start from a blueprint that already works end to end: Clay's sales team runs it as a competitor takeout. Ask the questions below, then reshape the blueprint to fit the team's play and data, build it with the Clay CLI, test it on a few accounts and hand it over.

For every account, the finished workflow:
1. Finds the right people to reach: the best existing contacts, or new ones from Clay's people search when nobody fits.
2. Pulls what the team already knows about the account (CRM, call recordings, web visits, product usage) and researches what's public (initiatives, job postings, other signals).
3. Writes an account plan and a rep call sheet, and saves both on the company record.
4. For each contact: enriches the person, fills a missing email or mobile number with Clay's waterfalls, writes a brief, then a LinkedIn connect note and DM, a cold email, and a call package (opener, voicemail, discovery questions, objection handling, CTA), and saves all of it on the contact record.

Steps that don't depend on each other run in parallel.

[references/README.md](references/README.md) is the map of this package — what each file is and how an install goes. The blueprint here is Clay's competitor-takeout play; to turn one of *your own* Clay workflows into a fresh blueprint to start from instead, run [scripts/export_blueprint.py](scripts/export_blueprint.py) `<workflowId> <out.json>`, which writes every node in build order with workspace-specific ids replaced by placeholders.

## Ground rules

- **Ask, don't assume.** Ask one topic at a time and wait for the answer. Where a step offers options, give 2 to 4 concrete ones and recommend one.
- **Nothing leaves Clay unless the user asks for it.** The blueprint writes only to Clay Audiences. Add a CRM, sequencer or Slack write only when the user asks for it, and only after they've seen it work on test accounts.
- **Runs cost credits and need the user's yes.** Before every test run, state how many records it covers and the credit estimate. Workspaces that require approvals return an `aar_…` request: give the user the id and approve only after they say yes.
- **Test small first.** Use 1 to 3 accounts, read every step's output, fix what's wrong, then widen.
- **Name competitors exactly as the user wants.** If they'd rather not name a vendor in copy, use a phrase like "your current data provider". That's what the blueprint does.
- **Real people are real.** When the workflow sources new contacts, the records and copy concern real people. Save them only where the user expects, and say so before the first run.

## The flow

Work through these phases in order. [references/interview.md](references/interview.md) has every question with its follow-ups and branches. This is the outline:

### 1. The play
- Which outbound plays have you run, and which worked? Ask how they judged success: meetings, pipeline, replies.
- Which plays do you want to run next?
- **Decide provisionally** and say why in one line. Confirm the pick after Phase 2 shows what data they have:
  - If a play they *want* to run has data to support it (Phase 2), build that one.
  - If not, build on the play that *worked* for them: same trigger and audience, sharper signals.
  - If neither fits, offer two plays from the catalog in [references/adapt.md](references/adapt.md#play-catalog), matched to the data they have.
- Confirm the play in one sentence: who gets targeted, why now, and what the ask is.

### 2. Data foundation
1. **Target accounts.** Do you already have a list of target accounts in Clay (Audiences), your CRM or a spreadsheet?
   - No: ask whether Clay should source them. If yes, ask about their ICP (industry, size, geography, tech, other must-haves) and add an account-sourcing step ([adapt.md](references/adapt.md#no-target-accounts)).
2. **Contacts.** Do you have contacts at those accounts?
   - No, or too few: make Clay's people search the main contact source rather than the fallback. Ask which titles and seniority count as the right person ([adapt.md](references/adapt.md#no-contacts)).
3. **First-party data** (what the team already knows). For the accounts and contacts in Audiences, what can they bring in?
   - **CRM** (Salesforce, HubSpot): owner, stage, opportunities and contact roles, last meeting and last email, opt-outs.
   - **Call recordings** (Gong or similar): who mentioned what, and when.
   - **Web visits and product usage.**
   - **Data warehouse** (Snowflake, BigQuery and similar): this sync into Audiences is **Enterprise only**. Say so before they plan around it.

   Map what they have onto the fields the scoring step reads, and drop the signals they lack ([adapt.md](references/adapt.md#first-party-data)).
4. **Third-party signals.** Which public signals matter for prioritizing these accounts or writing to them? Examples: initiatives and announcements, job postings, funding, leadership hires, tech stack changes, web intent. Which enrichments do they want on each person? Map each answer to a research agent, a Clay action or a signal ([adapt.md](references/adapt.md#third-party-signals)).

### 3. Output and voice
- The output is fixed: **LinkedIn message (connect note + DM), cold email, call script.** Don't offer other formats.
- **What they sell.** Get a one-line product description, two or three approved customer results, where customer outcomes are recorded, and the play's CTAs with a default. The seller swap in Phase 4 needs all four ([interview.md](references/interview.md#3-output-and-voice)).
- Ask for their **best-performing copy**: emails, LinkedIn messages, call talk tracks. Also ask for anything else that helps with voice: messaging docs, value props, case studies, objection lists. These go into the copy prompts as voice and structure guidance. Never paste them in for the model to copy word for word ([adapt.md](references/adapt.md#copy-and-voice)).
- Who sends it? Get the rep or owner field, and the meeting link for the CTA.

### 4. Reshape the blueprint
- Copy [references/competitor_takeout_play.json](references/competitor_takeout_play.json) to a working file named after their play.
- If the play starts from a person (a job change, a new leader, a named visitor), do that reshape first. It rewires the trigger, the account and the scoring code ([adapt.md](references/adapt.md#plays-that-start-from-a-person)).
- Then swap in the seller: the blueprint's prompts sell Clay, so replace that with their company, product, proof points and CTAs ([adapt.md](references/adapt.md#swap-in-the-seller-always)).
- Apply the changes the answers call for, using the recipes in [references/adapt.md](references/adapt.md). [references/blueprint.md](references/blueprint.md) says what each of the 24 nodes does and which answer changes it. The play's logic also lives in code, so work through [Play constants in code](references/adapt.md#play-constants-in-code).
- Run `scripts/build_workflow.py <file> --plan` and fix every problem it reports. Once the CLI is signed in, run `--check` too.
- Show the user the reshaped plan as a short node list. Mark what changed from the blueprint and why, and list the fields that will be created. Build only after they agree.

### 5. Build
Follow [references/build.md](references/build.md):
1. Check the CLI.
2. Pick a budget.
3. Create or choose the segment or signal that triggers the play.
4. Run `scripts/build_workflow.py`.
5. Validate.

Building runs nothing.

### 6. Test and hand off
- Pick 1 to 3 accounts that exercise different branches: one with a good existing contact, one without. Run them with the user's approval.
- Read every step's output (`clay workflows runs steps`). Check:
  - The right person was picked.
  - Facts are attributed correctly. A public announcement belongs to the company, not the contact, and something a colleague said on a call isn't something the contact said.
  - Dates are recent and lengths are within limits.
- Fix one thing at a time (`clay workflows nodes update`), then re-test.
- Hand over:
  - The workflow link.
  - What it costs per account.
  - What each saved field holds.
  - How to turn on the trigger.
  - What's deliberately not connected yet, for example CRM or sequencer writes.

## How the skill runs

Follow the steps in order. Each row includes the full instruction.

1. **Confirm Clay connection and scope** — Verifies your Clay sign-in and workspace, then states that this skill builds in Clay and writes only to Clay Audiences — an account plan, a call sheet, and per-contact copy — and never touches a CRM, sequencer, or Slack unless you ask.
2. **Pick the play** — Asks which outbound plays you have run and which you want to run next, how you judge success (meetings, pipeline, replies), and confirms one play in a sentence: who gets targeted, why now, and what the ask is.
3. **Map your data foundation** — Asks whether you already have target accounts (in Audiences, your CRM, or a spreadsheet) or want Clay to source them, whether you have contacts or need people search to find them, and which first-party data (CRM, call recordings, web and product usage) and third-party signals matter.
4. **Capture output and voice** — Confirms the fixed deliverables — LinkedIn connect note and DM, cold email, call script — and collects your best-performing copy and value props to guide voice, plus the sender or owner field and the meeting link for the CTA.
5. **Reshape the blueprint** — Copies Clay's competitor-takeout blueprint, swaps the seller for your company, product, and proof points, applies the changes your answers call for, and shows you the reshaped node plan to approve before anything is built.
6. **Build the workflow** — Checks the Clay CLI, picks a budget, creates or chooses the account segment that triggers the play, resolves your workspace's own enrichment functions and AI connection by name, and builds the workflow in your Clay workspace — building itself runs nothing.
7. **Test on a few accounts and approve** — Runs one to three accounts that exercise different branches, states the record count and credit estimate and waits for your explicit approval, then reviews every step's output: the right person was picked, facts are attributed to the company versus the contact correctly, and dates are recent and lengths within limits.
8. **Hand off** — Gives you the workflow link, the cost per account, what each saved field holds, how to turn on the trigger, and what is deliberately left unconnected (such as CRM or sequencer writes).

## Declared inputs

Everything the installer supplies. Workspace-specific ids are never hardcoded — the build resolves them by name at run time.

| Input | What they supply | If missing |
|---|---|---|
| The play | Which play to build (one they've run, or one they want to run next) | The skill asks; if nothing fits, it offers two plays from the catalog in [references/adapt.md](references/adapt.md#play-catalog) |
| Target accounts | A list in Clay Audiences, their CRM, or a spreadsheet | Clay sources accounts from the ICP instead (adds a sourcing step) |
| ICP | Industry, size, geography, tech, other must-haves | Only needed when sourcing accounts; without it, accounts can't be sourced |
| Contacts | Contacts at the target accounts | Clay people search becomes the primary contact source; the installer supplies the titles/seniority that count |
| First-party data | CRM (owner, stage, opps, last touch, opt-outs), call recordings, web/product usage, data warehouse (Enterprise only) | Signals they lack are dropped from the scoring step, not faked |
| Third-party signals | Which public signals matter (initiatives, job posts, funding, hires, stack, intent) | Fewer prioritization signals; the play still runs |
| Voice | Best-performing emails, LinkedIn messages, call tracks, messaging/value-prop docs | Copy is generic; these guide voice and structure (never copied verbatim) |
| Sender & CTA | The rep/owner field and the meeting link for the CTA | No send attribution and no booking link in the copy |
| Trigger segment | A Clay Audiences account segment id (`--segment-id`) | The build cannot run without it |
| Budget | A budget id, if the workspace uses budgets (`--budget-id`) | Omitted; only needed where the workspace enforces budgets |
| Clay-managed functions | The workspace must have *Enrich Person*, *Work Email*, and *Mobile Phone Number* installed from Clay's function catalog | The build stops and names the missing function; install it, then re-run |
| AI connection | An Anthropic AI connection in the workspace (the agent nodes resolve it by name) | The build stops and names the missing connection; add it, then re-run |

## Representative output

Per account, saved on the records. Transparently invented example (seller "Northwind", target "Contoso").

### Account call sheet — one per account, on the company record

| Field | Example |
|---|---|
| Play | Win Contoso off their current data vendor before their Q1 renewal by showing live coverage on their exact ICP. |
| Call-sheet card (5 lines) | Contoso · Series C mar-tech · renewal ~Feb · owns 1,200-account ABM list · Why now: posted 3 RevOps roles + migrating CRM this quarter · Angle: coverage + waterfall vs. their single-source provider · Risk: incumbent multi-year deal, champion unconfirmed · Next: book 20-min coverage test on their top-200 accounts |
| Public signals (≤4, tagged) | [job post] 3 RevOps roles · [news] CRM migration announced Q4 · [stack] added a reverse-ETL tool |
| Account evidence (5–8, tagged) | [CRM] open opp $48k, stage 2 · [call] champion flagged "data gaps" on 11/14 · … |

**Buying committee** (one ranked line per contact)

| Rank | Contact | Title | Role in deal | Angle |
|---|---|---|---|---|
| 1 | Dana Okafor | VP RevOps | economic buyer | owns the renewal, hiring the team |
| 2 | Lee Park | Sr. Mktg Ops | champion | feels the coverage gaps daily |

### LinkedIn — per contact

| Part | Limit | Example |
|---|---|---|
| Connect note | ≤270 chars | "Saw Contoso's hiring up on the RevOps side — usually means the account list is outgrowing the current data setup. Work with a few teams past that exact point; happy to share what held up." |
| DM | 60–90 words | "Appreciate the connect, Dana. When teams add RevOps headcount right before a renewal, it's usually list coverage — not tooling — that's the bottleneck. We ran a live coverage test for a Series C mar-tech team on their top 200 accounts and filled ~30% more verified contacts than their incumbent before anyone touched a contract. Worth 20 minutes on Contoso's top accounts before February? Happy to run it on your real list, not a demo." |

### Cold email — per contact

| Part | Limit | Example |
|---|---|---|
| Subject | 6–12 words | "coverage test on Contoso's top 200 before renewal" |
| Body | ≤70 words | "Dana — the three RevOps roles you're hiring usually show up when the account list has outgrown a single-source data provider. We ran a live coverage test for a similar Series C team and filled ~30% more verified contacts on their real top-200 before any contract talk. Open to the same on Contoso's list this month? Takes 20 minutes and you keep the output either way." |

### Call package — per contact

| Part | Limit |
|---|---|
| Opener | ≤60 words |
| Voicemail | ≤38 words |
| Discovery | 3 numbered questions |
| Objection handling | 3 numbered |
| CTA | ≤2 sentences |
| Pre-call notes | 5 short lines |

Each filled within its declared limit, using only facts attributed to the right level (company vs. contact).

## What this skill touches

- **Reads:** Clay Audiences (accounts/contacts); the installer's first-party data they connect (CRM, call recordings, web/product usage, data warehouse); public web and newsroom signals; Clay's people search and the *Enrich Person*, *Work Email* and *Mobile Phone Number* managed functions.
- **Writes:** Clay Audiences only — an account plan and rep call sheet on each company record, and a LinkedIn connect note + DM, a cold email and a call package on each contact record. A CRM, sequencer or Slack write is added only if the installer asks, and only after they have seen the play work on test accounts.
- **Never:** nothing leaves Clay unless the installer asks for it.
- **Halts:** Step 7 spend-approval

## What good looks like

- The right person is picked for each account — the best existing contact, or a well-matched new one from people search when nobody fits.
- Every fact is attributed to the correct level: a public announcement belongs to the company, not the contact, and something a colleague said on a call is not put in the contact's mouth.
- Dates are recent and each piece of copy is within its length limit.
- Where a signal or email could not be found, the step says so rather than inventing one.
