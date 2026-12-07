# Phase 1 · Find the warm accounts

Goal: learn what this CRM really holds, agree the ICP with the person (starting from their own wins), check each
play has the data it needs, then build the engine fields, the CRM-history segments and the warmth workflow.
Building creates fields, segments and a draft workflow: 0 credits, nothing runs. Read `edge-cases.md` once.

## 1. Discover (read only)

```bash
python3 <skill>/scripts/audit.py --workspace <id> --ids abm/ids.json --discover
```

It prints, from Clay calls made now: deals won, lost, open; lost in the last 12 months; open deals past their close
date; companies lost 3 to 12 months ago; close-date coverage; the lost-reason **shape** (dropdown, free text or
empty) with its values; pipelines; lifecycle values for companies and contacts; how many companies have linked
people; and a warning for a tiny or huge CRM. Show it as a short table. Do not interpret values from memory: these
are this person's own words and ids.

## 2. Suggest the ICP from their wins

```bash
python3 <skill>/scripts/audit.py --workspace <id> --ids abm/ids.json --won-profile
```

Closed-won companies by industry, size band, country and revenue band. Offer the top values as the default answers
below ("Your wins are mostly software companies with 11 to 200 people in the US, Germany and the UK. Use that as your
ICP?"), so the person confirms or edits instead of inventing.

## 3. The ICP questions, one or two at a time

Write the answers into `abm/icp.json`, using `references/templates/icp.example.json` for the shape. **The example is one
agency's ICP: never copy its values as the person's answers.** Ask:

1. **What do you sell, in one line,** and who signs the emails (name, role, how they write)? (`offer`,
   `company_name`, `sender`)
2. **Target regions** and their countries, from the won profile. (`regions`: name, points, countries; the first
   region gets the most points, for example 20, then 10.) Anything outside is not a fit.
3. **Company size**: the smallest and largest employee count. (`employees.min`, `employees.max`)
4. **Revenue floor**: below it is not a fit. (`revenue_floor`, `revenue_floor_label`)
5. **ICP lines (segments)**: up to 4, each with a name, a short description and its industries (use the exact
   industry values from the won profile or `clay audiences fields list-values industry --entity-type companies`).
   Weight each from 1.0 (best) down to about 0.8. (`segments`)
6. **Exclusions**: competitors (words in their description, and the industries they sit in), B2C, pre-revenue.
   (`exclusions`, `gates`)
7. **Revisit window**: after how many months is a "not now" worth a new look, and which lost reasons mean "not now"
   and which mean "never"? Show the reasons from step 1 and map them together:
   - dropdown: pick the values (or short words inside them) for each; (`revisit.reasons`, `lost_exclude_reasons`)
   - free text: agree short words that mark each kind, and read 5 examples back;
   - empty: ask how they record it; if nowhere, set `revisit.date_only: true` and say the window is wider.
8. **Markers** in their CRM, from the values in step 1: referral (default: deal Next step contains "intro"), past
   champion (contact lifecycle value), engaged lead (company lifecycle value), customer. HubSpot keeps these in
   Lifecycle Stage. Salesforce has no lifecycle: the customer marker is usually Account Type (mapped as
   `Lifecycle Stage`), and `value` may be a list such as `["Customer - Direct", "Customer - Channel"]`; ask which
   field, if any, marks a past champion or an engaged lead. Skip any they do not use. (`crm_markers`: `entity`,
   `field` (the ids.json key), `operator`, `value`)
9. **Proof**: one verified sentence they are happy to quote word for word, or none. (`proof`)
10. **Plays**: decided in step 5 from the coverage. (`plays`)
11. **Pilot scope** (recommended for a first run, required for a huge CRM): 10 to 50 company domains.
    (`scope_domains`)

Then the local scoring tests on their ICP (must pass 100%):
`python3 <skill>/scripts/test_scoring.py --icp abm/icp.json`

## 4. Count the CRM-history segments

```bash
python3 <skill>/scripts/build_segments.py --icp abm/icp.json --ids abm/ids.json --workspace <id> --group crm --count
```

Compare like with like. Without a pilot scope, the lost proposal count should be close to step 1's "lost in the last
12 months" minus the excluded reasons (one account can have several deals; explain any big gap). With a pilot scope,
these counts are for the pilot only: compare them with nothing from step 1, and use the whole-CRM numbers from the
coverage table in step 5 instead.

## 5. Coverage before build: which plays are worth it

```bash
python3 <skill>/scripts/audit.py --workspace <id> --ids abm/ids.json --icp abm/icp.json --coverage
```

Coverage is always measured on the **whole** CRM segment, never the pilot scope (a 10-company pilot would make every
play look thin). Per CRM segment (and so per play): eligible accounts, % with a contact who has an email, % with a lost reason or
deal description to write from (the notes proxy), and BUILD or SKIP with the reason. new_head and pre_hire need Clay
signals. The real share with CRM notes is only known by reading them (other CRMs have none): offer a sample read on up to 20 accounts
(one approved test run of a play in Phase 4 does this for free; never read notes without a yes). Recommend the plays
to build; put the agreed list in `plays`.

## 6. Build (with their go)

```bash
python3 <skill>/scripts/setup_fields.py   --icp abm/icp.json --ids abm/ids.json --workspace <id> --create
python3 <skill>/scripts/build_segments.py --icp abm/icp.json --ids abm/ids.json --workspace <id> --group crm --apply
python3 <skill>/scripts/build_workflow.py <skill>/references/templates/workflows/warmth.json --icp abm/icp.json --ids abm/ids.json --workspace <id>
```

Every object is recorded in `abm/clay-warm-abm.state.json`. A re-run updates in place. A same-name object the run
did not create is left alone and the script stops: ask the person (see `edge-cases.md`, prefix already exists).
The warmth workflow leaves out triggers for segments that were not built. It must print `"valid": true`. Not
published.

## Optional: signals (new_head, pre_hire)

Only if the person picked those plays. Signals are created **paused**, need Clay's approval for every create, resume
or pause, and bill per record checked. Read `clay signals create --help` for each type's input; watch a narrow
segment (good-fit accounts only). Never resume one without a yes and an estimate. A signal-to-intent workflow can
use `references/templates/code/signal_to_intent.py`.

## 7. Self-check, then the stop

```bash
python3 <skill>/scripts/selfcheck.py --ids abm/ids.json --icp abm/icp.json --workspace <id> --phase 1
```

Only after "SELF-CHECK CLEAN": show the ICP answers in 6 to 8 lines, each segment with its count, the plays
recommended (and skipped, with why), and the warmth workflow link. Ask: "Do these segments look right? If yes, I'll
set up scoring next (Phase 2)."
