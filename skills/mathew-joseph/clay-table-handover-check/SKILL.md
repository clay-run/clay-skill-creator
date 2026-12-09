---
name: clay-table-handover-check
description: |
  Checks whether a Clay table is ready to hand over to the team that will run it, from the table's column setup only, never its rows, at zero credits. Finds breaks (formulas, run conditions or inputs pointing at a column that no longer exists), credit leaks (action columns with no run condition, run conditions that don't mention a required input, AI columns with no cost cap), columns on a connected account (they stop if it is the builder's personal one), and what the team needs to run the table (row sources, the columns they may type into, default models). Returns one Markdown report with a single verdict: ready to hand over, ready after fixes, or not ready. Use whenever someone asks: is my Clay table ready to hand over, audit my Clay table, check my table before a client takes it, why is my table burning credits, which columns break if I leave, review my Clay build, handover checklist for a Clay table. Do NOT use it to check whether a column's answers are correct, to estimate a table's credit spend, to fix or edit the table, or to review a Clay workflow rather than a table.
---

# Clay table handover check (read the setup, not the rows, and find what breaks when the builder leaves)

**A Clay table that works for its builder can still fail its team on the day the builder leaves.** Clay's own offboarding guide says it plainly: "Columns and workflows that run on someone's personal account stop working once that account is switched off at the provider" ([Clay docs, best practices before a member leaves your workspace](https://university.clay.com/docs/best-practices-before-a-member-leaves-your-workspace)). The same guide lists tables with auto-run and scheduled sources as handover items. None of this shows up while the builder is still there, because everything still runs. So the check has to come from the setup, before the handover, rather than from a failed run after it.

What follows from that: everything this skill needs is in the table's column configuration (each column's formula, run condition, inputs and connected account). It reads that configuration once, runs a local script over it, and never reads a row or runs a column. The cost is zero credits.

Do not start a step before the steps above it have their answers. If a declared input is missing, ask for it. Never assume a default and continue.

## Declared inputs

**Nothing here ships with a value.** Each one is the installer's: ask for it, never substitute a plausible default, and if an answer does not exist say which step becomes unavailable rather than guessing.

| Input | What the installer supplies | If it is missing |
|---|---|---|
| **The table** | the name or id of one Clay table they own | no default: there is nothing to check. List their own tables (Step 1) and ask them to pick one |
| **A signed-in Clay CLI** | `clay login` already done on this machine | no default: Step 0 stops and names the fix |
| **Who takes it over** | the person or team who will run the table after handover (a name or a role) | optional: the report is written for "the team" and says so |

## What this skill touches

- **Reads**: the column configuration of one table the installer owns, through `clay tables columns get`. The list of their own tables through `clay tables list`, filtered to tables they own.
- **Writes**: nothing in Clay. The report goes into the chat, or to a local Markdown file if the installer asks for one.
- **Never**: reads a row, runs a column, edits a setting, reconnects an account or spends a credit. The setup goes into a local file and the script reads it there; what reaches your agent's model is your table names (Step 1) and the report, which names columns and sources, never ids.
- **Halts**: none

## Step 0: check the platform works, and say where the work runs

Run `clay whoami`. If it fails, say "the Clay CLI isn't signed in here; run `clay login`, then ask again" and stop. Do not install, upgrade or fetch anything to repair it.

Tell the installer, before anything else: "This reads your table's column setup only, never its rows, and spends no credits. The checks run in a local script on this machine."

## Step 1: pick the table

If the installer named a table, find its id with `clay tables list --filter owner.id=<their user id from clay whoami>` and confirm the name back to them. If they did not, show that list (names only) and ask which one. Never use an unfiltered `clay tables list`: in a shared workspace, other people's table names can disclose customers and deals.

## Step 2: read the setup once

Run `clay tables columns get <tableId>` and write its output straight to a local file, for example `setup.json`, without printing it into the chat. This is the only call that reads the table; with `clay whoami` and the owned-tables list, that makes three read-only Clay calls in all.

## Step 3: run the checks (free, deterministic)

Run [`scripts/check_setup.py`](scripts/check_setup.py) on the saved file:

```
python3 scripts/check_setup.py setup.json --table-name "<the table's name>"
```

It is standard-library Python, reads only that file, and prints the report. The checks, in the order the report shows them:

1. **Breaks.** A formula, run condition or input that references a column id not present in the table (the column was deleted or replaced). That column errors or returns empty on every row.
2. **Credit leaks.** An action column with no run condition (nothing but its inputs decides which rows it runs on); a run condition that does not check one of the action's required inputs; an AI column (`use-ai`) with no maximum cost.
3. **On a connected account.** Every action column that uses a connected account. The setup shows that an account is attached, not whose it is, so the report tells the team where to look ("Added by" in Settings, Connections).
4. **What the team needs.** The row sources and their type (webhook, import, another table), the plain columns safe to type into, AI columns on the default model, and columns with a custom rate limit.

## Step 4: verdict, single-valued

The script sets one of three verdicts, and you report it as given:

- **NOT READY**: at least one break. Fix the breaks before anything else.
- **READY AFTER FIXES**: no breaks, but at least one credit leak or a column on a connected account.
- **READY TO HAND OVER**: none of the above found by these checks.

## Step 5: deliver

Give the installer the report. Then, in your own words, add one short paragraph for the person who takes it over, naming the two or three fixes that matter most and who should do them before handover (the builder, not the team). If the installer named who takes it over, address that person. Offer to save the report as a Markdown file next to their other handover notes.

## Representative output

### Handover report

```markdown
# Handover check: Inbound demo requests

**Verdict: NOT READY: fix the broken references first.** 10 columns, 5 of them actions (the columns that call a tool, which is where credits and rate limits go). Breaks 1 · credit leaks 3 · on a connected account 3.

## 1. Breaks (fix before anything else)

- **Push to CRM**: its run condition and its input score point at a column that no longer exists. It will error or return empty on every row.

## 2. Credit leaks

- **Enrich company** has no run condition, so nothing but its inputs decides which rows it runs on. A rerun or auto-run can spend on rows you never meant to touch. Add an 'only run if' rule that checks its input is filled and it has no answer yet.
- **Find work email**: its run condition doesn't mention its required input (Full name). Check whether rows with that input empty are skipped, and add the input to the rule if they are not.
- **Research pricing page** is an AI column with no maximum cost set. One long input can cost far more than you planned. Set a cap.

## 3. On a connected account (the handover risk)

These columns run on a connected account. If it is the builder's personal account, they stop when that person leaves or the account is switched off at the provider. Check each one in Settings, Connections (the 'Added by' column), and reconnect it with an account that stays with the team:
- Find work email
- Research pricing page
- Push to CRM

## 4. What the team needs to run it

Where the rows come from:
- Webhook: demo form (webhook)

Plain columns with no formula (safe for the team to type into or import to): Sales notes

AI columns using the default model (say which model the team should expect): Research pricing page

## 5. Not checked from setup alone

- Whether the table has auto-run turned on, and any scheduled sources or signals (Clay lists these as handover items too).
- Whether a connected account is personal or shared: check 'Added by' in Settings, Connections.
- Whether any column's output is right. This reads the setup, never a row.
```

### Note for the person taking it over

Before Priya takes this table over, the builder should do three things: point "Push to CRM" at the new score column (it currently points at one that was deleted, so it errors or sends nothing), add "only run if the domain is filled" to "Enrich company", and reconnect the three connected columns with team accounts if they are the builder's personal ones. The other two flags (a cost cap on Research pricing page, and Full name in Find work email's rule) are worth doing too, but they don't block the handover.

## What this skill does not claim

- It reads the setup, never a row, so it cannot tell whether any column's answers are right.
- It cannot see whether a connected account is personal or shared; it only shows that one is attached.
- It cannot see auto-run, scheduled sources or signals from the column setup; it lists them for a manual check.
- "Its run condition doesn't mention its required input" is a text check: a condition that guards the input indirectly (through another column) is reported anyway, so read each one before changing it.
- A reference to a column that no longer exists is judged against this table only; it has not been tested on references to other tables.
- It does not estimate credit spend; it names where spend can leak.
- Before release it was run read-only on the setups of the author's own live tables and on a set of malformed test files. That is a working test of the script, not a measured rate of how often these problems occur.

## What good looks like

A good run ends with one verdict, every finding naming a column by its name (never an id), each fix said in one sentence the builder can act on, and a short note the person taking over can read without opening Clay. A table that passes gets "READY TO HAND OVER" and the three manual checks in "Not checked from setup alone". It doesn't get a list of everything that was fine.

## Rules

- Read the setup once; never call `clay tables rows`, never run, edit or rerun a column.
- Only tables the installer owns; list with the owner filter, never an unfiltered list.
- Report column names, never column, table, account or workspace ids.
- If the script finds no columns, say the setup could not be read and stop; never guess the table's structure.

## Worked example

A RevOps lead asks: "Is my Inbound demo requests table ready to hand to Priya on the sales team?" The agent runs `clay whoami`, finds the table in their owned list, confirms the name, reads its setup once, runs the script, and returns the report above with the verdict NOT READY: a CRM push points at a deleted score column. It then writes the three-fix note addressed to Priya. Total Clay calls: three reads. Credits spent: none.
