---
name: dynamic-lead-scoring
description: |
  Builds a dynamic lead score on Clay Audiences with the Clay CLI: fit (who the person is) plus intent (what they did), where every signal loses half its value after a number of days you set from your own sales cycle. The score can be replayed on any date to explain it, never counts the same event twice, and saves today's score, band and plain-language reasons on the person, ready for routing. It interviews you about your business first (what you sell, who signs, how long deals take, which signals you'd call first) and turns your priorities into the weights, so the score reflects your sales motion, not a generic one. Use whenever someone asks: build a lead score in Clay, score my leads from their activity, make old signals count less, why is this lead still at the top of the queue, add signal decay to lead scoring, explain a lead's score. Do NOT use it to find new leads, to enrich people or companies, to score accounts rather than people, or to send anything to a lead.
---

# Dynamic lead scoring (signals fade at the speed of your sales cycle)

**A score that only goes up is wrong two weeks later.** A demo, a pricing-page visit and a LinkedIn like are all worth something on the day they happen, and each is worth less every day after, at its own speed: a pricing visit is cold within a week, a job change stays relevant for months. A score built as a running total keeps quiet leads at the top of the queue, so reps call the people who were interested, not the ones who are.

In the reference dataset this skill was built on (fictional, see the worked example), one lead scores 94 on December 1 after a demo, two pricing visits and an email reply, then goes silent. With no decay she stays at 94 forever. With decay she is at 58 on December 15 and 46 on December 29, and another lead who changed jobs on December 8 rises from 15 to 91 and takes her place in the AE queue. Same events, same weights: only the date changed.

So the score here is two parts with different behaviour:

- **Fit**, from fields on the person and their company. It is where every lead starts and it only changes when the data changes.
- **Intent**, the sum of the lead's signals, each worth `points × 0.5^(age in days ÷ half-life)` on the scoring date.

## Declared inputs

| Input | What it is | If it is missing |
|---|---|---|
| A Clay workspace with Audiences | People records with activity (events, emails, meetings, calls) attached | The skill does not run |
| The Clay CLI, signed in | `clay --version` works and `clay audiences fields list --entity-type people` answers | Install and sign in first; the skill does not run |
| The people to score | One record id to start, then a saved Audiences segment for everyone | Start with one person you know well |
| Your business context | What you sell, who signs, your sales cycle, what usually happens before a deal | Collected in Step 1. Every weight is derived from it |
| Your signals | Which activities count, ranked by how much they matter to you, and how long each stays meaningful | Collected in Step 1 as a ranking; the skill proposes points and half-lives and you correct them. Never guessed |
| Your fit rules | Which person or company fields describe your ideal buyer, ranked, and whether fit or activity should win | Collected in Step 1. Fit can be zero, but then the score is intent only |
| Score bands | Names and thresholds, sized to how many leads your team can work each week | Collected in Step 1. No default: the score step refuses to run without bands |

## What this skill touches

- **Reads** — Audiences people, their companies and their activity, in your own workspace.
- **Writes** — one new workflow ("Lead score" by default), four new people fields if they don't exist yet (score, band, reasons, scored on), and those four fields on each person scored with today's date.
- **Never** — deletes a record or an activity, changes any field other than the four score fields, publishes the workflow, approves a Clay approval request on the user's behalf, or sends data outside your Clay workspace.
- **Halts** — Step 1 other, Step 4 write-approval.

## Step 0 — Check the platform, and say where the work runs

Tell the user, in one sentence: "This reads your Audiences people, companies and activity, and writes one new workflow plus four score fields on the people you score."

**First, find this skill's own files.** This SKILL.md comes with a `scripts/` folder (the score code step, the step templates and a small filler), and every command below calls them through its absolute path, so they work from whatever folder you are in. Set `SKILL` to the absolute path of the folder this SKILL.md is in, say it to the user once, and check the files are there:

```
SKILL="<absolute path of the folder holding this SKILL.md>"
ls "$SKILL/scripts/score_node.py" "$SKILL/scripts/fill.py" "$SKILL/scripts/templates/"
```

If any is missing, stop: only the SKILL.md was copied. Tell the user to install the whole skill (the install command on its marketplace page, or the full package unzipped into their skills folder) and start again. Never rewrite a missing script from memory: the code and templates are the tested part of this skill.

1. `clay --version` and `clay audiences fields list --entity-type people | jq -r '.data[].name'`. If either fails, stop: the user needs the CLI installed and signed in to the right workspace.
2. Find what activity exists. Pick two or three people the user knows well and run `clay audiences activities list --entity-type people --entity-ids <ids> --until <a date far enough ahead to include everything>`. Note each activity's type (`event`, `email`, `meeting`, `call`), its title and its metadata keys. These are the only things a signal can be recognized by. The CLI shows metadata keys straight under `data`; inside a workflow the same keys arrive under `data.metadata`. The code reads both.

Where the work runs: the score is computed in a workflow code step and the data comes from Audiences actions. In the reference workspace a scoring run cost 0 credits; check the estimate Clay shows on the first run in yours.

## Step 1 — Learn what matters in their business, then turn it into numbers (interview; do not guess)

The scoring logic is in this skill. What counts, and how much, belongs to the user: it depends on what they sell, who signs and how long they take to decide. So ask about **priorities and context**, not about points. Propose the numbers yourself from their answers, show why, and let them correct you. Most people can't say "a demo is worth 20 points with a 14-day half-life" cold; everyone can say "a demo matters more than a LinkedIn like, and it stays relevant for a few weeks".

Make a working folder outside the skill and copy [scripts/score_node.py](scripts/score_node.py) into it, so the skill's own file stays a clean template. Its `CONFIG` block is empty on purpose: the step refuses to run until it holds the user's answers.

```
WORK=$(mktemp -d) && cp "$SKILL/scripts/score_node.py" "$WORK/score_node.py"
```

Ask one topic at a time and wait for each answer. Write every answer down: each number later in this step must trace back to one.

**If the user won't do the interview** ("just use the standard weights", "you pick, you're the expert"): say once, plainly, that there is no standard lead score, and that copied or guessed weights produce a score that looks right and puts the wrong people at the top. Then offer the short version, in one message:

1. Roughly how long is a deal, first real conversation to signature?
2. Which titles sign?
3. Rank the activity from Step 0, best first, with "days", "weeks" or "months" next to each, leaving out what should count for nothing.
4. How many new leads a week can the people on the top band really work?

These four answers are the minimum. From them you can propose everything else: the signal numbers (question 3 below), fit from the signers' titles only, worth 20 (other fit rules stay out until the user names them, and keeping fit small lets activity decide), buyers from question 2, bands sized to question 4. In the readback, say which values came from a default rather than an answer (the 30% non-buyer share, the 20 fit points, the band names). If the user declines the short version too, **stop**: do not draft numbers of your own, do not use the example values, and do not build. Say the score can be built as soon as they have those four answers.

1. **Their business.** Ask:
   - What do you sell, and to whom?
   - How long is a typical sales cycle, from the first real conversation to a signature (in days or weeks)?
   - Who signs (titles), and who influences the decision but can't sign?
   - What usually happens in the two or three weeks before someone buys? (For example: a demo, then pricing visits, then a reply looping in finance.) This is their **buying pattern**.
   - Who will act on the score: SDRs, AEs, marketing, customer success?

2. **Rank the signals.** Show the activity found in Step 0 as a short list (type, title, how many records have it). Ask the user to keep the ones that mean something and **rank them**: "If two leads each did one of these yesterday, which one would you call first?" Ask whether any activity should count for nothing (newsletter opens, unsubscribes). Then, for each kept signal: "How long does it stay meaningful: a few days, a few weeks, or a few months?" For each, agree how to recognize it: a `type`, a word in the title, or a metadata value seen in Step 0.

3. **Propose the signal numbers.** Turn the ranking into points and the "how long" into a half-life:
   - Points follow the rank: the top signal gets about 30, the next ones step down (25, 20, 15, 10, 5). Two signals get the same points only when the user ranked them as equal.
   - Half-life: "a few days" is 5 to 10 days, "a few weeks" 14 to 21, "a few months" 45 to 60. Never longer than their sales cycle.
   - Check the proposal against the buying pattern from question 1: that combination, fresh, from a good-fit buyer, must land in the top band. If it doesn't, raise the signals in it, and say so.

   Show the proposal as a table with a **"why" column in the user's own words** ("ranked first: a demo is where deals start", "stays a few weeks: decisions take a month"). Ask: "Does anything feel too high or too low for your business?" Adjust until they say yes.

4. **Fit.** Ask: "Describe a lead who is a perfect fit: role, company size, stage, location, industry." Then "Which of these matters most?" Turn the order into points the same way, using the field **display names** exactly as `clay audiences fields list` shows them. Before writing a rule, look at how the field is stored on the Step 0 people (`clay audiences records get --entity-type people --ids <ids>`, and the same for their companies): a size rule needs a plain number, so an `Employee count` stored as "201-500" never matches `between`; a country rule needs the spelling actually used ("US", "USA" or "United States"). Title words match whole words only, so "coo" matches "COO" and not "Coordinator". When a person field and a company field share a name (often `City`), the person's value is used if it is set.

   Then ask the balance question: "A perfect-fit lead who has done nothing, and a poor-fit lead who is very active: who should a rep call first?" If fit wins, fit can total up to 50. If activity wins, cap fit at 30. If they can't choose, use 40. Above 50, fit alone would put silent leads in the top band.

5. **Who can buy (optional).** From the signers named in question 1, propose the title words of people who can buy. Ask how much activity from everyone else should count: by default 30% (`NON_BUYER_FACTOR`). This is the fix for the lead who clicks everything and can't sign: without it, a consultant's ten LinkedIn likes outrank a buyer's demo.

6. **Company-level signals (optional).** Ask whether a number on the company record shows intent, for example active users of their free plan. If so: points per unit, a maximum, and which titles it applies to.

7. **Job changes (optional).** If job-change events carry the previous title or company size in their metadata, map them in `JOB_CHANGE` so replaying a date before the move judges the old job. Before the move they didn't work at the new company yet, so company-level signals don't count on those replays.

8. **Bands, from capacity.** Ask who acts on each band and what they do. Then: "How many new leads a week can the people on the top band really work?" Propose the bands (for example "Route to AE", "Nurture", "Hold", the last starting at 0) and thresholds. Note the weekly capacity: Step 6 checks the top band against it.

**Example values, only if the user asks for one.** These come from one fictional help-desk company (the worked example). They show the shape of an answer; they are not a benchmark and not a default. Never write them into `CONFIG` unless the user has ranked their own signals and chosen to keep these numbers.

| Signal | Points | Half-life (days) |
|---|---|---|
| Job change into a buying role | 30 | 45 |
| Demo attended | 20 | 14 |
| Pricing page visit | 20 | 7 |
| Hit a free plan limit | 16 | 10 |
| Email reply | 14 | 10 |
| Social engagement | 8 | 14 |
| Product active | 5 | 7 |

Write the answers into the `CONFIG` block of the working copy. Read the finished `CONFIG` back to the user as a plain-language table (signal, points, half-life, why; fit rule, points; buyers; bands), mark every value that came from a default rather than one of their answers, and wait for their yes. This is the Step 1 halt.

## Step 2 — Decide the save rule

The score is saved only when the scoring date is **today** (UTC). Any other date is a replay: computed and shown, never written. This is what makes it safe to explain a score ("what was she at on the 1st?") and to rehearse future dates without touching the CRM. Tell the user this once; it is not configurable in this skill.

## Step 3 — Free checks before anything is written

1. The working copy must compile, and must not raise "CONFIG is not filled in" (that means Step 1 wasn't written into it):
   ```
   python3 -m py_compile "$WORK/score_node.py"
   ```
2. Check every signal is recognized, one signal at a time (the reasons line shows only the top four): for each signal, run Clay's sandbox on a hand-written input holding just one event of that kind and check its label appears in `reasons`:
   ```
   clay workflows code test --file "$WORK/score_node.py" --inputs <input file>
   ```
   Then run once with `as_of` left out: it must not fail, and `save` must be true. The input has `as_of`, `person` (display-name keys), `company` (a list with one `{"fields": …}`) and `events` (keys are activity types, each a list of `{"eventId", "activityTime", "data": {"title", "metadata"}}`).

## Step 4 — One gate: the fields, the workflow, the first run

Show the user, in one message, then wait for their yes (the Step 4 halt):

- the four people fields that will be created if missing, with their names and types: score (number), band (text), reasons (text), scored on (date);
- the workflow that will be created, and its six steps;
- that the first run will be on one person they name, and that Clay will hold it for their approval.

## Step 5 — Build

Every script is called through `$SKILL` (Step 0), so run from any folder; the filled templates go to the working folder.

1. Create the four fields if missing: `clay audiences fields create --entity-type people --name "<name>" --data-type <number|text|text|date>`. Note each id (F_SCORE, F_BAND, F_REASONS, F_SCORED_ON).
2. `clay workflows create --name "Lead score"` → W. Then the trigger, with `as_of` optional (empty means now):
   `clay workflows triggers create W --input '{"triggerType":"manual","inputSchema":{"type":"object","properties":{"record_id":{"type":"string"},"as_of":{"type":"string"}},"required":["record_id"]}}'` → its `workflowNodeId` is TRIGGER.
3. Create the six steps in order with [scripts/fill.py](scripts/fill.py), which fills the ids and embeds the code. Check each create returns a `nodeId` before the next:
   - [scripts/templates/1_read_events.json](scripts/templates/1_read_events.json) `TRIGGER=` → EVENTS
   - [scripts/templates/2_look_up_person.json](scripts/templates/2_look_up_person.json) `TRIGGER= EVENTS=` → PERSON
   - [scripts/templates/3_look_up_company.json](scripts/templates/3_look_up_company.json) `PERSON=` → COMPANY
   - [scripts/templates/4_score.json](scripts/templates/4_score.json) `TRIGGER= EVENTS= PERSON= COMPANY=` plus the override that embeds your configured copy (below) → SCORE
   - [scripts/templates/5_todays_score.json](scripts/templates/5_todays_score.json) `SCORE=` → CHECK
   - [scripts/templates/6_save_score.json](scripts/templates/6_save_score.json) `TRIGGER= SCORE= CHECK= F_SCORE= F_BAND= F_REASONS= F_SCORED_ON=`

   Each one, and for the score step add the override at the end:
   ```
   python3 "$SKILL/scripts/fill.py" "$SKILL/scripts/templates/<template>" KEY=id … > "$WORK/step.json" && clay workflows nodes create W --input "$WORK/step.json"
   python3 "$SKILL/scripts/fill.py" "$SKILL/scripts/templates/4_score.json" TRIGGER=… EVENTS=… PERSON=… COMPANY=… score_node.py="$WORK/score_node.py" > "$WORK/step.json"
   ```
4. `clay workflows graph validate W` must say `"valid": true`.

## Step 6 — Run, replay, and give one verdict

1. Score the first person with today's date: `clay workflows runs test W --inputs '{"record_id":"<id>"}'`. A new workflow's first run returns `approval_required`: that is Clay holding it for a human, not a failure. Never approve it yourself. Show the user the exact command from `.error.details.actionApprovalRequestId` in its own code block, `clay approvals approve <request id>`, and say that adding `--always-allow` lets later runs of this workflow go through without asking. Approving starts the run.
2. Read the result: `clay workflows runs steps W <runId>`, the step named "Score the lead", `stepOutputs`: score, band, reasons.
3. Replay the same person on two other dates (30 days ago, 14 days ahead) with `"as_of"`. These don't save. Show the three scores side by side.
4. Score four or five more people the user knows. Ask: "Is this the order your reps would call them in?" If not, ask which lead is too high or too low and which signal they think is to blame, and adjust that one number in `CONFIG` (then rebuild the score step and re-run).
5. **Optional, and worth it: check against their own deals.** Ask for three recent wins and three recent losses or no-decisions (record ids, with the date each closed). Replay each with `"as_of"` 14 days before it closed. Replays never save, so this is safe. Wins should score above losses. If a loss outranks a win, show the reasons line of both and ask the user which signal is overweighted, then adjust it.
6. The verdict is single-valued: **keep the weights** or **adjust them** (back to Step 1 for the signal or band named, then re-run).

## Step 7 — Deliver

Give the user the workflow URL, the final `CONFIG` as a table, and the scores from Step 6. Then say what comes next, without doing it: run the workflow every day over a segment so scores stay current (a scheduled Audiences trigger on that segment), and route on the band (a segment on "band = your top band" that triggers a routing workflow). After the first daily run over the segment, compare how many people land in the top band each week with the capacity from Step 1: if it's far above, raise the top threshold; if it's empty, lower it.

## Representative output

Two things the user gets, shown on the reference dataset (fictional people).

### Scores for three leads on the same day

```
Priya Lindqvale   91  Route to AE  Fit 40. Job change +27 (Dec 8), Pricing visit +18 (Dec 14), Social engagement +6 (Dec 10)
Dana Okorro       58  Nurture      Fit 40. Demo +6 (Nov 19), Email reply +5 (Nov 30), Pricing visit +5 (Dec 1), Pricing visit +3 (Nov 25)
Jules Marchetto   39  Hold         Fit 20. Pricing visit +15 (Dec 12), Pricing visit +11 (Dec 9), Social engagement +8 (Dec 14), Social engagement +7 (Dec 13). Not a buyer: activity counted at 30%
```

### One lead replayed on three dates

```
Dana Okorro
  Dec 1   94  Route to AE   (not saved: replay)
  Dec 15  58  Nurture       (saved: today)
  Dec 29  46  Nurture       (not saved: replay)
```

Saved on the person: score `58`, band `Nurture`, reasons as above, scored on `2026-12-15`.

## Clay actions used

All three are Clay's own Audiences actions; in the reference workspace none of them used credits.

- Read the lead's activity: `get-audiences-activity`, package `b1ab3d5d-b0db-4b30-9251-3f32d8b103c1`
- Look up the person and their company: `lookup-in-audiences`, package `b1ab3d5d-b0db-4b30-9251-3f32d8b103c1`
- Save the score: `upsert-audiences-record`, package `b1ab3d5d-b0db-4b30-9251-3f32d8b103c1`

## What this skill does not claim

- Turning a ranking into points and "a few weeks" into a half-life is a starting heuristic, corrected by the user and, if they run it, by the check on past deals in Step 6. Nothing here measures the weights against conversions at scale.
- The example values come from one fictional company's sales motion; they are not a benchmark.
- It was built and run end to end in one Clay workspace on a 48-person reference dataset; it has not been run on a production CRM.
- It scores people, not accounts; company data only feeds fit and company-level signals. So a deal driven by someone who can't sign (a payroll manager, an analyst) rarely reaches the top band on that person's score alone: the signer's own activity has to show up.
- Everyone outside the buyer titles shares one reduced share (`NON_BUYER_FACTOR`); a different share per title is not supported without changing the code below `CONFIG`.
- Scheduling the daily run and routing on the band are described in Step 7 but not built by this skill.
- A signal is only as good as its recognition rule: an activity whose type, title and metadata don't match any rule is silently not counted, which is why Step 3 checks every signal.
- Without `JOB_CHANGE` configured, replaying a date before a job change judges the person by their current job.
- The save rule uses UTC dates, so a run just after midnight UTC saves under the new day.

## What good looks like

- Every signal the user named is recognized in its own Step 3 sandbox run.
- A lead who went quiet loses band on a replay 14 days ahead; a lead with fresh activity holds it.
- The reasons line lets a rep see why without opening anything else.
- Re-running the same person on the same day gives the same score, and `duplicates_ignored` counts any event that arrived twice.

## Rules

- Never rewrite or approximate a missing script or template: install the whole skill.
- Never guess a weight, a half-life or a field name: ask, or read it from the workspace.
- Ask about priorities and context, not points: the user ranks, the skill proposes the numbers, the user corrects them. Every number must trace back to an answer.
- Never use the example values as the answer. Show them only if the user asks for an example.
- Never fill `CONFIG` with your own guesses because the user won't answer. Offer the four-question short version; if they decline it too, stop.
- Never approve a Clay approval request; give the user the command.
- Never write to any field other than the four score fields.
- Always pass the scoring date explicitly when replaying; leave it empty only for "now".

## Worked example

A help-desk company selling to startups scores four leads on December 15:

- **Dana**, Head of Support, was hot on December 1 (demo, two pricing visits, an email reply saying she'd forward it to her CFO), then silent. A running total keeps her on top; with decay she is at 58 and drops to Nurture.
- **Priya**, VP Operations, said no in April because she had no budget, then changed jobs on December 8 and visited pricing on December 14: 91, Route to AE. Replayed on December 1, before the move, she scores 15, because `JOB_CHANGE` judges her old role.
- **Jules**, a freelance consultant, likes every post and visits pricing twice. Without a buyer rule he scores 82 and lands in an AE's queue; with `BUYER_TITLES` set he is at 39, and the reasons say why.
- **Tomas** looks cold at 16 because his activity is split across three records. The score is only as good as the matching behind it, which this skill does not do.
