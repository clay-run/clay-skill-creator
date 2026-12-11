---
name: inbound-speed-to-lead
description: |
  Score and route every inbound lead the moment it arrives, as a Clay workflow that runs with
  nobody watching. A form submission or a de-anonymized high-intent page visit posts an email to a
  webhook; the workflow cleans the email, checks whether the person already exists in your
  Audiences, resolves a professional profile URL through a waterfall, enriches the person and their
  company, has one AI node turn those signals into a single fit score, converts that number into
  Hot, Nurture or Suppress in code, writes score, route and reason onto the person's Audiences
  record for every lead, and only then branches. Hot leads get an AI-drafted first-touch email
  posted to a Slack channel with Approve and Deny buttons, and an approval writes the draft onto the
  record for your campaign to pick up. Nurture leads get a hashed email and an ads-audience flag.
  Suppressed leads are recorded and dropped. Use whenever someone asks: build inbound lead routing,
  speed to lead, score and route form fills, qualify demo requests automatically, route hot inbound
  to a rep for approval, push low-fit signups into a retargeting audience, or automate inbound
  triage in Clay. Do NOT use it to tier or score a static list of accounts you already hold, to
  prospect net-new people, to send email itself, to de-anonymize website visitors, or to clean up or
  dedupe a CRM.
category: route-and-automate
personas: [revops, sales-development]
mechanism: workflow
touches: writes-records
keywords: [lead-scoring, waterfall]
---

# Inbound speed-to-lead (the AI returns one number; code decides; a rep approves)

The insight: **an inbound lead is routed on a number the AI produced and on nothing else — every
threshold, every branch and the only outbound action live in code and in a human click.** Read off
the source workflow's configuration: the scoring node's output schema is exactly two fields, a
whole-number `fit_score` and a short `rationale`; the next node is code that clamps the score to
0–100 and applies three fixed cuts; the router tests the resulting `route` string for equality and
nothing else; the rationale is stored as text and never branched on; and the one step that reaches a
person outside your workspace is a Slack message that pauses the run until a rep clicks. Three
things follow. You can move a threshold without touching a prompt. A bad prompt can produce a bad
number but cannot produce a send. And because the record is written **before** the branch, a
suppressed lead leaves the same score, route and reason on its record as a hot one, so "why did we
drop this person" is always answerable.

The author confirmed this claim as the deliberate design of the workflow.

## Declared inputs

**Nothing here ships with a value.** Each one is the installer's, not the author's: ask for it, never
substitute a plausible default, and where an answer does not exist say which step becomes unavailable
rather than guessing. Where a default IS defensible it is named below, and using it means saying so in
the output.

| Input | What the installer supplies | If it is missing |
|---|---|---|
| **Lead sources** | which tool posts the form fill, and which tool posts the high-intent visit, each to its own webhook. Flat JSON with `email` (plus optional `name`, `company_name`, `source`) and the Typeform envelope are both parsed | at least one source is required; with one, the second trigger is simply not created |
| **Capture-source labels** | the `source` value each tool sends, and which label counts as high intent | the source used `inbound_form` as the default label and `pricing_page` as the high-intent one; borrowed defaults, say so |
| **ICP definition** | company size band, buyer functions, and how seniority weighs | **no default** — the source prompt labels its own values "demo defaults" (B2B, 50–5,000 employees; Sales, Marketing, RevOps or Growth; Director+ strongest, Manager moderate, IC weak). Stop and ask; scoring without an ICP is invention |
| **Scoring rubric** | the four score bands and the four modifiers the scoring prompt applies | the source used bands at 85, 60 and 35 and these modifiers: personal email with no company resolved → cap at 30; personal email but company found from the profile → minus 10; existing record with prior signals → up to plus 10; high-intent source → plus 10. Full text in `references/node-graph.md`, node 9. Borrowed if accepted, and the output says so |
| **Route thresholds** | the two cuts that make Hot / Nurture / Suppress | the source used Hot at 75 and above, Nurture 40–74, Suppress below 40, and its author says those numbers were arbitrary. They decide who a rep sees, so ask; if the installer has no view either, use them and SAY that nobody has established them |
| **Audiences person fields** | the field that will hold each of: fit score, route, qualification reason, lead source, nurture-ads flag, hashed email, outbound subject, outbound body, rep approved | read their field definitions (`clay audiences fields`, confirm with `--help`), show the mapping, ask only about the gaps. A field that does not exist is created by them first; the skill never writes into a field it could not match |
| **Audiences account fields** | the field that holds lead source on the company record | same procedure; name and domain are standard |
| **Lead-source label** | the constant written into the lead-source fields | the source used the phrase "Inbound speed-to-lead"; any phrase works, it must be stated |
| **Rep approval channel** | the Slack channel and the connected Slack account the workflow posts from; optionally a bot name and emoji | without a channel the Hot branch cannot be built — ask. Bot name "Clay Inbound" and the fire emoji are the source's cosmetics and are fine to keep |
| **Product one-liner** | one sentence on what you sell and who it helps, used only inside the email-draft prompt | **no default** — the source carried its own vendor's sentence, which is wrong for everyone else. Stop and ask |
| **Campaign that sends** | which campaign or sequence reads the outbound subject, body and the rep-approved flag off the person record as tokens | the fields are still written on Approve; say plainly that nothing will go out until a campaign reads them |
| **Retargeting audience** | the Audiences segment filtered on the nurture-ads flag, and the ad destination attached to it | the flag and hashed email are still written; say that nothing reaches an ad platform until the segment exists |
| **Personal-email domains** | the list of consumer mail domains that mark an email as personal | the source's list of 30 common providers is a defensible default; show it and let them extend it |
| **Signals lookback** | how many days of past signals the Audiences lookup includes | leave unset and say the platform default applies; the action's own schema states that default inconsistently, see the gaps |
| **AI model** | the model for the two AI nodes, from the models their workspace offers | ask; the source used a small, cheap model and the skill proposes web search OFF on both nodes because both prompts forbid research |
| **Credit budget** | the budget the workflow spends from (`clay budgets list`) | with one budget, use it; with several, ask; with none, create without one and say nothing about budgets |
| **Test identity** | the installer's own work email, for the one live test record | no default — the test writes to a real record, so it must be theirs |
| **Expected volume** | roughly how many inbound leads a month | without it the per-lead cost cannot become a monthly figure; the gate then quotes per-lead only and says so |

**If an answer sheet is present beside this skill, load it and ask only for what it does not cover.**
A partial sheet is normal; a value it is missing gets asked for on its own rather than restarting the
interview. **Say which values came from the sheet** before using them — a sheet applied silently is a
wrong field nobody catches. **If there is no sheet, say nothing about sheets** — the check is a file
lookup, not a question, so run the interview as though the feature did not exist rather than reporting
an absence. At delivery, offer to save the answers back (identifiers only — never a token or a
password), private and never published — and phrase the offer so it explains itself: *"want me to save
your answers to a file, so the next person on your team doesn't have to answer these again?"*

## What this skill touches

- **Reads** — the webhook payload each lead arrives with, your Audiences people and accounts (looked
  up by email and by domain), the enrichment responses, the live action catalogue, your Audiences
  field definitions, and the installed CLI's own help pages.
- **Writes** — at build time, one new draft workflow in your workspace plus one provenance line in its
  description. At run time, per lead: the mapped fields on the person's Audiences record (score,
  route, reason, lead source; on Nurture also the hashed email and the ads flag; on an approved Hot
  lead also the outbound subject, body and the rep-approved flag), the company's Audiences record
  (name, domain, lead source) when a domain resolved, and one Slack message per Hot lead. Every
  upsert runs with null values removed, so a blank enrichment never clears a field that already had a
  value.
- **Never** — sends an email, enrolls anyone in a sequence itself, writes to a CRM directly, deletes
  a record or blanks a populated field, routes on the AI's prose, or moves lead data anywhere except
  your Audiences, the Slack channel you named and the enrichment providers your workspace resolves.
- **Halts** — Step 5 sample-review, Step 6 spend-approval, Step 6 write-approval.
- **Derived from** — the author's own inbound-routing workflow, read as configuration, never from a
  run. The insight above was confirmed by the author in their own words.

## Step 0 — Check the platform, and say where the work runs

Run `clay --version` and `clay whoami; echo "exit_code=$?"`. Then `clay workflows nodes --help` and
`clay workflows triggers --help`: both must list `create` and `update`. If any of these fails, name
the component, the version the help says is needed, and the one command that fixes it — the Clay
plugin's `setup` skill for sign-in, `clay update` for the CLI — and **stop**. Never install, upgrade,
clone or fetch anything to repair the platform yourself.

Say which workspace the CLI reports, and say the posture in two sentences: *this builds a workflow in
your workspace that writes to your Audiences records and posts to one Slack channel; it never sends
email, never touches a CRM directly, and never blanks a field.* Then where the work runs: building and
checking happens in this agent and costs nothing; once published, every inbound lead spends credits on
enrichment inside the workflow and bills whether or not the lead turns out to be Hot.

## Step 1 — Collect the definition (interview; do not guess)

Load the answer sheet if one exists (rule above). Then ask lazily — front-load only what changes scope
or cost, and take the rest at the step that needs it:

1. **Sources and labels** — which tool posts the form fill, which posts the high-intent visit, what
   `source` value each sends. Show them the payload shape the first node accepts
   (`references/node-graph.md`, node 3) and ask only whether their tool matches it.
2. **The ICP, the adjustments, the thresholds** — one decision in one message: show the source's
   values as a table with the three provenance words beside each (*your value* / *borrowed from the
   source* / *not established*), and ask them to correct it. Thresholds change who a rep sees, so a
   waved-through default is recorded as borrowed and said at delivery.
3. **The field mapping** — run `clay audiences fields` (confirm the subcommand with `--help`) for
   people and for accounts, match the nine person fields and one account field by name, show the
   mapping including what did not match, ask only about the unmatched rows. Never ask them to recite
   field names from memory.
4. **The channel, the account, the one-liner** — Slack channel, which connected Slack account posts,
   and the one sentence on what they sell. Tell them the live test in Step 5 will post once to that
   channel.
5. **The budget and the model** — `clay budgets list`; the model list their workspace offers.
6. **Campaign and retargeting audience** — asked, but neither blocks the build: both are things the
   written fields feed, and the delivery step says plainly what happens until they exist.

## Step 2 — The shape, stated, not asked

**A signal starts this, not a person, so it is a workflow.** A lead arrives at 2 a.m. and the rep
should find a scored, drafted, approvable card in the morning; a loop that only runs while someone is
in the conversation would run once. Say that in one line and let them flip it — they will not.

**Reproduce the source's shape.** It is one serial chain from trigger to the record write, then one
three-way branch; the Hot branch is itself serial through the approval gate. Nothing is parallel,
there is no merge node, and the skill does not add one: four independent enrichments could run
side by side, but that needs a merge node the serial shape never needed, and an asymmetric merge
stays pending forever. Nobody waits on an unattended trigger, so the latency gain is zero and the
risk is not.

**Five deviations from the source, all recorded here so an installer debugging a difference can see
they were on purpose:**

- Web search is turned **off** on both AI nodes. The source had it on while both prompts forbid
  research; a node allowed to browse while told not to is a contradiction nobody can audit.
- The Slack card's text says what the graph does. The source's card promised sequence enrollment and
  CRM creation on Approve and nurture on Deny; its graph writes the draft onto the record on Approve
  and ends the run on Deny. The text here matches the behaviour.
- Two outputs of the handoff node that split a name into CRM first and last name are dropped; nothing
  in the source consumed them.
- The product sentence in the email prompt and the lead-source constant are declared inputs, not
  literals.
- The profile waterfall receives the lead's email whatever its type. The source passed only the work
  email, so a personal-email lead reached the waterfall with no email at all and the arm built for
  personal addresses could never match; the author confirmed that was not intended.

**Where judgment lives — a MUST.** Scoring intent lives in the AI node and nowhere else; thresholds,
routing and the approval test live in code and rules nodes, never in an AI node. The LLM node is for
the score and the prose; comparison and routing are never its job.

## Step 3 — Build the draft workflow (a write, reversible until published)

Say it before doing it: *"I'm about to create a draft workflow in your workspace. Nothing runs and
nothing is written to a record until Step 5, and nothing goes live until you say so in Step 6."*

1. **Confirm node syntax on the installed CLI first** — `clay workflows nodes --help`, then read one
   node of any existing workflow with `clay workflows nodes get` to see the exact shape. Never assume
   the command form from this file; the CLI you have wins.
2. **Resolve every enrichment capability against the live catalogue** — `clay workflows actions
   list` and `clay workflows actions schema <packageId> <actionKey>`. `references/action-catalog.md`
   records which pairs the source used, what each accepted and what it cost on the day it was read,
   as a dated starting point: **where that file and the live catalogue disagree, the catalogue is
   right.** A pair that no longer resolves is replaced by another managed action doing the same job
   — find a professional profile URL, enrich a person, enrich a company — never silently skipped.
3. **Create the workflow** with `clay workflows create --name ... --budget-id ...` (budget rule in the
   inputs table). Hold the id it returns; every retry reuses it.
4. **Create the triggers** — one webhook per source from Step 1, via `clay workflows triggers create`.
5. **Create the nodes in the order `references/node-graph.md` lists them**, which is dependency order.
   That file carries, per node: type, what feeds it and from which upstream output path, the full
   code for the three code nodes, both AI prompts with the declared inputs as placeholders, the rules
   of the three conditional nodes with their fall-through policy, and the edges. Field names and ids
   come from the Step 1 mapping; the file holds no value from the source's workspace.
6. **Carry the node traps while wiring** — a tool node does not echo its own inputs, so anything the
   trigger supplied is re-read from the cleaning node, never through an enrichment node; a pin two
   hops back resolves to null, which is why the normalizing node carries every lead field forward
   and everything downstream reads from it; tool-node pins need `$.result...` where code-node pins
   need `$`; an asymmetric merge stays pending, so there is no merge node.
7. **Stamp provenance.** The description is set in a second call, `clay workflows update <id>
   --description`, and read first: `null` → write the skill's own one-line description, a newline,
   then the marker; a description with no marker → append the marker on its own line and keep what is
   there; this same marker already present → write nothing and say so; a different marker → stop and
   report a conflict; the update failed → say the workflow exists and the provenance line could not
   be written. Read it back and check both halves. Say out loud that you are writing it: *"I'm adding
   a line to the workflow's description so it can be traced back to the listing."* The line is:

   ```
   Sourced from marketplace skill: inbound-speed-to-lead
   ```

   If the installed copy carries marketplace identity fields, use the `slug@revision` form they
   give; if it carries none, write the line above and say attribution is by name only.

## Step 4 — Free checks before anything runs

- `clay workflows graph validate <id>` must come back clean.
- Test the three code nodes in the sandbox with `clay workflows code test` and inputs that make
  **every branch fire once, on purpose**: a work email, a personal email, an address with no domain,
  a Typeform envelope, a score of `87`, a score of `52`, a score of `12`, and a non-numeric score. The
  cleaning node must label `work` / `personal` / `invalid`; the normalizer must return Hot, Nurture,
  Suppress and — for garbage — `0` with "No parseable score returned" appended to the rationale.
- Read every edge back from `clay workflows graph get <id>` and check the three conditional nodes
  read `route`, `decision` and `account_domain` from the nodes the reference names, and that the
  approval gate's fall-through ends the run while the company gate's fall-through continues.

If a check fails, fix the node and re-run the check. Nothing has been spent and nothing written yet.

## Step 5 — One live test record, then look (halt: sample-review)

A ten-row batch of this workflow is ten records written and up to ten Slack cards, so the live test
is **one** record, and it is the installer's own work email from the inputs table. Add it as a
webhook test row and run the draft against it (`clay workflows test-data add` then `run`; confirm
both with `--help`), then read the run with `clay workflows runs get`.

Show them: the email type the cleaner assigned, whether the lookup found them, the profile URL the
waterfall returned and which provider resolved it, the score and the rationale, the route, exactly
which fields the upsert wrote on their person record and on their company record, the credits the run
reported, and the Slack card if the route was Hot. If they were not Hot, show the card text the
handoff node would have built so they see the wording a rep will get. **Stop and wait.** This is the
output they are approving in the next step; a gate on an estimate alone is a question with no
evidence behind it.

## Step 6 — One gate, then publish (halts: spend-approval, write-approval)

One message, carrying everything:

- what the test run wrote, where, and what it cost, read from the run — never from this file;
- the per-lead cost: a floor of the two enrichment calls, plus whatever the profile waterfall spends
  before it hits (each arm bills on its turn, a miss may bill, and the sum of all arms is the ceiling —
  take both from the catalogue you read in Step 3), plus the two AI nodes, which the catalogue does not
  price; run `clay workflows estimate-credits <id>` and quote what it says alongside;
- that number times their expected monthly volume, as a monthly figure — do the arithmetic for them;
- exactly what gets written per lead and into which fields, named, and that the Slack channel will
  receive one card per Hot lead, with the Approve click being the only thing that writes the draft;
- the ask: *publish it?*

Then stop. On yes: `clay workflows publish <id>`, read the description back once more to confirm the
provenance line survived, and go to Step 7. On no: the draft stays in their workspace unpublished,
and say so — it is theirs to delete or to publish later.

Stop a second time only if the test revealed something they could not have anticipated — a field
mapped to the wrong column, a route that contradicts the score, a cost far from the estimate.

## Step 7 — Deliver

- The webhook URL for each trigger, and which tool to point at which.
- The published workflow's URL, and the run list where they can watch the first leads land.
- What happens until the two downstream pieces exist: approved Hot leads carry a draft and a flag on
  their record but nothing sends until a campaign reads those fields; Nurture leads carry a hashed
  email and a flag but nothing reaches an ad platform until a segment on that flag has an ad
  destination.
- The borrowed-default list: every threshold, band and adjustment they accepted without changing,
  so the next person knows which numbers were argued about and which were inherited.
- The offer to save their answers to a file beside the skill, in the words the inputs section gives.

## Representative output

### Build report

| Node | Type | Status |
|---|---|---|
| Inbound form webhook | trigger | created |
| Clean webhook lead | code | created · 4 sandbox cases pass |
| Look up in Audiences | tool | created · resolves |
| Find professional profile | waterfall | created · 8 arms resolve |
| Score inbound lead | AI | created · web search off |
| Normalize score and pick route | code | created · 4 sandbox cases pass |
| Route: Hot / Nurture / Suppress | conditional | created · default → Suppress |
| Slack approve | tool | created · posts to #inbound-approvals |

### Lead record, as written per lead

| Lead | Email type | Status | Score | Route | Reason | Written |
|---|---|---|---|---|---|---|
| Priya Northwind | work | net-new | 86 | Hot | Director of RevOps at a 1,200-person B2B firm; profile found; high-intent source | person + account; Slack card posted |
| Sam Contoso | personal | net-new | 48 | Nurture | company resolved from profile; marketing manager; personal email minus 10 | person + account; hashed email + ads flag |
| k.fabrikam | personal | existing | 22 | Suppress | no company resolved from a personal address; capped at 30 | person only |

### Rep approval card

:fire: **Hot inbound lead - Fit 86 - Hot**
**Priya Northwind** - Director of Revenue Operations at Northwind
Email: priya@northwind.example (work email) | Status: net-new | Source: pricing_page
Company: northwind.example | 1,200 employees | revenue 180M
LinkedIn: found
Why: Director-level RevOps title at a mid-market B2B company; profile verified; pricing page visit.

**AI-drafted outbound (review before sending)**
Subject: Quick question on inbound routing
Hi Priya, thanks for taking a look at our pricing. Running revenue operations for a team the size of Northwind's usually means the inbound queue is the thing nobody owns end to end. We help teams score and route every inbound lead the minute it lands, so the right rep sees it with context. Would a fifteen-minute look at how that fits your setup be useful this week?

This draft is for review only. Approve writes the subject, body and a rep-approved flag onto Priya's record so your campaign can pick it up; Deny ends this run and the record keeps its score and route.

## What this skill does not claim

- The "write before you route" step is read from the graph, where the person upsert sits before the
  router; the author confirmed the headline claim but was not asked about this step separately.
- This skill has not been run end to end by its author, so it carries no measured cost or latency;
  the per-lead figures the gate quotes come from the catalogue and from the installer's own test run.
- The two AI nodes could not be priced from configuration; the gate says so and leans on the CLI's
  estimate.
- The route cuts at 75 and 40 were arbitrary: the author said so, and nothing in the source tested
  them against outcomes. The four score bands, the four adjustments and the ICP band were read from a
  prompt that labels its own values "demo defaults"; nobody established those either. The skill
  treats all of them as working defaults and says so at delivery.
- When no company resolves, the source enriches a placeholder domain rather than skipping the call,
  so a company miss may still bill one credit; the shape is kept as the source had it and flagged here
  rather than changed.
- The Audiences lookup's default signals lookback is stated as 30 days in one place in the action's
  own schema and 90 in another; unverified, so the skill leaves it unset and says so.
- A 30-day re-score of Nurture leads was marked "not built yet" in the source and is not built here.
- Every provider pair in the waterfall resolved on 2026-12-10 in one workspace; retirement is the
  known risk and the build step re-checks before wiring.
- The exact CLI shape for creating the waterfall node was not exercised while writing this; the
  build step reads it from the installed CLI and from an existing node.

## What good looks like

- Every lead that arrives, including the suppressed ones, has a score, a route and a one-sentence
  reason on its Audiences record within minutes, and the reason names the signals it used.
- No rep sees a lead without a card, and no email leaves the building without a rep clicking Approve
  and a campaign reading the fields — the workflow itself sends nothing.
- A threshold change is a one-line edit to a code node, with no prompt touched and no re-scoring of
  the prompt's behaviour needed.
- A personal-email signup with no company resolves to Suppress with "no company resolved" as the
  reason, not to a confident mid-score.
- The common failure: an AI node that returns prose and a router that string-matches on it. The
  second: a Slack card that promises what the graph does not do.

## Rules

- MUST keep thresholds, routing and the approval test in code and rules nodes; NEVER branch on the
  AI's prose or let an AI node decide a route.
- MUST write the person record before the router, for every lead; NEVER let a Suppressed lead leave
  no trace.
- MUST run every upsert with null values removed; NEVER clear a populated field with a blank.
- MUST confirm node and trigger syntax against the installed CLI's help before creating anything;
  NEVER hardcode a command form or a field id from this file.
- MUST resolve each enrichment capability against the live catalogue at build time; NEVER wire a pair
  that does not resolve, and never substitute one silently.
- MUST turn web search off on both AI nodes, since both prompts forbid research.
- MUST stop at Step 5 with one real record's output, and at Step 6 with the cost, the writes and the
  ask in one message; NEVER publish without the yes.
- MUST write the provenance line into the description and read it back; NEVER overwrite a different
  marker.
- NEVER send email, enroll anyone, write to a CRM, or post anywhere but the channel named.

## Worked example

Ask: *"We get about 300 demo requests a month from our site form plus pricing-page visits from our
de-anonymization tool, and reps complain they can't tell which are worth calling."*

Step 1 interview: both sources confirmed, labels `demo_request` and `pricing_page`. ICP given as
their own: 100–2,500 employees, buyer in Sales, RevOps or Marketing Ops, Director and above strongest.
Thresholds kept at 75 and 40 and recorded as borrowed. Nine person fields mapped from their Audiences
definitions, two created on the spot by them. Channel `#inbound-approvals`, one-liner supplied.
Budget: one, used. Model: their small default; search off.

Step 3 builds the draft with two triggers and twenty-two nodes; Step 4 validates clean and the
sandbox cases pass. Step 5 runs the installer's own email: work email, existing record, profile found
on the first arm, score 81, route Hot, person and account written, one card in `#inbound-approvals`.
Run cost read from the run. Step 6 message: per-lead floor two credits plus the waterfall's first-arm
cost on a hit and up to the catalogue sum on a full miss, the AI nodes unpriced, the CLI's estimate
quoted beside, times 300 a month; writes named; *publish?* Yes. Step 7 hands over two webhook URLs
and says that approved drafts sit on the record until their campaign is set to read the three fields.
