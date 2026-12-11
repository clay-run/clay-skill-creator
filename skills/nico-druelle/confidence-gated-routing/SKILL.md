---
name: confidence-gated-routing
description: |
  Routes inbound leads or product signups in one Clay Workflow where every judgment carries a
  probability, a line decides what happens next, and paid work only runs when the free checks cannot
  settle it. The checks run as a waterfall: is it a work email, is it a known account in the CRM, is
  the company already in your TAM in Clay Audiences. Only a company found nowhere is enriched. One
  decision call then answers every closed question at once (same company, real lead, in our market,
  buyer, fit and priority 0 to 3, which motion), Claygent reads the website only for rows under the
  line, and a person settles the rest. Every decision is written back to Audiences and the CRM with
  who decided and how sure. Use whenever someone asks: route our inbound leads, score and route
  signups, lead routing in Clay, replace our routing rules, who should get this lead, add a confidence
  threshold, stop running AI on every row, send uncertain leads to review, tune our routing threshold.
  Do NOT use it to build a prospect list, to tier a static account list for territories, or to write
  outreach.
---

## Transport — read before any step below

This skill's commands are written for the Clay CLI. Clay may instead reach this session over
the Clay MCP connector. **Either surface satisfies this skill.**

**A missing `clay` command does NOT mean Clay is unavailable.** Before concluding anything,
check what Clay tools this session actually has.

Every step below names an OUTCOME; the `clay` command written under it is one way to reach
that outcome, not the only way. If your surface has a tool for that outcome, use it — read
what each tool says it does rather than matching on its name. If your surface has no tool for
a step, name the step and stop. Never substitute a different function for a named one, and
never report a result you did not actually produce.

If a step depends on a free local check (DNS, a shell command) that this session cannot run,
say so plainly, say what it would have caught, and continue — do not halt, and do not claim
the check passed.

# Confidence-Gated Lead Routing (free checks first, a line under every judgment, research only below it)

**A routing score you cannot put a line under is a guess, and a guess on every row is the most
expensive way to route.** The evidence, from the same 8 signups run three ways in one Clay workspace:

| Setup | Model runs | Wrong owner |
|---|---|---|
| Rules on vendor headcount (form, enrichment, territory rules) | 0 | 2 of 8 |
| A table with four AI columns on every row | 32 | 3 of 8 |
| This skill: free checks, one enrichment, one decision call, research under the line | 6 decision calls, 1 research run | 0 of 8 |

In the setup with four AI columns, 28 of the 32 cells rated their own confidence "high" or "very high",
including the one that called a fintech an enterprise software company. A confidence a model types
is a word. A probability is a number you can draw a line under, and the line is what turns a score
into a routing decision: act above it, research below it, and let a person settle what research
cannot. Everything below follows from that.

## Declared inputs

**Nothing here ships with a value.** Each one is the installer's: ask for it, never substitute a
plausible default, and if an answer does not exist say which step becomes unavailable. Where a default
is defensible it is named below, and using it means saying so in the output.

| Input | What the installer supplies | If it is missing |
|---|---|---|
| **The lead source** | a Clay Audiences segment of contacts (or a webhook) that receives new signups, with at least an email, a title and the company typed on the form | no default: there is nothing to route |
| **The CRM** | which CRM holds accounts and owners, connected in Clay, and which field holds the owner | Step 3 cannot tell a known account from a new one; every lead is treated as new and the output says so |
| **The TAM** | whether the installer keeps target accounts in Clay Audiences, and which fields hold segment and fit | Step 3 skips the TAM check and enriches every new company; the output says so |
| **The ICP** | in their words: what a good-fit company is, and who a buyer is | no default: Step 2 stops and asks. Never invent an ICP |
| **Segments and owners** | the size or fit bands and who owns each (for example: under 50 self-serve, 50 to 999 mid-market AE, 1,000+ enterprise AE) | no default: the author's bands are an example only; routing cannot run without the installer's |
| **The line** | the probability above which the Workflow acts without research | 0.85 is defensible to start and must be stated as borrowed; Tune mode moves it later |
| **Where the brief goes** | a Slack channel, or the owner field only | the brief is written back to Audiences only, and nothing is sent |
| **Decision model access** | a TypeSafe API key for Jev, stored as a Clay HTTP connection | reduced mode: see Step 5 |

## What this skill touches

- **Reads**: the lead source, the CRM company object (domain, owner, stage, description), Audiences contacts and companies, one company enrichment per company found in neither, one person enrichment per personal-email signup, the company website for rows under the line.
- **Writes**: a new draft Clay Workflow in the installer's workspace; five decision fields on the Audiences contact (work email, routed to, decided by, confidence, reason), created if missing; the company on Audiences, so the TAM grows with every real signup; the company in the CRM, created or updated by domain; one decision entry per lead on a CRM list the installer names; one Slack message per routed lead.
- **Never**: deletes a record, clears a populated field, overwrites an existing owner on a known account, or alerts a rep about a lead that is under the line and not yet reviewed.
- **Halts**: Step 4 sample-review, Step 4 spend-approval, Step 6 send-approval, Step 6 write-approval.
- **Vendor-specific**: Jev, TypeSafe's decision model, for calibrated probabilities. Without an account the skill runs in reduced mode (Step 5); it does not stop.

## Step 0: Check the platform, and say where the work runs

Run `clay whoami` and name the workspace back to the installer. Confirm the CRM connection and the
lead source exist by reading one record from each. Say this at the start: "This builds a draft
Workflow in your workspace. It reads your CRM and Audiences, and enriches a company only when neither
knows it. It sends nothing and writes nothing to your CRM until you approve at Step 6."

Where the work runs matters for cost. The provider list, the lookups, the gates and the owner rule
cost no credits. The person enrichment bills only for personal emails. The company enrichment bills
once per company found in neither the CRM nor the TAM. The decision call is one HTTP request per
lead. Claygent bills only for rows under the line.

## Step 1: Map the lead source, the CRM and the TAM (read, then confirm)

Name the shape this skill needs: email, typed company, title; CRM company domain, owner, stage and
description; Audiences company domain, name, industry, headcount and any segment field. Read the
installer's schemas, show the mapping you found, and ask only about the fields you could not match.
Do not ask for a recital of field names.

## Step 2: Collect the decision (interview; do not guess)

Ask for the ICP in their words and turn it into closed questions, each with an answer type:

- **Yes or no**: is the company data about the company they typed; is the title a real job; does the company sell into our market; is this person a buyer.
- **Ranked levels**: fit and priority from 0 to 3, each level written as a full sentence the installer approves (for example 3: an engineering leader at a software company of 50 or more people).
- **One pick from a list**: which motion handles the lead next (for example sales, self-serve, partner, or review when the details point to different businesses), each option written as a sentence.

Then ask for the segments, the owners, and the line. Read the questions back as the request the model
will receive. If the installer cannot say what a buyer is, stop: a routing skill without a buyer
definition routes confidently and wrongly.

## Step 3: The lookup waterfall (free checks before anything paid)

In order, and each one can end the search:

1. **Work email or personal email.** A known free-mailbox list (gmail.com, outlook.com and the like) is a personal email, for free. Any other domain gets one yes-or-no decision call: is this the domain of a company this person works at? At or above the line it is a work email and the domain is used as is. A personal email, or an answer under the line, runs the person enrichment once to find the work email and company. Never pay for that enrichment on a work email the model is sure of.
2. **Known account in the CRM.** Look up the company by email domain, never by the typed company name. A company with an owner keeps it. One decision call reads the signup for the brief (a new user, an expansion signal, or a support need). No enrichment.
3. **Company already in the TAM.** Look up the company in Audiences by domain. When it is there, use its data (name, industry, headcount, segment, funding round) plus the CRM description, and skip the enrichment. The TAM is a data source here, not an owner: only the CRM decides ownership.
4. **Found nowhere.** Enrich the company once, then continue to Step 5.

Also look up the contact in Audiences by work email, so the brief can say whether the person is
already known. It does not change the route.

## Step 4: Small batch, then ONE gate

Build the Workflow as a draft. Run 10 real leads through `clay workflows runs test`, with the Slack
step pointed at a test channel and the CRM writes disabled. Show, in one message:

- each lead's path through the waterfall, the answers and probabilities, the owner and the brief text;
- how many went under the line and what Claygent concluded;
- the cost of a full run (person enrichments, company enrichments, decision calls, expected Claygent runs at the observed rate);
- exactly what Step 6 will send and write.

Then stop and wait. If the batch shows something the installer could not have expected (most rows
under the line, a segment with no owner), stop again and say so.

## Step 5: One decision call, every answer with a probability

Send one request per lead with every closed question from Step 2 and only the evidence each needs:
typed company, email domain, title, and the company facts from Step 3 (name, industry, headcount,
country, description, funding and headcount growth when known, segment from the TAM when known). Add
the person's profile only when it works at this company: a namesake elsewhere is not this signup.
Do not send the full enrichment record. Escape the facts in code before they go into the request: a
description with a stray quote breaks a hand-built request body. The request and the gate are in
`references/node-code.md`.

**The gate is the weakest of the gating answers.** Confidence for a yes-or-no answer is max(p, 1 - p),
so 0.04 is a sure no. The gate is the minimum confidence across same company, real lead, in market and
the motion pick. The buyer question and the two scores inform the brief; they do not gate. Counting
stays in code: headcount bands are a rule, never a model answer.

**Reduced mode, without a decision model account.** Steps 3 and 5 use a Claygent step that returns
the same answers with a short reason. Its stated confidence is not a probability, so the skill does not
trust it: every new company goes to the review queue until at least 50 decisions have been reviewed,
and Tune mode then sets the line from those reviews. Say this in the output.

## Step 6: Route, brief, write back; then the second approval

- **Above the line**: the owner comes from the installer's segment rule, never from a model. The fit and priority scores go in the brief.
- **Below the line**: Claygent reads the website at the email domain and answers same company and in market, with the source URL. If it confirms, route as above and say "checked by Claygent". If it contradicts or cannot tell, the review queue, and no rep is alerted.
- **The brief**, one per lead: owner, priority, whether the company and contact are in the TAM, why (the facts and probabilities that decided it), who decided (Clay, Clay + Jev, Clay + Jev + Claygent), confidence.
- **Write back**, one set per lead: the decision onto the Audiences contact; when there is a company, the company onto Audiences, the company into the CRM (created or updated by domain), and the decision as an entry on the CRM list the installer named, with an empty override field for the reviewer.

Before anything is sent to Slack or written to the CRM, show the full-run plan and ask. The send and
the write are separate words in that one message: "this posts N messages to the channel you named"
and "this creates or updates N companies in your CRM and adds N list entries, which is a mutation,
not a read".

## Step 7: Deliver

Report: leads routed per owner; how many stopped at each step of the waterfall; how many cleared the
line, went to Claygent, went to review; paid steps per lead; the median and slowest run time; leads not
routed and why. Publish the Workflow only when the installer says so.

## Tune mode: move the line on evidence

Run when at least 30 decisions carry a reviewer's override or confirmation. Replay the logged gate
confidences at three candidate lines (for example 0.50, the current line, 0.95) and show, for each:
how many leads would have gone to research, how many the line would have routed that a person later
overrode, and the research runs it would cost. Recommend one line, and change it only with approval.
Tune mode reads the decisions and writes nothing. Pin the decision model version, and replay logged
leads through any new version before it goes live.

## Representative output

### The Slack brief, a new lead above the line

```
New signup: Dana Reyes, VP Engineering at Retool
Owner: S. Okafor, mid-market AE | Priority: Urgent (2.9 of 3)
TAM (Audiences): in the TAM, fit score 85, prospect; contact already known
Why: Jev routes it to sales; 430 employees, so mid-market; Jev: same company 0.97, real lead 0.95,
ICP 0.96, route sales (0.92); buyer: yes (0.97); fit 2.4 of 3
Decided by: Clay + Jev | Confidence: 0.92 | Jev calls: 1
```

### The Slack brief, a lead under the line

```
New signup: Ana Silva, Head of Platform Engineering at Mercury
Owner: RevOps review queue
TAM (Audiences): in the TAM, fit score 72, prospect; contact already known
Why: Jev was only 0.53 sure (line is 0.85), so Claygent read the site; Claygent: Mercury calls itself
Mercury and offers business banking, payments, cards and expense management; the website is not the
company named on the form, so a person checks before a rep is alerted
Decided by: Clay + Jev + Claygent | Confidence: 0.53 | Jev calls: 1
```

### The run summary

```
10 leads | 4 known accounts (no enrichment) | 3 in the TAM (no enrichment) | 3 enriched
5 cleared 0.85 | 1 Claygent run -> review queue | 0 leads unrouted
Line 0.85 (borrowed default, not yet tuned)
```

## What this skill does not claim

- The evidence table comes from 8 demo signups in one workspace; it is not a benchmark.
- The model's scores drift slightly between identical runs; one impostor lead scored between 0.45 and 0.67 across runs, always under the line, so a lead near the line can route differently on a rerun.
- The work-email check sits close to the line for some real company domains (one scored 0.82): those pay for a person enrichment they did not need. That costs credits, never a lead.
- Skipping the enrichment for a company already in the TAM depends on the TAM's data. When the TAM holds only a name and a headcount, the in-market answer is less sure; the CRM description and the TAM segment field close most of that gap.
- The 0.85 line is a starting point chosen by the author, not a calibrated value for anyone else's data.
- In reduced mode the confidence is not a probability, which is why reduced mode reviews everything until the reviews can tune the line.
- Run times and costs depend on the installer's enrichment and Claygent settings and were not measured outside the author's workspace.

## What good looks like

A good run settles most known accounts and TAM companies with no enrichment, sends a small share of
new companies under the line, and every brief names the facts and numbers that decided it. A lead that
could not be settled is in the review queue with a reason, not routed with a confident wrong owner. A
thin run looks like most leads under the line (the questions are too vague or the evidence too thin: go
back to Step 2) or most leads above it with owners a person disagrees with (the line is too low: run
Tune mode). A failed run routes by the typed company name, alerts a rep for a lead under the line, pays
to enrich a company the CRM or the TAM already knew, or produces briefs that say who but not why.

## Rules

- MUST look up accounts by email domain, never by the typed company name.
- MUST check the CRM, then the TAM, before paying for an enrichment.
- MUST pick the owner by the installer's rule; NEVER let a model choose the owner.
- MUST send only the fields each question needs to the model, and say what was sent.
- MUST write every decision back with its confidence, who decided, and an override field.
- NEVER alert a rep about a lead under the line before Claygent or a person has settled it.
- NEVER overwrite an existing owner on a known account, and never clear a field.
- NEVER invent the ICP, the segments, the owners or the line.

## Worked example

Three signups through one Workflow, same day:

- **Maya Chen, Staff Engineer, northwindlabs.com.** Work email. The CRM has the company as a customer with an owner, so the owner keeps it: J. Park, account manager. Jev reads the signup as a new user (0.89). No enrichment.
- **Dana Reyes, VP Engineering, retool.com.** Work email. In the CRM with no owner, and already in the TAM, so no enrichment: 430 employees, B2B SaaS, plus the CRM description. One decision call: same company 0.97, real lead 0.95, in market 0.96, buyer 0.97, priority 2.9 of 3, motion sales (0.92). Every gating answer clears 0.85. Mid-market rule: S. Okafor, Urgent.
- **Ana Silva, Head of Platform Engineering, mercury.com, typed "Mercury Systems".** In the TAM, so no enrichment. One decision call: same company 0.46, in market 0.53, motion review (0.75). Under the line, so Claygent reads mercury.com: business banking, not the company she typed. Review queue, no rep alerted.
