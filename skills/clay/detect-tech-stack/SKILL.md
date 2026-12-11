---
name: detect-tech-stack
description: |
  Detect the technologies a company runs on its website — CMS, ecommerce platform,
  analytics, chat, marketing and ad tools — from a domain, using Clay's managed Website
  Technology Stack function. Use whenever someone asks: what tech stack does this company
  use, do they run Shopify or HubSpot or Marketo, detect technologies on this domain, get
  technographics for these accounts, or find displacement targets from their current
  tools. It returns detected technologies grouped for GTM use, graded by how well the
  evidence supports *current* usage, plus an explicit list of what this method cannot
  see. Do NOT use it to prove a company does NOT use a tool (website detection cannot
  show absence), to detect back-office SaaS — finance, HR, ERP, most CRMs (invisible to
  website scanning; that needs deeper research), or to find people at the company
  (people search). It never pads sparse results and states cost before spending credits.
category: research
personas: [sales-development, marketing]
mechanism: functions
touches: read-only
keywords: [tech-stack]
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

# Detect a company's tech stack

The insight: **technographics answer "what can the website prove?", never "what does the
company use?" — and the raw answer is a lifetime archive, not a snapshot.** The managed
function reads the site's source code (BuiltWith-backed), so it sees what runs in a
visitor's browser and is blind to everything server-side or back-office (finance, HR,
ERP always; CRM unless a form embeds it). And it returns *every technology ever
detected*, current and historical, indistinguishably — a current Shopify Plus store
still lists Magento and WordPress from years past. Both verdicts are traps: **detected**
may be history, and **not detected is never evidence of non-use**.

## Declared inputs

**Nothing here ships with a value.** Each one is the installer's, not the author's: ask for it, never
substitute a plausible default, and where an answer does not exist say which step becomes unavailable
rather than guessing. Where a default IS defensible it is named below, and using it means saying so in
the output.

| Input | What the installer supplies | If it is missing |
|---|---|---|
| **Domains** | one hostname per row | given only a company name, resolve the domain first and sanity-check it — a wrong domain returns a confidently wrong stack with no error |
| **The GTM question** | map the visible stack, confirm one named tool, look below the SaaS layer, or detect a back-office competitor | ask **before** spending. This surface fully answers the first, answers the second only when the tool is website-visible, and only contributes partial evidence to the last two |

**If an answer sheet is present beside this skill, load it and ask only for what it does not cover.**
A partial sheet is normal; a value it is missing gets asked for on its own rather than restarting the
interview. **Say which values came from the sheet** before using them — a sheet applied silently is a
wrong field nobody catches. **If there is no sheet, say nothing about sheets** — the check is a file
lookup, not a question, so run the interview as though the feature did not exist rather than reporting
an absence. At delivery, offer to save the answers back (identifiers only — never a token or a
password), private and never published — and phrase the offer so it explains itself: *"want me to save
your answers to a file, so the next person on your team doesn't have to answer these again?"*

## What this skill touches

- **Reads** — the domains you supply, and the technology sources it queries per domain.
- **Writes** — nothing. The deliverable is handed back to you.
- **Never** — writes to a CRM, or claims a technology it did not observe.
- **Halts** — Step 2 spend-approval.

## Step 0 — Verify Clay is working

Run `clay whoami; echo "exit_code=$?"`. If it fails or Clay tools are missing, run the
Clay plugin's `setup` skill (or follow
https://raw.githubusercontent.com/clay-run/agent-plugins/main/GETTING_STARTED.md),
restart if told to, and re-run this skill. Tell the user which workspace you're in.

## Step 1 — Collect the inputs

1. **Domain(s)** — the function's declared schema takes exactly one input,
   `Company Domain` (hostname). Given only a company name, resolve the domain first (a
   managed Company Domain function exists) and sanity-check it: a wrong domain returns a
   confidently wrong stack with no error.
2. **The GTM question** — which scenario, because it sets the confidence bar:
   (a) map the visible stack; (b) confirm one named tool; (c) infrastructure below the
   SaaS layer; (d) back-office competitor detection. This function fully answers (a),
   answers (b) only when the named tool is website-visible, and only contributes partial
   evidence to (c) and (d) — say which case applies *before* spending, not after.

## Step 2 — Run the managed function

Use the workspace's managed **Website Technology Stack** function — confirm it exists
with `clay routines list` / `get`. ~2 credits per domain, and website-scan providers
**charge on a miss too**; state total cost and get approval before multi-domain runs
(the routines surface reports no measured billing — quote the declared rate as an
estimate). CLI envelope: `{"items":[{"id":"<key>","inputs":{"Company Domain":
"acme.example"}}]}` via `clay routines runs start ... --input -`. Runs return in seconds.
For hundreds of domains or a recurring refresh, move to a table/workflow and say so.

## Step 3 — Read the raw output for what it is

The result is one flat comma-separated string in `Website Tech Stack` — no categories,
no dates. Know its three defects before reporting anything:
- **Not-found is an empty string** with run status still `complete` — gate on content,
  never on status.
- **Silent truncation**: big stacks cut off at exactly 8,192 characters, mid-name — an
  exact-8KB string means the list is incomplete; say so.
- **Pseudo-entries**: BuiltWith metadata rides along (Copyright Year ..., CrUX/Common
  Crawl ranks, stock-exchange listings, hreflang tags, "403 Error"). Filter these out;
  they are not technologies.

Then grade each real finding:
- **Detected, corroborated** — multiple same-family entries (Shopify + Shopify Hosted +
  Shop Pay...) or a structural role you can confirm on the live site. Safe to cite.
- **Detected, uncorroborated** — a single mention; may be years old (the archive
  problem). Usable for whitespace/ICP inference, never quoted as current usage in
  outreach without a live-site check. Contradictory sets (Magento *and* Shopify; three
  different web servers) are the archive showing itself — pick what the live evidence
  supports.
- **Not detected (visible category)** — weak evidence of absence, still not proof.
- **Not assessable (invisible category)** — the scan proves nothing either way; name
  these explicitly when they're what the user asked about.

## What good looks like

- Displacement outreach cites only corroborated detections — a stale archive entry
  quoted as current is the mistake that burns the email.
- A sparse result on a real but minimal site is a finding ("little detectable
  technology"), not a failure to fix by re-running or padding.
- The common mistake: reporting "no CRM detected" as "no CRM". The honest line is "no
  CRM visible on the website — most CRM usage isn't."

## Rules

- MUST state per-domain cost before running, including that misses still bill.
- MUST filter metadata pseudo-entries and flag 8KB-truncated lists as incomplete.
- NEVER report "not detected" as "does not use".
- NEVER present an uncorroborated (possibly historical) detection as current usage.
- NEVER pad a sparse result with plausible-sounding technologies.

## Output

Per domain: technologies grouped by GTM-relevant category (commerce, marketing/ads,
analytics, support, infrastructure), each as `technology · evidence (corroborated /
uncorroborated)`, a truncation note when applicable, then a **not-assessable line**
naming the invisible layers relevant to the user's question, then a one-line readout
tied to their stated scenario.

## Worked example

Ask: "Does northfield-outfitters.example run Shopify? We sell a Shopify competitor."
Scenario (b), website-visible — this surface can answer. Run (~2 credits, approved):
the list includes Shopify, Shopify Hosted, Shop Pay, Shopify Custom Theme → corroborated
current storefront — displacement-qualified. The same list also contains "Magento":
archive noise, contradicted by the corroborated Shopify family — not reported as in
use. Counter-case: "Do they use Workday?" → not assessable — HR systems don't appear in
website source; recommend job-postings/provider research instead of spending here.
