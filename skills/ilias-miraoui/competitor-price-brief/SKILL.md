---
name: competitor-price-brief
description: Turn dated competitor pricing-page captures into a source-backed sales battlecard. Check billing cadence, units and allowances before describing a price change.
---

# Competitor price brief

Use the supplied page captures to answer one buyer question. A rep should be able to reproduce the quote and know which part needs checking before a call. This workflow uses text and arithmetic in the conversation. It runs without a Clay workspace, credits or a Rivalead account.

## Declared inputs

| Input | What it provides | If it is missing |
| --- | --- | --- |
| Current capture | Vendor, plan, wording, observation date and source URL or document label | Ask for the current evidence before writing a claim. |
| Earlier capture | Comparable earlier wording, date and source reference | Report the present terms only. Leave the direction of change unknown. |
| Buyer scenario | Seats, contacts or units used over a specified period, and the question the rep is answering | State the plan terms per unit and ask which workload or billing period matters. |

## What this skill touches

- **Reads** the pricing evidence and buyer scenario supplied in the conversation.
- **Writes** the brief in the conversation.
- **Never** changes a CRM, sends a message or requires an external service.

## Make the comparison

1. Copy the shortest useful quote from each capture. Match plan, currency, geography, quantity, unit, billing interval, commitment and usage window. Carry any unknown condition into the answer.
2. Compare like with like. If a page displays an annual commitment as a rounded monthly equivalent, divide the annual total by twelve and report the upfront charge. For shared allowances, add only the kinds of usage the source says count in the same window.
3. Decide whether the captures show a comparable price change, a different billing basis, a clarification of what is included, or insufficient evidence. For a comparable price change show both prices on the same basis. For a different basis or clarification, say which buyer decision changes and what remains unknown. Capture dates establish when wording was observed. They do not establish a contract effective date.
4. Give the rep a sentence they can use, the evidence that supports it and one verification question. Use the supplied source references. When excerpts disagree, quote the conflicting lines and identify the information needed to reconcile them.

## Representative output

**Buyer question.** Can we pay $33 for one month of Kit Creator at 1,000 subscribers?

**What sales can say.** The December 2 capture displayed $390 billed annually. That works out to $32.50 per month, rounded to $33. Confirm the monthly billing option before quoting one month of service.

**Evidence.** The earlier capture displayed $39 per month. The later capture displayed $33 per month with $390 billed annually. Twelve payments of $39 total $468. The $78 difference matches the annual savings on the page. These captures establish a different billing basis. They leave any change to the standalone monthly price unverified. [Dated comparison](https://rivalead.com/guides/reading-saas-pricing-changes)

**Question before the call.** Does the buyer intend to pay for a year upfront?
