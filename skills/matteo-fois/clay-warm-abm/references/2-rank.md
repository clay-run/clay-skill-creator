# Phase 2 · Rank

Goal: score every account in scope into one lane, P1 to P5, with one play for P1 and P2, and a one-line reason.
Building is free. The sample run spends a little and needs a yes.

## How the score works (say it in plain words when asked)

1. **Gates** (any fail = P5 Not a fit): HQ outside the target regions, revenue under the floor, smaller than the
   minimum size without proven revenue, a competitor, B2C, pre-revenue or solo. Unknown HQ is not a fail.
2. **Fit** = (50 + size points + region points) x the ICP line's weight. No ICP line = fit 0.
3. **Tier**: A 85+, B 65+, C 50+, else D. Fit 0 or unknown HQ = Review (lane P4 Enrich first).
4. **Intent**: the last signal's weight, fading to 0 over 30 days. Fresh means 30 or more.
5. **Warmth** (warmest first): referral, champion moved, lost in the revisit window, lost proposal, stalled deal,
   engaged, cold.
6. **Lanes**: tier A warm and fresh = P1 (if revenue is above the floor), A warm or fresh = P2, A neither = P3;
   B warm and fresh = P2, B one of them = P3; C both = P3; C or D with nothing = P5. Referrals are always P1. A loss
   inside the revisit window is P2 for tier A or B, with no new signal needed. A P1 or P2 without a play the person
   picked drops to P3. Customers get "Customer" and no play. An account inside its 14-day cooldown waits (Hold).
7. **Play**: the warmth itself (referral, champion moved, stalled deal, engaged), lost proposal for a revisit-window
   loss (or a plain loss with a fresh signal), else new sales leader or pre-hire when that is the fresh signal.

Lane names for people: P1 Act today, P2 Run a play, P3 Nurture, P4 Enrich first, P5 Not a fit, Waiting (a fit with
nothing to act on yet, or in cooldown), Customer.

## Steps

1. **Local tests first, 100% or stop:**
   `python3 <skill>/scripts/test_scoring.py --icp abm/icp.json`
2. **Lane segments** (free): `build_segments.py ... --group lanes --count`, then `--apply` with a go. They are:
   Scoring queue (never scored, or Rescore true), P1 Act today, one P2 per picked play, P3 Nurture, P4 Enrich
   first, P5 Not a fit, Waiting.
3. **Scoring workflow** (draft):
   `python3 <skill>/scripts/build_workflow.py <skill>/references/templates/workflows/scoring.json --icp abm/icp.json --ids abm/ids.json --workspace <id>`
   Graph: queue trigger, fit rules (free), "CRM data missing?", fit research agent (only on gaps), merge, score,
   write (sets Rescore false so the account leaves the queue). Must print `"valid": true`.
4. **Optional code check in Clay's runtime** (counts toward 10 a day): render `references/templates/code/score.py` with
   `scripts/render.py` and run `clay workflows code test --file <rendered> --inputs <one account's inputs>`.
5. **Estimate**: `clay workflows estimate-credits <scoring wf>` and `<warmth wf>`; multiply by the sample size.

## Sample run (needs a yes)

Segment triggers only fire when a record **enters** a segment, and never for records already in it. So the first
pass runs current members by hand, and **warmth must run before scoring**: scoring reads CRM Warmth, and an account
scored before its warmth exists is scored cold and parked in the wrong lane. `scripts/run_step.py` enforces this:
it refuses to score any account that is in a CRM-history segment but has no CRM Warmth yet.

```bash
python3 <skill>/scripts/run_step.py --ids abm/ids.json --icp abm/icp.json --workspace <id> --step warmth --accounts <ids> --plan
python3 <skill>/scripts/run_step.py ... --step warmth --accounts <ids> --request   # one batch of approval requests
#   ask the person once, with the estimate it printed; then, only after their yes:
python3 <skill>/scripts/run_step.py ... --approve
python3 <skill>/scripts/run_step.py ... --wait                                     # statuses and real spend
python3 <skill>/scripts/run_step.py ... --step scoring --accounts <ids> --plan     # refused if warmth is missing
#   then --request, the yes, --approve, --wait the same way
```

The manual steps below are what the script does, for reference:

1. Pick up to 10 accounts: use the pilot scope, or take 10 ids from the Scoring queue with
   `clay audiences records search-ids --entity-type companies --audience-id <queue seg> --limit 10`.
   Include a few from the CRM segments so the sample has warm accounts.
2. Ask, with names and the estimate: "Run warmth and then scoring on these 10 accounts? About <x> data credits and
   <y> actions. Nothing is published and nothing is sent."
3. On yes, warmth (always first): for each CRM segment that holds sample accounts,
   `clay workflows runs test <warmth wf> --audience-segment <crm seg> --record-ids <ids in that segment>`.
   This returns `approval_required`: follow the approval script in `safety.md`. Poll `clay workflows runs list`
   and `runs get` until they finish.
4. Then scoring: `clay workflows runs test <scoring wf> --audience-segment <queue seg> --record-ids <ids>`
   (approval again, covered by the same yes if you said both). Wait until done.
5. Read the results: `clay audiences records get --entity-type companies --ids <ids>` and show, per account:
   name, tier, warmth, lane, play, rationale. Read real spend from `runs get` and show it next to the estimate.
6. **Recheck every lane locally**: feed each account's fields to `score.py` with the local harness pattern (or
   reason it through the rules above). The lane in Clay must equal the recompute. If one differs, stop and explain.

Do not publish the warmth or scoring workflows unless the person asks. Publishing makes them fire on their own as
records enter the segments (records already inside do not fire). Publishing needs Clay's approval and a yes with the
expected volume.

## Self-check

`python3 <skill>/scripts/selfcheck.py --ids abm/ids.json --icp abm/icp.json --workspace <id> --phase 2` after the
build (and again after the sample run). Report the phase as done only after "SELF-CHECK CLEAN".

## The stop

Show the estimate you quoted, the real spend, the lane split for the sample (counts per lane from `search-count` on each lane segment) and three example
rationales (one P2, one P3 or Waiting, one P5). Ask: "Does this ranking look right for your business? If yes, I'll
build the plays next (Phase 3)."
