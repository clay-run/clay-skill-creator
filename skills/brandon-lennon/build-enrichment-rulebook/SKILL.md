---
name: build-enrichment-rulebook
description: |
  Write a customer's enrichment rules into a signed rulebook before any enrichment runs, then prove a
  Clay build follows them on known answers before it scales. For account or contact enrichment builds
  with customer-specific rules: identity first (is this the record's own company, or the same person
  still there), then four policy rules (what validated means, what an acquired or closed company
  becomes, what to do when no evidence is found, which records count as the same entity), then one rule
  per field. Grades the build on 10 or more known answers (right +1, blank -1, wrong -3, a never list,
  every AI step run twice, a held-out set), picks the cheapest method per field that still passes, and
  after one gate scales in paced batches, writing only to new Clay fields. Saves the rulebook for the
  next build. Use whenever someone asks: enrich our accounts to our rules, set up a contact enrichment
  the customer can sign off, what does validated mean for this build, build a known-answer test set,
  grade the enrichment before we scale, cheapest provider per field, or re-run last build's enrichment
  with the same rules. Do NOT use it for merging or deduplicating CRM records, re-parenting a hierarchy,
  sourcing net-new records, a quick fill of a few standard fields with no customer rules, or writing
  straight to a CRM.
category: enrich
personas: [revops, gtm-engineer]
mechanism: workflow
touches: writes-records
keywords: [crm-hygiene, waterfall]
---

## Transport — read before any step below

This skill's commands are written for the Clay CLI. Clay may instead reach this session over
the Clay MCP connector.

**A missing `clay` command does NOT mean Clay is unavailable.** Before concluding anything,
check what Clay tools this session actually has.

Most steps below reach their outcome on either surface. Some may not: the connector has no
table, workflow-authoring, credits-balance, approvals or action-catalogue surface. A step that
needs one of those is unavailable there — say which, and stop, rather than guessing.

Every step below names an OUTCOME; the `clay` command written under it is one way to reach that
outcome, not the only way. **Substitute the transport, never the provider.**

- **The transport** is how you reach Clay — a sign-in check, a workspace lookup, a people or
  company search, reading a record. If your surface has a tool that reaches the same outcome,
  use it: read what each tool says it does rather than matching on its name, and name the tool
  you actually used.
- **The provider** is a named function that computes a paid answer — a specific email finder,
  validator or enrichment action. That name is part of the result. A different function
  returning a similar-looking value is a different claim, with different provenance and no
  validation behind it. If the named one is unreachable, the step did not run.

Never report a result you did not actually produce.

When a step's tool is unavailable on your surface, what to do depends on what that step is for.
This decides it even for a step the skill lists under **Halts**: a halt you cannot reach is not
a halt you can claim.

- **A gate** — a check that saves credits, screens bad input, or prices a run before it
  happens. Say plainly that you could not run it and what it would have caught, then
  continue. Never claim it passed.
- **A deliverable** — a step that produces the answer, or part of it. Stop that step and name
  it. Hand over what the rest of the skill genuinely produced, with the missing part visibly
  empty and labelled as not produced — never filled from another source, never inferred, and
  never a value that reached you some other way presented as this step's output.

# Enrichment Rulebook (write the customer's rules down first, then grade the build against them)

The insight: **in an enrichment build, the expensive problems are never missing data. They are
definitions nobody wrote down**: what "validated" means, what a closed or acquired company becomes,
what to do when no evidence is found, which records are the same company. Across four real builds at
three customers, each of these came up only after credits were spent, and each one cost a re-run, a
re-score or thousands of records parked in review:

| Build | Size | The rule nobody wrote down | What it cost |
|---|---|---|---|
| Account enrichment | about 663K accounts, about 38 fields | whether "validated" meant a confirmed identity or complete fields | about 45,752 matched accounts re-run, about 40K data credits |
| Identity re-resolution, same customer | about 37K accounts the first build could not confirm | what an absorbed, acquired or closed company becomes | 5,086 accounts held in manual review because the policy was never signed |
| Contact enrichment | about 462K contacts, 13 fields | what to do when no evidence is found, plus contractor, bounce and placeholder rules | the first 500 left 32% in review; 89 of those 160 sat in three rule groups the build could have asked about up front |
| Account enrichment, early build | about 56K accounts | which records are the same company: a brand sold direct, the same brand through a reseller, a second location | the rule lived in one worked example; a checker the builder wrote passed 60 of 60 while reseller records still had no company details |

What follows from that is the whole shape of this skill. The rules are asked **first**, written into a
rulebook the customer signs, and held as the grading key. The build is proved on known answers before
anything runs at scale. And the rulebook is kept, so the next build starts from it instead of from
nothing.

> **Do not start a step before the steps above it have their answers.** If a declared input is
> missing, ask for it — never assume a default and continue. A numbered step below does not begin
> until every step above it has what it needs.

## Declared inputs

**Nothing here ships with a value.** Each one is the installer's, not the author's: ask for it, never
substitute a plausible default, and if an answer does not exist say which step becomes unavailable
rather than guessing. Where a default IS defensible it is named below, and using it means saying so in
the output.

| Input | What the installer supplies | If it is missing |
|---|---|---|
| **A signed-in Clay CLI** | `clay login` already done on this machine, on the workspace that holds the records | no default, and the Clay MCP connector cannot substitute: this skill builds a workflow (Step 6) and reads the action catalogue (Step 5). Say so and stop |
| **Entity and population** | accounts or contacts, and which records are in scope: record types, segments, and exclusions such as placeholder accounts | no default. The population is measured in Step 1 and scoped from the data, never from what anyone says about it |
| **Source material** | call notes, docs, a field workbook, or one worked example from the customer | the skill interviews from scratch, 3 to 5 questions at a time (Step 2) |
| **Identity rule** | what counts as the same entity (accounts) or the same person still in the role (contacts), and the cases that broke it before | no default. It is field zero, and nothing else runs without it |
| **Policy rules** | what "validated" means; what an acquired, absorbed or closed company becomes (accounts); the employment verdicts and the no-evidence rule (contacts); which records count as the same entity | each gets a default proposal with the measured share of records it affects (Step 2). The scaled run waits for a written yes on every one |
| **Fields** | per field: values and format (from the target CRM field type), the rule, tie-breakers, source priority, the evidence and how old it may be, what a blank means, and the write rule (shadow field only, fill blanks only, or replace at a stated confidence) | the skill drafts each from the CRM schema and the source material, marked provisional until the installer confirms it |
| **Customer lookup tables** | their own industry map, title-level table, reseller list or similar | that rung of the method ladder is skipped; Step 5 starts at the providers |
| **Known answers** | 10 or more records with expected values per field, covering the hard cases, the customer's own worked example among them, and at least one record that should be refused | the skill suggests candidates from the records and gives a research prompt (Step 3); it never supplies an answer. Below 10, the graded loop runs but is never called done |
| **Review capacity** | who reviews, and how many records a week they can take | default: 1% of the population. Say it is a default |
| **Provisional tolerance** | the largest share of the population a provisional (unsigned) rule may touch before it blocks the scaled run | no default. Ask; until it is set, any provisional rule that touches a record blocks Step 8 |
| **Fields not to touch** | fields that live workflows, segments or CRM automation trigger on, and the write-back batch limit on the CRM side | ask before any write. Never write a field another workflow or sync owns |
| **Output fields** | the names of the new Clay-owned fields this skill creates and writes, one per rulebook field plus its reason, evidence and source | ask. Never reuse an existing field |
| **Budget** | a credit cap for the test rounds, and whether accuracy or cost wins when they conflict | ask. Show the price per row before anything bills |
| **Where the review list goes** | the destination reviewers can actually open, and where personal data may travel | ask. Until answered, the review list stays on this machine and nothing is shared |

**If a rulebook from an earlier build, or an answer sheet, is present beside this skill, load it and
ask only for what it does not cover.** Sort each earlier rule into **keep**, **change** or **not
relevant** with the installer, and ask only about what is left. A partial sheet is normal; a value it
is missing gets asked for on its own rather than restarting the interview. **Say which values came from
the file** before using them, because a file applied silently is a wrong field nobody catches. **If there is
no such file, say nothing about one**: the check is a file lookup, not a question. A carried-over rule
is tagged *carried over* and stays provisional until this customer signs it.

## What this skill touches

- **Reads**: the installer's records in Clay (the in-scope population's identity and input fields),
  the target CRM field types as Clay sees them, the source material they hand over, their own lookup
  tables, Clay's company and person data, the providers chosen in Step 5, and public web pages through
  Clay's research step.
- **Writes**: the rulebook and known-answer files on this machine, a workflow in the installer's
  workspace with a provenance line in its description, the new Clay-owned output fields they named,
  and, only after the Step 8 yes, values in those fields on the in-scope records, each with its reason,
  evidence and source.
- **Never**: writes to the CRM, or to any field another workflow, segment or sync owns; overwrites an
  email; writes a placeholder such as "Not confirmed"; writes a blank over a populated value; merges,
  deletes or creates a record; puts more personal data into an AI step than the field needs; or sends
  records anywhere the installer did not name.
- **Halts**: Step 3 other, Step 3 spend-approval, Step 8 spend-approval, Step 8 write-approval.

## Step 0: Verify the platform, then state the posture out loud

Run `clay whoami; echo "exit=$?"`. Exit `0` with a user id → say which workspace, out loud, and confirm
it is the one that holds the records. Anything else → name the component and the one command that
fixes it (`clay login`), and stop. Do not install, upgrade or fetch anything to repair the platform.

Then say, in one breath: *this builds a workflow that reads your records and Clay's data, writes only
to new Clay fields you name, and writes nothing to your CRM. Nothing is written to any record until you
approve it at one gate, after you have seen the graded results and the cost.*

**Where the work runs, because that is what it costs.** Measuring, screening, the field rules,
formats, scoring and re-scoring are code and free. The paid steps are lookups, provider arms, AI steps
and web research, and each is priced in Step 5 before it runs.

## Step 1: Measure before scoping (free reads)

Read the schema, show the mapping you found for every declared input, and ask only about what you could
not match. Use the installed CLI's record surface (confirm the command with `clay --help` on this
version) and read only the fields a measurement needs. Then put these numbers in front of the
installer before anything is drafted:

1. **Fill and shape per input field.** A website field holding social links, or a title field holding
   ticket text, is not filled.
2. **Duplicates on the record id**, and records that look like placeholders or junk.
3. **Existing Clay ids**: how many records already carry one, and on a sample, how often it agrees
   with the record's own website. A pre-linked id is a candidate, never evidence.
4. **The failure-mode screens** in `references/failure-modes.md`, run on a large sample now, not after
   the first paid run. Report each screen's count.

**Never scope from what anyone says about the data.** A field said to be complete can be empty on a
whole record type.

## Step 2: Draft the rulebook, then ask only what is open

Draft the whole rulebook from the source material before asking anything, in this order, using the
card layout in `references/rulebook-format.md`:

1. **Identity, field zero.** Every rulebook starts here, even when the customer only asked for one
   field. For accounts: is the match the record's own entity, a unit, a brand, a successor, or nothing.
   For contacts: is this the same person, and do they still work there. A verified id is written only
   when the match holds, and everything downstream keys on it. If the identity rule turns out to be a
   parent-and-child legal-entity hierarchy, say so: mapping that hierarchy is its own job, and the
   installer decides whether to run it first.
2. **The policy rules**: what "validated" means; what an acquired, absorbed or closed company becomes;
   what happens when no evidence is found; which records count as the same entity. These moved the most
   records in the source builds, so they go on the card before any field.
3. **One entry per field**: values and format, rule, tie-breakers, source priority, evidence and its
   age limit, what a blank means, and the write rule. **Formats are rules too**: picklist values, full
   country names rather than codes, decimals for percentages, text length limits, person location
   versus company location. Take them from the target CRM field type.

**Every rule carries its source and its status.** Source: *customer said* (name the call or document),
*builder proposed*, or *carried over* from another build. Status: *signed* or *provisional*. Never mix
a builder proposal into the rules unmarked.

**Then ask only what is open, 3 to 5 questions at a time.** Each question carries a default and its
measured consequence, in the customer's words: *"a closed company gets no Clay id; this affects 3 of
500 records in the sample."* Log every conflict between a call and a document, and ask which wins;
never settle one silently. After three rounds, draft whatever is still open as provisional with the
default written in, rather than asking a fourth round. People react to a draft far better than they
fill in a workbook.

**Ask the review capacity now.** It sets how large "needs review" may get, and it is a budget set
before the run, never after.

**Keep personal data out of the drafting.** The rulebook holds rules and record ids, not contact
details.

## Step 3: Fix the known answers, then lock the rulebook and the key

**The known answers are the grading key, so they are fixed before any paid step runs.** An answer
chosen after seeing output is not a known answer.

Build two sets from the installer's records: a **practice** set the loop tunes on, and a **held-out**
set nobody looks at until practice is clean. Together they cover every hard case the rulebook names,
with the customer's own worked example first and at least one record that should be refused. Each
answer gets a tier:

| Tier | What it is | Counts as |
|---|---|---|
| **Gold** | an answer the customer adjudicated | pass or fail |
| **Adjudicated** | an answer with a source URL a person confirmed | pass or fail |
| **Legacy CRM value** | what the CRM holds today | directional only, never pass or fail |
| **Internal check** | stability between runs, parts summing to totals, every value carrying a source | pass or fail on the check itself |

Self-submitted data, such as event registrations, is not truth and gets no tier.

**If the installer has too few known answers, help in two moves, and never supply an answer
yourself:**

1. **Suggest candidates from their records** (free reads, from Step 1), one per hard case the rulebook
   names, each shown with why it was picked.
2. **Give a research prompt to confirm each**, to run in any assistant with web access or by hand:

   > *For this record (name, country, website or none): is the company on file its own entity, a unit,
   > a brand of another company, a successor after an acquisition, or closed? Answer from the
   > company's own site, a filing or a registry. Quote the sentence that decides it and give the URL.
   > If no page decides it, say so; do not guess.*

   For contacts, the same shape: *is this the same person, and does a current page show them at this
   company?* A researched answer counts only with a quoted source and the installer's yes.

**Then one screen, one yes.** Show the rulebook (every rule with its source and status), the known
answers (each with its tier and source), and the test-round budget with the price per row of each
candidate paid step, read free from the live catalogue with the commands in Step 5. Stop and wait. On a yes, lock the rulebook and the key as versioned files.

**When the customer changes a rule later**, re-key the known answers it affects and re-score the last
run from its saved outputs. Do not re-run it. The key and the build stay separate so that a rule change
costs nothing to re-grade.

## Step 4: Replay the free logic offline

Run every code step on saved inputs against the key, at no cost: the identity screens, the routing,
the formats and the field rules. Show the installer each known answer's result and grade it as in
Step 7. **Plumbing that needs a live run to test is not plumbing**: fix it here, before anything bills.

## Step 5: Pick the cheapest method per field that gets the known answers right

Names and prices drift, so resolve every paid step against the live catalogue at build time:

```
clay --version
clay workflows actions list > "$TMPDIR/actions.json"
clay workflows actions schema <packageId> <actionKey>
```

Identify each function by its **`(packageId, actionKey)`** pair, never by its label. Read `paymentType`
before `creditCost`: an action on the installer's own connected account bills them directly, not in
Clay credits. Read the parameter descriptions for per-result rates, and record the response path you
verify on, because a call can complete and return nothing.

**Walk the ladder per field, identity first, on the practice set, and stop at the cheapest rung that
passes:**

1. **Code** on data already on the record.
2. **The customer's own lookup tables**, if they supplied any.
3. **Providers the customer already pays for.**
4. **Clay data and provider waterfalls**, cheapest first, each arm running only when the arm before it
   returned nothing at its named output field.
5. **An AI step with web access off**, returning a structured answer a code step checks against the
   rulebook's allowed values.
6. **Web research**, run twice, returning only values from pages it opened, each with a quote.

Record what every cheaper rung got wrong, because the cheap choice is the first thing a customer
questions. **Cache results by verified id**, so records that share a company do not pay twice. The
result per field is the method card in *Representative output*: the rung that won, the rungs that
lost and why, measured accuracy beside cost per row and cost per hit. Every paid call in this step
counts against the test-round cap set in Step 3, and the step stops at the cap.

## Step 6: Build the workflow, writes switched off

**Why a workflow, not a loop in this conversation:** the scaled run covers tens or hundreds of
thousands of records, it runs unattended in batches, and a segment starts it. Confirm node syntax on
the installed CLI first (`clay workflows nodes --help`) and never hardcode a command form.

Build the stages in `references/build-stages.md`, in order, with the edges it lists: the identity stage
first, every field stage gated on a verified identity, every comparison, routing and rule in a code
node, and the final write switched off. Announce each write to the workspace as it happens: *"I'm
creating the empty output fields you named,"* then *"I'm creating the workflow in draft, with the write
step off."* Neither changes a value on any record.

**Stamp the workflow so it can be traced back to this skill's listing.** If this `SKILL.md` carries
`marketplace_identity_schema: 1`, `marketplace_slug` and `marketplace_revision` in its frontmatter, add
one last line to the workflow's description, `Sourced from marketplace skill: <slug>@<revision>`, using
those two values. If they are absent or malformed, skip it and say *"marketplace attribution is
unavailable for this skill."* Never substitute the `name` field or a revision read from a live listing.
Say so before writing it: *"I'm writing a line into the workflow's description so it can be traced back
to the listing."* The cases for an existing description are in `references/build-stages.md`.

## Step 7: The graded loop

Each round, in this order:

1. **Write the expected results and the pass rule before the round runs.** The pass rule per field is
   the one in the rulebook. On identity the bar is **zero wrong matches**, not a pass rate. The customer
   signs the definitions, never a target number.
2. **Run the practice set twice**, writes off.
3. **Score every field: right +1, blank -1, wrong -3.** Wrong scores worse than blank because a wrong
   value spreads into segments, routing and the CRM, and a blank does not.
4. **Check the never list.** Any record that writes a stranger's data, overwrites an email, writes a
   placeholder, blanks a populated value, or carries an id no lookup returned **disqualifies the run**,
   however good its score.
5. **Check stability.** Every AI-decided field must agree across the two runs. A record that flipped
   is a finding, not noise.
6. **Check the review share against the review budget.**
7. **Send an independent audit.** A fresh-context reviewer that has not seen this build's reasoning
   gets every newly decided record with its full set of changed fields, not just the target ones, and
   the rulebook. The builder's own checker only measures what the builder thought of.

**Fix one thing per round.** A fix that improves its field and makes another worse is dropped. Three
failed rounds on the same cause means change the approach, not keep tuning it.

**When practice is clean, run the held-out set once.** Its misses move into practice, and new
look-alike records are held out in their place. The loop is done only when practice and held-out are
both clean, on 10 or more known answers.

## Step 8: One gate, carrying everything

Everything free and every test round has run. Now put one message in front of the installer:

- the scorecard for the last round, practice and held-out;
- every provisional rule, with the count of records it touches against the provisional tolerance;
- the measured cost per row, projected to the real population, **with the population printed**;
- exactly which output fields will be written, on which records, and the batch size;
- the ask: switch the write on and run the first batch.

**Name the write in the words:** *"this writes values into the output fields on these records; it is a
change to your data, not a read."* A write can cost no credits and still change thousands of records.
Then stop and wait.

**Do not ask while** a known answer is wrong on identity, a run hit the never list, a provisional rule
touches more records than the tolerance allows, or there are fewer than 10 known answers. Report which
one, and go back to the step it points at.

## Step 9: Scale in paced batches, with a canary

**Never tag records into a segment a live trigger watches**: that starts runs nobody approved.

**The first live batch carries a canary**: one known record that already had values. After the batch,
read it back. Only the named output fields changed, and nothing was blanked. If either fails, stop and
report it.

Run in batches of the size approved at the gate. Let every run in a batch finish before starting the
next, then classify each run: **failed**, **lost a step** (completed, but a step's items errored), or
**clean**. "Completed" does not mean every step succeeded. Re-run failed and lost-a-step records once.
Stop again only if a batch shows something nobody anticipated, such as a count far off the estimate or a
kind of record the rulebook does not cover.

## Step 10: Deliver, then save the rulebook

Per record, every value with its reason, its evidence, its source, and its state against the CRM:
**new**, **same**, **different** or **no value**. A re-run that finds nothing leaves an earlier value
in place and marks its state **stale**, with the reason, rather than clearing it. The review list holds
only records a person must decide, each with its review reason, and goes to the destination the
installer named.

With the delivery, the hand-off: what each field holds, what a later CRM write-back may touch, which
rules are still provisional, and the cost projected to the real population. Internal targets and
scores stay out of customer-facing documents unless the installer asks for them.

**Then offer to save the rulebook and the known answers**, in words that explain themselves:

> "Want me to save the rulebook and the known answers to files alongside this skill? They aren't part
> of the skill. They're the rules your customer signed and the records we graded on. Two reasons to
> keep them: you won't re-ask these questions on the next build, and if you hand the files to a
> teammate with the skill, it reads them and asks only what they don't cover. They stay with you,
> never submitted or published, and they hold no passwords or API keys."

## Representative output

### Rulebook excerpt

| Rule | In plain words | Source | Status |
|---|---|---|---|
| Identity | own entity on name, country and domain; a website alone never makes a match | customer, kickoff call | signed |
| Validated | identity alone; a matched record with a data gap is still validated | customer, review call | signed |
| Closed company | no Clay id when a registry, its own page or a domain-for-sale page shows it closed | builder proposal | provisional, 2% of records |
| Office count | physical offices only; stores and branches do not count | customer, field workbook | signed |
| Country | full name from the picklist, never a code | CRM field type | signed |

### Known-answer set

| Record | Set | Hard case | Expected | Tier | Where the answer came from |
|---|---|---|---|---|---|
| Northwind Traders | practice | brand sold through a reseller | own entity, Northwind Traders | gold | customer's worked example |
| Contoso GmbH | held-out | country unit of a group | unit of Contoso Group | adjudicated | annual report, URL confirmed |
| Fabrikam Holdings | practice | should be refused | no match: closed in 2024 | adjudicated | registry filing, URL confirmed |

### Method card

| Field | Rung that won | Rungs that lost, and why | Right on known answers | Cost per row | Cost per hit |
|---|---|---|---|---|---|
| Industry (theirs) | customer's own industry map | AI step with web off: 2 wrong on holding companies | 34 of 36 | 0 | 0 |
| Employee count | provider waterfall, cheapest arm first | code on record: CRM counted stores as offices | 31 of 36 | 1.2 credits | 1.4 credits |

### Scorecard, one round

| Field | Right | Blank | Wrong | Score | Never list | Stable across 2 runs |
|---|---|---|---|---|---|---|
| Identity | 35 | 1 | 0 | 34 | clean | 36 of 36 |
| Employee count | 31 | 3 | 2 | 22 | clean | 35 of 36 |
| Industry (theirs) | 34 | 2 | 0 | 32 | clean | 36 of 36 |

Review share 4.2% against a 5% budget. Held-out set not yet run, so this round is not done.

### Per-record delivery

| Record | Field | Value | State against CRM | Reason and evidence | Source |
|---|---|---|---|---|---|
| Northwind Traders | Employee count | 1,240 | different | CRM holds 3,100, which counted stores; provider count of offices only | provider waterfall |
| Contoso GmbH | Country | Germany | same | matches the registry entry | registry |
| Fabrikam Holdings | Identity | no match | no value | closed per registry filing; refused by rule | registry, URL on file |

## What good looks like

The rulebook fits on one card, every rule on it names who said it and whether it is signed, and the
customer has read it. The known answers were fixed before any paid run, include a record that should be
refused, and the build gets that record right by refusing it. The last scorecard shows zero wrong
identity matches, a clean never list, no flips between the two runs, a review share under its budget,
and a held-out set that came out as clean as practice. The canary reads back with only the named
fields changed. Every delivered value has a reason a reader can check from the row alone, and the
review list holds only records a person must decide.

A thin run looks different: a scorecard reported on practice only, a provisional rule nobody counted,
a cost projected to the sample rather than the population, or a review list padded with records the
rulebook already decides. Each of those is a run that is not done yet.

## What this skill does not claim

- Clean known answers prove the cases the customer chose, not an accuracy rate for the population.
  Grade a random sample before quoting one.
- Provider data drifts: a case that passed one day failed the next on a different provider record in a
  source build. Saved runs are replayed offline; live runs are not promised to repeat.
- Costs are measured on the test rounds and projected to the stated population. One source build first
  scaled its cost model to 21,000 records instead of 462,174, which is why the population is always
  printed.
- Billing assumptions are named, not settled: one person-finding path cost 2.60 credits per contact at
  list price and 0.78 if only hits were charged.
- The scoring weights (+1, -1, -3), the never list and the six-rung ladder come from the author's four
  builds, not from a general benchmark. An installer may change them, and the rulebook records it.
- No bar is set for fields other than identity; each one is the installer's, written in the rulebook.
- The rulebook format (a card for people plus a structured file the build reads) is the author's
  proposal; how it is stored was still an open question in the source design.
- How long the interview may run before it becomes the problem is not measured. The cap of three
  rounds is a proposal.
- How the review list reaches reviewers who cannot open shared sheets is left to the installer.
- No `(packageId, actionKey)` pair is named here on purpose. Every paid step is resolved against the
  live catalogue in Step 5, so none of them has been checked by this skill before it runs.
- The failure-mode library comes from four builds at three customers. It is a floor, not a complete
  list.
- The skill's logic came from the author's written spec and those builds, not from a build that ran; no
  machine check confirmed it.

## Rules

- **ALWAYS** put identity first, and the policy rules before any field rule.
- **ALWAYS** tag every rule with its source and status, and block the scaled run on any provisional
  rule over the tolerance.
- **ALWAYS** fix the known answers before a paid step runs, and never supply one yourself.
- **ALWAYS** run every AI-decided step twice in the test rounds, and send a record that flips to review.
- **ALWAYS** print the population a cost is projected to.
- **NEVER** treat a CRM value or a pre-linked Clay id as the answer. Each is a hint.
- **NEVER** write to the CRM, to a field another workflow owns, or to any field the installer did not
  name.
- **NEVER** write a placeholder, overwrite an email, or write a blank over a populated value.
- **NEVER** let an AI step create an id. A Clay id no lookup returned never leaves the final step.
- **NEVER** tune on the held-out set, and never grade the build against answers chosen after seeing its
  output.
- **NEVER** ask two gates where one will do, and never skip the Step 8 gate because a saved rulebook
  answered the questions.

## Worked example

Illustrative, with invented records. A contact build: about 40,000 contacts, eight fields. Step 1
finds 6% of records are placeholder contacts and 18% carry a pre-linked Clay id that disagrees with the
record's own company domain. Step 2 drafts the rulebook from two call notes and a field workbook; it
opens with identity (same person, still at this company), then the no-evidence rule (blank, never
"Not confirmed"), then the contractor and bounce rules, then the eight fields. Four questions go to the
customer in one round, each with its share: *"contractors: keep or drop? 3% of the sample."* Two come
back signed, two stay provisional.

Step 3 builds 24 known answers, 16 practice and 8 held-out, among them a contractor, a person who moved
companies, a bounced address and one placeholder that must be refused. Round one scores 14 right, 1
blank and 1 wrong on employment status in practice; the wrong one flipped between the two runs, both
times through the AI step. Round two moves employment status to a code rule over the experience dates
the provider already returned, and practice comes out clean. The held-out set misses one contact who
holds two current roles; it moves into practice, a look-alike is held out, and the next round is clean
on both. The gate shows the scorecard, the two provisional rules touching 1.1% of contacts against a 2%
tolerance, and a cost of 0.9 credits per contact across 40,000. The installer says yes; the canary reads
back clean, and the rulebook is saved for the account build next quarter.

## Don't use this for

Merging or deduplicating records in the CRM; re-parenting or rewriting a CRM hierarchy; sourcing
net-new records; a one-off fill of a few standard fields with no customer rules; or writing directly to
a CRM without a gated write-back.
