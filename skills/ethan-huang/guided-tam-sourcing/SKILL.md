---
name: guided-tam-sourcing
description: >
  Guide someone through finding companies in Clay by industry, size, and country.
  Suggest related industries from their business context, preview the market, and
  optionally narrow it by technology usage. Use for a first target-account list,
  exploring a new market, or guided TAM sourcing. Do not use for buyer contacts
  or a certified count of the entire market.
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

# Guided TAM Sourcing

Turn a description of a market into a preview of matching companies. Ask one question per turn.
Suggest an answer based on what the user's business sells. Skip questions already answered.
No SMB intake, CSV intake, buyer targeting, or contact enrichment.

## Declared inputs

| Input | Where it comes from | If omitted |
| --- | --- | --- |
| Business context | User's description or authorized workspace business context | Label suggestions as examples |
| Industry | Their words plus any confirmed related categories | Ask; never infer a confirmed industry |
| Company size and countries | Confirmed employee count or bands and countries | Ask; an explicit “any” leaves that filter unset |
| Additional company filters | Only those the user wants | Leave unset |
| Relevant technology | Optional confirmed vendors or products and match rule | Skip the technology branch |
| Paid verification scope | Confirmed companies, price and record limit | Do not run paid verification |

## What this skill touches

- **Reads** — workspace business context, supported company filters, company search results, and optional technology evidence for a confirmed sample.
- **Writes** — no persistent records. Returns the results in chat.
- **Never** — saves to Audiences or CRM, contacts people, or starts an automated workflow.
- **Halts** — Step 4 `spend-approval`.

## Step 1 — Industry And Early Technology Question

Read business context once if available. Ask: “What is the industry you're looking for?”
Suggest a likely industry using what the business sells. When a broad phrase maps to several Clay
categories, show the closest categories and explain what they cover.

Once you know their industry, surface technology interest before size and country:

> Would you like to also filter by technology usage?
> Based on what you sell, [relevant vendor or product examples] might help you find [why they matter].

The suggestion goes on the very next line, not in a separate turn. For restaurant payments, Square
or Toast may fit. For infrastructure security, AWS or Microsoft Azure may fit. Tie examples to the
product and target customer, not to an assumption about what they use. Record interest and any
vendors they volunteer; do not apply or run the technology filter yet.

Confirm loosely related industries explicitly before broadening. Explain that a broader list
brings back more results but may include weaker fits. Under the hood, retain the user's original
industry wording for the recap, then resolve the confirmed industry and only the accepted related
categories to supported values. Build a single comma-separated list of those values, deduplicated.
Apply **OR** within the industry list and **AND** between different filter dimensions. Never add
unconfirmed categories, or require companies to match every industry.

## Step 2 — Company Size And Country

Ask: “What is the size of company or employee count that you're looking to target?”
For a range that crosses Clay's current size bands, show all overlapping bands and ask,
“Does this range work?” For example, 40–120 overlaps 11–50 and 51–200, so note that those bands
also include companies outside 40–120. Include both only if accepted. If the user rejects the
broader bands, use an estimated headcount min/max filter when supported, or ask which supported
band they want. Never swap in a broader range silently.

Then ask: “Which country would you like to target?” Accept more than one country if given.
Do not ask whether companies are headquartered there or have an office there. Use the supported
country filter without a headquarters-only condition.

Offer other filters only where relevant to the stated market: annual revenue, funding amount,
company type, business type, revenue streams, industry/subindustry, keywords or semantic
description, state or city, domain status, and company exclusions. See
[Find Companies](https://university.clay.com/docs/find-companies) for the product surface;
confirm the connected search tool supports a filter before applying it. Skip optional filters
that were not requested or confirmed. Do not stop to read every filter to the user.

## Step 3 — Show The Baseline

Use the connected workspace's native **Clay Search → Find Companies**. Check the current query
reference and its supported fields and values before building the search. With the CLI, verify the
connected workspace, use `clay searches query-mode reference`, then create and run a companies
select query with the confirmed filters. Put normalized industry values into one `in (...)`
expression. Do not put count or limit clauses in the query text; use the run option to request a
first preview of ten companies, or fewer if the search returns fewer. On another supported
transport, use its native company search with the same filters and preview size.

Show the company name, domain, industry, employee count or band, and country when returned.
Deduplicate repeated company IDs. Do not merge distinct IDs that share a domain; flag the
conflict. Distinguish rows shown from an estimated or capped total. If search has no more
results and all matches were retrieved, report that count **within Clay's search dataset**.
Never present a sample, a plan cap, or an approximate search count as the entire market.

If there are no results, suggest one specific filter to relax and wait; do not broaden on your own.
If there is no authorized search connection, show the confirmed filter plan, not invented results.

## Step 4 — Apply Optional Technology Filters

If the user expressed interest, come back to it after the baseline. Ask any unanswered detail
one at a time, starting with “What are some technology providers that are important to you?”
Confirm vendor versus product and whether companies must use **any** or **all** of them. Preserve
the baseline and use native [Clay Search filters](https://university.clay.com/docs/search) first
if the connected surface supports the requested technology and match rule. Filtering does not
cost credits. If one native filter only supports **any**, do not pass it off as **all**.

If native filters cannot answer the question, offer a paid verification sample of the baseline
list, not a census. On the Clay-provided account, say **“Note: these searches cost credits.”**
Name the provider, maximum number of companies and results per company, and quote the maximum
cost from the available runtime account before asking whether to run it. Do not run without the
user's confirmation. If the price or provider is unavailable, keep the free baseline and do not
make a paid call. If the user supplies a supported own-provider connection, disclose its
actual billing instead.

The only paid action in this skill is **HG Insights → Verify technology usage**
(`b7f3454a-5095-4cb2-b91b-79cdb54e0dd2`, `hg-insights-get-company-tech-stack-v3`).
Check its current action schema and availability: `company_identifier` is one baseline company
domain, `vendor_ids` or `product_ids` are resolved selections for the confirmed criteria, and
`limit` is the agreed cap on returned install records. Run one lookup per distinct domain in the
approved sample, with no paid pagination. Check `installs` for the expected vendor or product
IDs for that company, `product_last_verified_date` for recency, and `installs_count` and
the result cap for coverage. Report observed matches, not found, and not checked separately.
An empty or capped response does not prove a company does not use a technology. A company qualifies
for an **all** rule only if every required match is positively evidenced. If requested, report
the actual charges when the action exposes them.

## Step 5 — Deliver And Ask What's Next

Summarize the confirmed filters, show the final preview and label any technology filter or paid
verification as separate from the baseline. Suggest one or two relevant next steps: research
company websites, check headcount growth, or find companies hiring for relevant roles.
Do not run those extra steps just because they were suggested.

End with: **What would you like to do next with Clay?**

## Representative output

### Company Search Preview

Illustration only; these are not search results.

**Filters:** Restaurants and confirmed adjacent food-service categories; 11–50 and
51–200 employees; Canada. No technology filter applied.

| Company | Domain | Industry | Employees | Country |
| --- | --- | --- | --- | --- |
| Example North Cafe | northcafe.example | Restaurants | 42 | Canada |
| Example Harbor Dining | harbordining.example | Restaurants | 83 | Canada |

“These are sample matches, not the full market. We can check headcount growth
or look for companies hiring operations managers. What would you like to do next with Clay?”

## What this skill does not claim

Company search and the optional paid action have not been run end to end as this skill.
Filter availability varies by search surface. A search preview does not certify market size.
Technology evidence is provider-reported and may be incomplete.

## What good looks like

The user sees why each filter was suggested, previews their market without buying enrichment,
and decides whether to refine by technology. Related industries and expanded employee bands
are confirmed, and only the agreed paid sample can consume credits.
