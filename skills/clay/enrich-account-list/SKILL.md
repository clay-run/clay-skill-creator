---
name: enrich-account-list
description: |
  Enrich a list of accounts with validated firmographics using Clay — industry,
  headcount, revenue, HQ, founded — one clean row per company, from a CSV or CRM
  export of domains or names. Use whenever someone asks: enrich our accounts, fill
  in firmographics on this list, add industry and employee count to these
  companies, enrich our CRM account records, or build account intelligence on a
  known list. It validates identity FIRST (a
  wrong domain makes every field describe the wrong company), enriches once per
  unique domain, parses what actually comes back (headcount bands, not numbers),
  and reports unknowns as unknowns — never zeros. Do NOT use it to resolve messy
  names to domains (resolve-company-domain — it hands off), to score the enriched
  accounts (score-inbound-leads), to detect tech stacks (detect-tech-stack), to
  watch for signals (monitor-buying-signals), or to source the list
  (build-prospect-list). Built on the managed Enrich Company function behind
  identity validation and deterministic normalization.
category: enrich
personas: [revops, gtm-engineer]
mechanism: functions
touches: read-only
keywords: []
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

# Enrich an account list

The insight: **the enrichment call is the easy 10% — identity before it and
interpretation after it decide whether the output is intelligence or noise.**
Enrichment matches an ENTITY, not a live business: a stale domain enriches fine on
last-known data, a wrong domain enriches a stranger, and the payload lies politely —
headcount arrives as a band string that parses to garbage in comparisons, and
missing fields read as empty rather than unknown. So this skill validates identity
first on every row (never trusting CRM fields that "look populated"), enriches once
per unique domain, and normalizes the output into values a formula can trust —
with `unknown` as a first-class state, never a silent zero.

## Declared inputs

**Nothing here ships with a value.** Each one is the installer's, not the author's: ask for it, never
substitute a plausible default, and where an answer does not exist say which step becomes unavailable
rather than guessing. Where a default IS defensible it is named below, and using it means saying so in
the output.

| Input | What the installer supplies | If it is missing |
|---|---|---|
| **The list** | a CSV or CRM export with at least one domain **or** company-name column | no default. Existing industry and headcount columns are stale claims, kept as reference only |
| **The fields they need** | industry, headcount, revenue, HQ country, founded | ask. Tech stack, signals and scores belong to named sibling skills — say so rather than swelling scope |
| **Cost ceiling** | credits | dedupe to unique domains first, state lookups × declared cost plus resolution for name-only rows, then wait |

**If an answer sheet is present beside this skill, load it and ask only for what it does not cover.**
A partial sheet is normal; a value it is missing gets asked for on its own rather than restarting the
interview. **Say which values came from the sheet** before using them — a sheet applied silently is a
wrong field nobody catches. **If there is no sheet, say nothing about sheets** — the check is a file
lookup, not a question, so run the interview as though the feature did not exist rather than reporting
an absence. At delivery, offer to save the answers back (identifiers only — never a token or a
password), private and never published — and phrase the offer so it explains itself: *"want me to save
your answers to a file, so the next person on your team doesn't have to answer these again?"*

## What this skill touches

- **Reads** — the account list you supply and the fields you ask for, via Clay enrichment.
- **Writes** — nothing. The deliverable is handed back to you.
- **Never** — writes back to the CRM, or enriches a name the resolver flagged ambiguous or acquired.
- **Halts** — Step 1 spend-approval.

## Step 0 — Verify Clay is working

Run `clay whoami; echo "exit_code=$?"`. If it fails or Clay tools are missing, run
the Clay plugin's `setup` skill, restart if it says to, and re-run this skill. Tell
the user which workspace you're in. Confirm the managed **Enrich Company** function
exists (`clay routines get`) and read its declared cost.

## Step 1 — Scope (interview; do not guess)

1. **The list** — CSV/CRM export; minimum one domain OR company-name column. Extra
   fields (old industry, old headcount) are stale claims, kept as reference only.
2. **The fields they need** — this skill's core: industry, headcount (band +
   ordinal), revenue, HQ country, founded. Tech stack, signals, scores → named
   sibling skills; say so instead of swelling scope.
3. **Cost + cap**: dedupe to unique domains first, state lookups × declared cost
   (+ resolution cost for name-only rows), get approval.

## Step 2 — Identity first (always, every row)

- **Dedupe to unique companies** before any spend (47 contacts at one account =
  one enrichment). Normalize domains public-suffix-aware before comparing.
- **Name-only rows** → hand off to resolve-company-domain (its verdicts flow back:
  `resolved` rows proceed; `ambiguous`/`not_found`/`acquired` rows land in the
  output with that status — never enriched on a guess).
- **Domain rows** → the free liveness screen (DNS + the probe whose error channel
  names the status): dead domains get `status: dead-domain` — and remember the
  trap the hard way taught: **a dead or acquired company still enriches fine on
  last-known data**; enrichment presence is never liveness evidence. Never skip
  identity because CRM fields look populated — they are frequently stale, wrong,
  or redirected.

## Step 3 — Enrich once per unique domain

Managed **Enrich Company** (`Company Identifier` → record, ~1 credit/domain), CLI
envelope + gating rules in `references/enrichment-mechanics.md`. Gate on actual
payload values, never run status (complete + empty is the routine miss shape) — an
empty payload is an honest `not_enriched` row, not a retry loop.

## Step 4 — Normalize what actually came back (free, deterministic)

- **Headcount is a band string** ("1,001-5,000 employees") — emit BOTH the raw band
  and a parsed ordinal/midpoint; unparseable → `unknown`, visibly. Never let a band
  string touch a numeric comparison (parseInt reads it as 1, silently).
- **Missing ≠ zero**: absent revenue/founded/industry → `unknown`, a first-class
  value downstream formulas must handle; a row of unknowns is still an enriched
  identity.
- **Cross-check identity in the payload**: the record's `website` (never its
  `domain` field, which can echo a link-shortener) should agree with the input
  domain — a mismatch flags possible wrong-entity resolution, routed to review,
  never silently kept.
- **Freshness honesty**: enrichment data is last-known, not live — carry the
  enriched-at date; on accounts where currency matters (the user says "current
  headcount"), say the data is as-of, not real-time.

## Step 5 — Deliver

One row per unique company: `input identity · resolved/validated domain · status
(enriched / not_enriched / dead-domain / ambiguous / acquired) · industry ·
headcount band + ordinal · revenue · HQ country · founded · enriched-at ·
identity-mismatch flag`, joined back to the input rows (contacts inherit their
account's enrichment). Summary: rows in, unique companies, enriched %, honest
not-founds, unknowns per field, credits measured vs declared. Every input row lands
somewhere — silent drops are the cardinal sin.

## Representative output

Invented rows. Four of them, because the statuses are the point: a clean row, the honest
residue, a flagged identity, and a domain that never resolved.

### Enriched account table

| Input identity | Resolved domain | Status | Industry | Headcount band | Ord | Revenue | HQ | Founded | Enriched-at | Identity mismatch |
|---|---|---|---|---|---|---|---|---|---|---|
| `northwind.example` | northwind.example | enriched | Logistics and Supply Chain | 201-500 employees | 4 | 25M-75M | US | 2014 | 2026-03-02 | — |
| `Contoso Analytics` | contoso.example | enriched | unknown | 51-200 employees | 3 | unknown | DE | unknown | 2026-02-27 | — |
| `fabrikam.example` | fabrikam.example | enriched | Software Development | 1,001-5,000 employees | 6 | 200M-500M | US | 2009 | 2026-03-01 | **flagged** — payload `website` reads `fabrikam-group.example`, review before use |
| `Adventure Works` | — | ambiguous | — | — | — | — | — | — | — | — |

### Coverage summary

6 input rows → 4 unique companies (2 duplicate-account rows join back) · 3
enriched · 1 ambiguous, not enriched · unknowns: industry 1, revenue 1, founded 1 · identity
mismatches 1 of 3 · credits 3 declared, 3 measured.

Three things this table is showing on purpose. The **unknown** column has content — on a real
list a 100% fill rate means something invented values. The **ordinal** sits beside the band so
downstream scoring never parses `"51-200 employees"` as the number 1. And the **flagged** row is
delivered rather than dropped: a wrong-entity match is silent by design, and the cross-check is
the only thing that makes it visible.

## What good looks like

- **Company spend = unique-domain count**, never row count.
- **The unknown column has content on real lists** — a 100% fill rate on messy CRM
  data means something invented values; unknowns are the honest residue.
- **Band strings never meet comparisons raw** — the ordinal column exists so
  downstream scoring (a sibling skill) can gate deterministically.
- **Identity mismatches surface** — the wrong-entity failure is silent by design;
  the cross-check is what makes it visible.
- The common mistake: enriching the raw list. Identity validation and dedupe are
  free; a wrong-company enrichment costs a credit AND poisons every downstream use.

## Rules

- MUST dedupe to unique companies and get cost approval before any spend; MUST
  validate identity on every row — no exceptions for populated-looking CRM fields.
- MUST gate on payload values, never run status; empty payload → honest
  `not_enriched`.
- MUST emit unknowns as unknowns and bands as band+ordinal; NEVER let unparseable
  values flow into comparisons or read enrichment presence as liveness.
- NEVER enrich a name the resolver flagged ambiguous/acquired; NEVER write back to
  a CRM — delivery is a table/CSV; writeback is the user's move.
- Depth beyond firmographics (tech stack, signals, scoring) → hand off to the named
  sibling skill.

## Worked example

Ask: "Enrich our 120-row account export — industry, size, revenue."
Identity: 120 rows → 74 unique companies (46 duplicate-account rows join back
later); 61 have domains, 13 name-only → resolver handoff returns 9 resolved, 2
ambiguous, 1 not_found, 1 acquired (flagged, not enriched). Liveness screen kills 2
dead domains free. Cost stated: 68 enrichments × ~1 credit, approved. Enrichment:
64 return payloads; 4 come back empty → `not_enriched`. Normalization: 61 industries
fill; headcount bands parse on 58 (6 unknowns visible); one payload's website
disagrees with the input domain → identity-mismatch flag for review. Delivered: 74
company rows joined to 120 input rows · 64 enriched · honest states on the rest ·
68 credits measured vs 68 declared.
