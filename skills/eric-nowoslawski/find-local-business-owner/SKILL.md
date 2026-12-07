---
name: find-local-business-owner
description: |
  Find the current owner of local US small businesses that have no professional social media presence — plumbers,
  roofers, salons, bakeries, florists, groomers, auto shops — by building a Clay workflow around one
  web-research Claygent that works down a fixed source ladder (the business's own About and Team
  pages, state business filings and their mirrors, the BBB principal line, license lookups and
  owner replies to reviews) and returns an empty answer rather than a guess. It runs on the
  installer's own OpenAI key connected in Clay by default. Point it at a list of
  businesses with a name, website, city and state; it returns each owner's full name, role, any
  co-owner, the URLs that name them, and a confidence level. Use whenever someone asks: who owns
  this business, find the owner of these local businesses, find decision makers at SMBs that are
  not on professional social media, get owner names for a list of contractors or shops, or build an owner-finder
  Claygent. Do NOT use it to find contacts at companies with a professional social media presence, to find email
  addresses or phone numbers, to score or tier accounts, or to source the list of businesses in the
  first place.
mechanism: workflow
---

# Find the owner of a local business that isn't on professional social media (work down the ladder, never guess)

**The insight: for a local business, the owner's name is usually on the open web even when no
people database has it, in the state filing, the BBB principal line or the business's About page.
A cheap Claygent that searches those sources and returns nothing rather than a guess finds most of
them (84% of verified owners, 0.1 credits per business).**

The evidence comes from the build this skill was derived from:

- **The test set.** 1,677 local businesses with no company page on professional social media, from 12 owner-run
  industries in 8 US cities. For 469 of them, two independent websites named the same current
  owner and that owner had no professional social media profile tied to the business.
- **The result.** This Claygent on gpt-6-luna found 393 of those 469 owners (84%). When it named
  someone, it named the confirmed owner 93% of the time.
- **The cost.** On Clay's own model access it used 0.10 Clay data credits and 1 action credit per
  business, and the whole 1,677 ran in under five minutes. On the author's own OpenAI key connected
  in Clay, the same Claygent used 0 Clay data credits and 1 action credit per business across 515
  businesses, and the OpenAI usage came to about $0.002 per owner found.
- **What did not make the difference.** The prompt wording. On a 515-business pilot the same model
  found 83% on a plain "find the owner" prompt and 83% to 88% on this ladder prompt. That gap is
  inside the run-to-run variation, so the ladder is shipped as good practice, not as a proven lift.

Three things follow:

- **Name the sources a person would check.** The filing, the BBB line and the About page are where
  these names live, so the prompt points the Claygent at them and tells it to keep going past the
  homepage.
- **Treat an empty answer as a result, not a failure.** "No owner found" is worth more than a
  confident wrong name.
- **This is a workflow, not a conversation.** A Claygent is a node type that only exists inside a
  Clay workflow, and a list of hundreds of businesses is more than one conversation can research
  one by one.

**Do not start a step before the steps above it have their answers.** If a declared input is
missing, ask for it — never assume a default and continue.

## Declared inputs

**Nothing here ships with a value.** Each one is the installer's, not the author's: ask for it, never
substitute a plausible default, and if an answer does not exist say which step becomes unavailable
rather than guessing. Where a default is defensible it is named below, and using it means saying so
in the output.

| Input | What the installer supplies | If it is missing |
|---|---|---|
| **The business list** | a CSV or pasted list with one row per business: a business name, a website, a city, a state, and optionally an industry | no default: there is nothing to research. Industry may be blank; the run uses "local business" in its place and says so |
| **Column mapping** | which of their columns is the name, the website, the city, the state and the industry | read the header row, show the mapping you found, and ask them to correct it. Never ask them to list their columns from memory |
| **Row id** | a column that uniquely identifies each row | none needed: number the rows 1..N and say so. The id is echoed back so results join to the input |
| **Model** | the agent model for the Claygent node | the author measured gpt-6-luna. Offer it, and if they accept without a view, say it is borrowed |
| **OpenAI key connection** | the OpenAI key they have connected in Clay, which the Claygent bills by default | list their OpenAI connections (Step 0) and show them; if there is exactly one that is not Clay-managed, propose it and ask them to confirm. If they have none, recommend connecting one in Clay's settings before running. Only if they decline does the Claygent fall back to Clay data credits, and the output says so |
| **Workflow name** | what to call the workflow this skill creates in their workspace | "Local owner finder", stated in the output |
| **Batch size** | how many rows to run before the go-ahead | 10. The author used 5 to 20 |

## What this skill touches

- **Reads** — the business list the installer supplies, the names of the OpenAI connections in their
  Clay workspace (never the keys themselves), and public web pages, which the Claygent reads while it
  researches.
- **Writes** — one new workflow (a manual trigger and one agent node), a published version of it,
  and a routine that runs it, all in the installer's own Clay workspace. Results come back as a file
  for the installer. Nothing is written to any table, Audience, CRM or other existing object. The
  Claygent's model usage bills the installer's own OpenAI key, through the connection they confirm.
- **Never** — deletes or edits any existing workflow, table or record. It never sends the
  installer's list anywhere except the workflow it built, and never contacts any business or person
  it finds.
- **Halts** — Step 3 write-approval, Step 4 sample-review, Step 4 spend-approval.

## Step 0 — Check the platform, and say where the work runs

Run `clay --version` and `clay whoami`, then `clay workflows --help` and `clay routines --help`.
Then list the workspace's OpenAI connections with `clay app-accounts list --filter type=gpt-3`
(Clay files OpenAI connections under the type `gpt-3`; `type=openai` returns nothing). Note which
ones are not Clay-managed: those are the installer's own keys.

- **If `clay` is missing or signed out,** say which, give the one command that fixes it (`clay login`
  to sign in), and stop. Do not install, upgrade or fetch anything to repair it.
- **If `clay whoami` succeeds,** name the workspace it returned and tell the installer, in two
  sentences: *"This builds one workflow in that workspace and runs a Claygent on your list, on your
  own OpenAI key; Clay charges one action credit per business and nothing else is written. Results
  come back here as a file."*
- **If they have no OpenAI connection of their own,** recommend adding their OpenAI key in Clay's
  settings before running, and say why: the model usage then goes to their own OpenAI account
  instead of Clay data credits. If they would rather not, the skill can run on Clay data credits;
  say so plainly and record it in the output.

Where the work runs matters, because that is what it costs:

- **The research runs in Clay,** one Claygent call per business. The model usage bills the
  installer's OpenAI key, and Clay bills one action credit per row.
- **Everything else is free and runs here, in the agent:** reading the list, cleaning it, building
  the workflow, and grading and joining the results.

## Step 1 — Collect the list and the mapping (do not guess)

1. **Show the shape this skill needs** as a small table: a business name, a website, a city and a
   state, plus an optional industry and an optional row id.
2. **Read the installer's header row** and match it against that shape.
3. **Show the mapping you found,** including anything you could not match.
4. **Ask only about the gaps.**

If a row has neither a website nor a business name, it cannot be researched; set it aside and report
it.

Ask for the model, the OpenAI connection to bill, the workflow name and the batch size here, all in
one message, with the defaults from the table above. Show the OpenAI connections found at Step 0 by
name and ask them to confirm which one.

## Step 2 — Free checks before anything is paid

Do these in the agent, at no cost, and report the counts:

- **Exact duplicates by website domain.** Keep the first row and research it once.
- **Websites that are directories or listings rather than the business itself** — review sites,
  marketplace and booking pages, chamber and "best of" lists, social pages. The Claygent cannot
  find one owner behind a page that lists twenty businesses. In the source build, those rows came
  back as "this is a directory, not a business". Flag them and ask whether to drop them or keep them.
- **Rows outside the US.** The source ladder is built on US state filings and the BBB. Flag these
  rows and say the skill was not measured on them.

## Step 3 — Build the workflow (a write, so ask first)

**This is a write to the installer's workspace, not a read.** Say so in those words, name exactly
what will be created (one workflow called the chosen name, one routine), and wait for a yes.

**Why a workflow and not the conversation:** the Claygent is a workflow node, and the list is too
long for the agent to research by hand.

Build it by following `references/workflow-build.md` and using the prompt and output schema in
`references/claygent-prompt.md`:

- **Confirm the node syntax first** with `clay workflows nodes create --help` on the installed CLI.
  Never trust a command form pinned in a file over the help text.
- **The topology is two nodes:** manual trigger, then the agent node, with one edge. There is no
  branch and no merge, so there is nothing to wire in parallel and nothing to deviate from.
- **Send the prompt, model and name in one call,** then the output schema in a second call.
- **Read the node back.** Every check in the read-back table in `references/workflow-build.md` must
  pass before Step 4.
- **Paste the prompt exactly as written.** It contains no angle brackets on purpose. Do not add
  any, and do not add any double-brace token beyond the five it has.
- **Publish and register the routine.**

## Step 4 — Run a small batch, then ONE gate

Run the first N rows (the batch size) as an inline routine run, and wait for it to complete. Then
read what it cost from `clay workflows analysis aggregate` for this workflow, never from the
workspace balance, which other activity also moves.

Show the installer, in one message:

- **The batch results**, as the Step 7 table: owner, role, confidence and evidence URL for each row.
- **The measured Clay cost per business,** in action credits and any data credits, and the projected
  total for the full list. On the author's own OpenAI key this was 0 data credits and 1 action credit
  per business.
- **The OpenAI cost.** Clay does not show it. Tell them to check their OpenAI usage page for the
  minutes the batch ran. The author's usage came to about $0.002 per owner found, on gpt-6-luna.
- **What the full run will write:** nothing beyond the workflow already built. Each business is one
  run of that workflow.
- **The ask:** run the remaining rows?

**Then stop and wait.** Stop a second time only if the batch shows something nobody expected, such
as most rows coming back as directories or the cost per row coming in far above the estimate.

## Step 5 — Run the rest

Write the remaining rows to a JSONL file, one `{"id": ..., "inputs": {...}}` per line, and start one
bulk routine run with `clay routines runs start workflow:WORKFLOW_ID --bulk FILE`. Poll it until it
reports complete, then download the results from `resultUrl` straight away, because the link expires
after about 15 minutes.

**If runs fail with a workspace or user credit-limit error,** stop and tell the installer. That is a
cap set in their workspace, not a fault in the skill, and failed runs of that kind billed nothing in
the source build. Re-run only the failed rows once the cap is raised.

## Step 6 — Grade each row, first match wins

Five verdicts, no sixth:

1. **`run_failed`** — the run ended in error. Record the error text.
2. **`no_owner_found`** — `owner_name` is empty.
3. **`confirmed`** — confidence is `high`: two different websites agree.
4. **`single_source`** — confidence is `medium`, or the confidence field holds anything other than
   `high`, `medium` or `low`. In the source build, about 2% of rows put the owner's name in the
   confidence field.
5. **`weak`** — confidence is `low` and a name was returned.

Never upgrade a verdict because a name looks plausible, and never merge a co-owner into the owner
field.

## Step 7 — Deliver

Return one file with one row per input business, in the input order and joined on the row id. It
carries the input columns, then:

- owner
- role
- co-owner
- evidence URLs
- confidence
- verdict

Then give a coverage line:

- how many rows were submitted, deduplicated and set aside
- how many came back in each verdict
- the credits used, read from the platform

Then say plainly what the file does not tell them (below). Offer to save their mapping and choices
in a small private file beside the skill, so the next run asks fewer questions.

The workflow stays in their workspace for the next list. If they want it gone, they delete it in
Clay themselves; this skill never deletes.

## Representative output

### Owner list

| Row | Business | City, State | Owner | Role | Co-owner | Evidence | Verdict |
|---|---|---|---|---|---|---|---|
| 1 | Brightline Plumbing | Boise, ID | Dana Whitcomb | Owner | — | the business's About page · the BBB profile | confirmed |
| 2 | Petal & Stem Florals | Tampa, FL | Maria Okonkwo | Authorized member | — | the state filing for Petal and Stem LLC | single_source |
| 3 | Northside Auto Care | Columbus, OH | — | — | — | — | no_owner_found: the site names a "family-owned" shop but no person, and no filing or BBB profile matched |
| 4 | Glow Studio | Omaha, NE | Kim Ruiz | Owner | Lee Ruiz | an owner reply to reviews, signed with a first name only, plus a local news story | weak |

Those four rows are invented. The verdicts are the only five in the file: `confirmed`, `single_source`, `weak`, `no_owner_found` and `run_failed`.

### Coverage line

250 rows submitted · 6 duplicate websites merged · 9 directory pages set aside · 235 researched →
118 confirmed, 61 single source, 12 weak, 44 no owner found, 0 failed · 235 Clay action credits and
0 data credits · model usage billed to your OpenAI key (see your OpenAI usage page).

## What this skill does not claim

- **It does not check professional social media.** A business it returns may still have an owner
  with a profile there. In the source build, about one in four confirmed owners had one.
- **It does not find emails, phone numbers or any way to contact the owner.**
- **The 84% find rate was measured only on businesses where two websites confirmed an owner.** On a
  raw list, many businesses have no owner named anywhere online, and for those the right answer is
  `no_owner_found`.
- **A `single_source` or `weak` row is unverified.** On businesses with no confirmed owner, this
  Claygent still named someone most of the time, and those names were never checked against a
  second source.
- **Results vary from run to run.** The same prompt and model found between 83% and 88% of
  confirmed owners across runs in the source build.
- **It cannot see what the OpenAI key is charged.** Clay reports only its own credits, so the
  OpenAI side comes from the installer's own OpenAI usage page. The author's figure of about $0.002
  per owner found is one account's experience.
- **The cost figures come from one workspace in November 2026.** Credit prices and the model's
  behaviour can change; the skill reads the real cost from the platform at Step 4 for that reason.
- **The prompt shipped here differs from the measured one in two ways.** Its placeholders are
  written in plain words where the source had lost them, and it carries a "no owner found is a
  success" section added later. Neither change was measured on gpt-6-luna.
- **It was measured only in the US,** on 12 owner-run industries in 16 cities.
- **No action catalogue check applies.** The skill calls no Clay action, only a Claygent node, so
  there is no provider whose retirement would break it.

## What good looks like

**A good run** returns a file with exactly one row per input business:

- **Every name has evidence.** Each returned owner carries at least one evidence URL, a
  confirmed row has two different websites, and empty names are `no_owner_found` rather than a
  first name, a business name or a manager.
- **The coverage line adds up** to the rows submitted, and the cost per business sits near the
  batch's measured figure.
- **On a list of owner-run local trades and shops,** most rows are `confirmed` or `single_source`,
  and `no_owner_found` rows are mostly businesses whose sites name nobody.

**A bad run** shows one of these patterns:

- **Many names with no evidence URL,** surnames that match the business name or domain, or
  managers and stylists labelled as owners. The prompt was changed or pasted wrong; go back to
  Step 3's read-back.
- **Many `run_failed` rows.** Usually a credit cap, or an OpenAI key that has run out of quota or
  been revoked. Errors reading "The API key is invalid" mean the connection, not the skill.
- **Mostly directories.** The list was built from listing pages, not business websites.

## Rules

- **MUST** paste the prompt verbatim from `references/claygent-prompt.md`, with no angle brackets added.
- **MUST** read the agent node back after every change and confirm all six output fields.
- **MUST** run the small batch and get the installer's go-ahead before the full run.
- **MUST** read cost from the workflow's own analysis, not the workspace balance.
- **NEVER** fill an empty owner with a guess, a first name, the business name or a name taken from
  an email address or domain.
- **MUST** bill the OpenAI connection the installer confirmed. **NEVER** pick one they did not
  confirm, and never read, print or copy the key itself.
- **NEVER** delete or edit any workflow, table or record that this skill did not just create. Don't
  delete the one it created either; the installer does that.
- **NEVER** contact any business or person found.

## Worked example

An installer pastes 40 florists and bakeries in Richmond, VA, with columns `Shop`, `Site`, `Town`
and `ST`, and no industry or id column.

1. **Mapping.** Step 1 maps `Shop` to the name, `Site` to the website, `Town` to the city and `ST`
   to the state. It numbers the rows 1 to 40, and the installer adds "florist or bakery" as the
   industry.
2. **Free checks.** Step 2 finds two duplicate websites and one link to a wedding directory, and
   the installer drops all three. That leaves 37.
3. **Build.** Step 3 asks to create "Local owner finder", gets a yes, builds it and reads the node
   back clean.
4. **Batch.** Step 4 runs 10 rows on the installer's OpenAI key: 6 confirmed, 2 single source,
   2 no owner found, at 1 Clay action credit each and 0 data credits. The installer checks their
   OpenAI usage page and approves the other 27.
5. **Full run.** Step 5 runs them in one bulk run.
6. **Delivery.** Step 7 returns 37 rows plus the three set aside, a coverage line (21 confirmed,
   7 single source, 1 weak, 8 no owner found, 37 Clay action credits), and the list
   of what the file does not claim.
