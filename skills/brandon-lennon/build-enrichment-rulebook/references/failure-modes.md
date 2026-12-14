# Failure-mode library

Traps seen in the four source builds, plus three from Clay's own function notes (marked). Run every
screen free, in Step 1, on a large sample, and again as code inside the identity stage. Report each
screen's count. Each one is in the known answers at least once if the population contains it.

This is a floor, not a complete list. Add what the next build teaches, with the build it came from.

## Identity screens (accounts)

| Screen | What it catches | Do this |
|---|---|---|
| **Blocked hosts** | social, link-in-bio, site-builder, email-provider and bare government hosts used as a website. Looking up a social site returns the social company: a confident wrong match | never look these up; mark the website as not an identifier and go to the next one |
| **Registry suffixes** | endings such as `co.uk` or `k12.ca.us` read as a company domain. A bare public suffix stopped 313 re-runs in one build | treat a registry ending as one suffix; a bare suffix is not a domain |
| **Name matching** | "one name contains the other" matching unrelated companies | match on a normalized token subset; strip legal endings before location codes; fold accents and flag names that lost them |
| **Pre-linked Clay id** | an id already on the record treated as proof. In one build it agreed with the verified match on only 5 of 9 accounts | a pre-linked id is a candidate, never evidence |
| **Placeholder records** | test, junk and "unknown" accounts spending credits | exclude, count and list them; never enrich |
| **Shared domain** *(Clay function notes)* | many unrelated organisations sharing one domain, such as a payment link listed as a website | do not dedupe on domain; hold out records that share a domain while their names, countries and sizes are unrelated, and list them |
| **Dead or acquired** *(Clay function notes)* | a closed company enriching cleanly on last-known data | a filled row is not a live company; the closed-company policy decides it, with evidence |

## Identity screens (contacts)

| Screen | What it catches | Do this |
|---|---|---|
| **Recovered email** | an address found for someone not yet confirmed, or on the domain that just bounced | recover only for a confirmed person, and never on the bounced domain |
| **Role addresses** *(Clay function notes)* | an `info@` or `sales@` address written as a person's email | reject role and functional local-parts; flag ambiguous handles |
| **Employer mismatch** *(Clay function notes)* | a latest employer that differs from the record's company read as "left". Some people hold two current roles | a mismatch means unconfirmed, not departed; only the experience history tells departed from multi-role |

## Write traps

| Trap | What happens | Do this |
|---|---|---|
| **An AI step creates an id** | an id appears that no lookup returned | a Clay id no lookup returned never leaves the final step |
| **Placeholder text** | "Not confirmed" or "N/A" lands in a field and reads as data | never write placeholder text; a blank means what the rulebook says it means |
| **A blank write** | an empty result overwrites a value | never write a blank over a populated value; mark the field's state **stale** with the reason instead |

## Run traps

| Trap | What happens | Do this |
|---|---|---|
| **Changed identifier, old lookup** | changing an identifier does not re-run the lookup that reads it | re-run the identity stage for that record explicitly |
| **Upstream patch fires paid steps** | editing an upstream step re-runs the paid steps below it | re-score from saved outputs wherever the change is to a rule, not an input |
| **Completed is not succeeded** | a run reports complete while a step's items errored | classify every run: failed, lost a step, or clean |
| **Instability hides** | an AI step's answer changes between runs; in one build it stayed hidden until the third round and cost two rounds to fix; in another, 16 of 495 contacts flipped status between two runs, every one through the AI step | run every AI-decided step twice from the first round |
| **A checker that agrees with itself** | a builder-written checker passed 60 of 60 while reseller records still had no company details | include a should-be-refused record from round one, and send every newly decided record to an independent audit |
| **Live automation** | records entering a segment fired 298 runs of a trigger nobody meant to start | never tag records into a segment a live trigger watches; list every field CRM automation reads before any write |
