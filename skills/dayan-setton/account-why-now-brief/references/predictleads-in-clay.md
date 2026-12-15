# PredictLeads in Clay — what the five actions return (a dated measurement)

> **Measured 2026-11-11, with additions on 2026-11-26**, in one workspace: 10 live single calls across
> three domains (one large, one mid-size, one small and quiet), the live action catalogue, and later
> workflow runs on about 20 companies. **This is a measurement, not a contract.** Where it and the live
> catalogue disagree, the catalogue is right. Prices are the catalogue's list prices, unchanged between
> the two dates. The test workspace's runs cost 0 Clay credits because it uses its own PredictLeads
> account; with Clay's managed account the list prices apply. Read the actual charge off each workflow
> run (`clay workflows runs get`).

## The five actions

All five share one package id: `aa68bb13-b114-404a-a5cf-f920e72fbc90`.

| Job | actionKey | List price | Inputs this skill uses |
|---|---|---|---|
| active job openings | `predict-leads-get-job-openings-for-company-v3` | 0.5 | `unparsedDomain`, `days_since_posted`, `categories`, `jobTitleFilter`, `limit` |
| news events | `predict-leads-get-events-for-company-v3` | 0.5 | `unparsedDomain`, `found_at_from` |
| financing events | `predict-leads-get-financing-events-for-company-v3` | 4 | `unparsedDomain` |
| detected technologies | `predict-leads-get-tech-stack-for-company-v3` | 1 | `unparsedDomain`, `technologyNameFilter`, `useExactTechnologyMatch` |
| linked companies | `get-connections-for-company` | 1 | `unparsedDomain`, `categories` (`[]` returns every type) |

In a workflow step the same inputs go in the step's `inputMappingConfig`, as `workflow-build.md`
shows. A single call can also be tested with `clay workflows actions test <packageId> <actionKey>
--inputs '<json>'`, which is how these measurements were taken — but **Clay stops that path after 25
calls a day per workspace** (measured 2026-11-11: the 26th call was refused with `rate_limited` and a
retry-after of about 23 hours). It is for checking one call, never for working through a list.

**A workspace's own PredictLeads account.** A workspace can connect its own PredictLeads account in
Clay. Workflow steps that use it bill the PredictLeads plan rather than Clay credits, and
`clay workflows estimate-credits` then shows 0 data credits for them (measured 2026-11-26). That is the
most likely reason the test workspace's runs reported 0 credits.

## What came back, and the traps

**A quiet company is field-absence, not zero.** A domain with no matching jobs returned
`metadata.status: SUCCESS_NO_DATA` and **no `total_job_count` field at all**. Treat a missing count as 0
only when the status says `SUCCESS_NO_DATA`; anything else missing is an error to report.

**Job totals are exact and filter-scoped.** One large company: `total_job_count` 412 for the last 90
days, 116 with `categories: ["sales"]` added, at `limit: 1`. The page size does not move the total, so a
department count costs one call and needs no paging. `more_matches_than_we_can_display: true` only means
the total is bigger than the page.

**Title keywords behave differently from departments.** `jobTitleFilter` matches any of the listed
words or phrases (measured: "Data Center" 2, "Technician" 19, both 20 with one overlap), but its
`total_job_count` counts only the postings returned on the page — 1 at `limit` 1, 19 at `limit` 25 for
a filter with 19 matches. Ask for a page large enough for the number that matters.

**Calls can fail on the PredictLeads side.** On 2026-11-26 the job-openings call returned "Gateway
Timeout" or "Internal Server Error" for several large companies (4 of 5 in one run); the same five all
succeeded about an hour later. A failed call fails that account's run in a workflow; nothing is charged
for it.

**Job postings carry** `title`, `posted_at`, `first_seen_at`, `last_seen_at`, `categories` (from a closed
list of 27), `seniority` (seen: `mid_senior`, `manager`), `location_data` (country, region), `onet_data`,
`contract_types` and a full `description` of several kB each — keep `limit` small. `posted_at` was filled on some postings and empty on others.

The 27 department values: administration, consulting, data_analysis, design, directors, education,
engineering, finance, food, healthcare_services, human_resources, information_technology, internship,
legal, management, manual_work, marketing, military_and_protective_services, operations, purchasing,
product_management, quality_assurance, real_estate, research, sales, software_development, support.

**The news date filter applies to the date PredictLeads first saw the event — not the date it happened.**
Asked for events found since a date 90 days back, one large company returned 194 events (100 on the
page, newest first), and **18 of those 100 had an event date before the window** — among them an
executive hire from 2022 and a departure dated 2025. A mid-size company returned events whose article
was published three months before the window start. Every event carries three dates: `effective_date`
(when it happened; **missing on 24 of 100**), `found_at` (the article's date) and `first_seen_at` (what
the filter used). Date each event by `effective_date`, else `found_at`, and re-check it yourself.

**No field names the other company.** Each event carries `headline`, `summary`, `category`,
`confidence` (seen 0.43–1.0), `effective_date` / `found_at` / `first_seen_at`, `location` and
`location_data`, `company1_importance` and `company2_importance`, and the article URL under
`news_article_attributes.url` — but nothing says which company is which. Whether the account is the one
acting has to be read from the headline: "Contoso selects <account>" arrived as the account's
`signs_new_client`; "<account> agrees to acquire Fabrikam" as its `acquires`. On the large company, 88 of 100 summaries named it within the first 45
characters.

**Each event rates its own importance for both companies.** `company1_importance` and
`company2_importance` are `high`, `medium` or `low`: how much the event matters to each company, from
that company's side — a large company signing a small client is `medium` for itself and `high` for the
client. For a lost client, company 1 is the company that lost it. Measured on 2026-11-26: a large
payments company losing a small therapy practice as a client was rated `low` for the payments company;
losing a social-media platform's payouts was `medium`.

**The category filter offers 37 values.** acquires, merges_with, sells_assets_to, hires, promotes,
leaves, retires, expands_offices_to, expands_offices_in, expands_facilities, opens_new_location,
increases_headcount_by, launches, integrates_with, is_developing, receives_financing, invests_into,
invests_into_assets, goes_public, closes_offices, decreases_headcount_by, partners_with, receives_award,
recognized_as, signs_new_client, files_suit_against, has_issues_with, identified_as_competitor_of,
loses_client, declares_bankruptcy, attends_event, has_earnings, has_revenue, has_valuation,
ends_partnership_with, spins_off_company, spins_off_division. PredictLeads' own taxonomy has newer types
(technology adoption and licensing, losses, revenue/earnings/valuation changes) that the filter does not
offer, but an unfiltered call does return them (seen 2026-11-26: technology licensing and revenue and earnings increases).

**Financing is a history, not a feed.** The large company returned 8 rounds; the latest was dated
2023-03-15. Generic rounds ("funding round") come back with `financing_type_normalized` empty;
`amount_normalized` is a plain number in dollars.

**Technologies are many and uneven.** A mid-size company: `total_count` 592, 100 returned, each with
`score` from 0.25 to 1.0, `first_seen_at`, `last_seen_at` and `categories`. Low-score entries included
products that company almost certainly does not run.

**Connections are recent and mostly integration listings.** A mid-size company: `total_connections`
1,807; of the 100 returned (most recent first), 53 were `integration`, 25 `other`, 12 `vendor`, 6
`partner`, 3 `investor`, 1 `parent`. `confidence` and `context` were empty on every row, and the category
names the relationship type without saying which side is which.
