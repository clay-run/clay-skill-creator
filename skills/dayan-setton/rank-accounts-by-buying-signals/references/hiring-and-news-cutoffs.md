# Hiring and news cutoffs — where the numbers in Step 5 come from (a dated measurement)

> **Measured on PredictLeads data for the 90 days from 2026-08-08 to 2026-11-06**, from PredictLeads'
> full dataset as of 2026-11-06. These are distributions across every company PredictLeads
> tracks, not a sample. **They move with the window and over time**; treat them as the starting point
> for your own cuts, not as constants. The choice of which percentile earns which value is a proposal,
> and nobody has checked it against outcomes.

## Hiring: active job openings posted in the window, per company

Counted the way the job-openings action counts an active posting: not closed, still being seen in the
last five days of the window, and first found inside the window. Only companies with at least one such
posting are in the distribution; a company with none scores 0 before this table is reached. Size is
the company's LinkedIn size band.

| Size band (employees) | 25th pct | Median | 75th pct | 90th pct | 95th pct | 99th pct |
|---|---|---|---|---|---|---|
| All companies | 1 | 3 | 7 | 22 | 47 | 211 |
| 1 | 1 | 2 | 5 | 16 | 51 | 336 |
| 2–10 | 1 | 1 | 3 | 9 | 19 | 108 |
| 11–50 | 1 | 2 | 3 | 7 | 12 | 54 |
| 51–200 | 1 | 2 | 5 | 10 | 17 | 55 |
| 201–500 | 2 | 4 | 10 | 20 | 30 | 79 |
| 501–1,000 | 3 | 8 | 18 | 38 | 57 | 140 |
| 1,001–5,000 | 4 | 14 | 39 | 83 | 126 | 270 |
| 5,001–10,000 | 7 | 30 | 85 | 185 | 289 | 584 |
| 10,001+ | 10 | 54 | 190 | 454 | 712 | 1,724 |
| size not known | 1 | 2 | 6 | 16 | 39 | 233 |

**The count matches what the action returns.** For one large company this method gave 427 postings;
the live job-openings call, with the same 90-day setting five days later, returned 412. The skill's
last row uses the all-companies distribution (median 3, 75th 7, 90th 22) rather than the "size not
known" row, because a missing size in an installer's list says nothing about the company's real size.

The single-employee band holds few companies and its upper end is high — likely companies whose listed
size is wrong, or staffing firms posting for clients — so treat its cuts with care.

## News: events first seen in the window, per company, with the event's own date re-checked

Counted where the company is the one acting, after dropping events whose own event date falls before the
window — the same cleaning Step 5 does. Some events first seen inside a window happened before it, which
is why Step 5 dates every event itself rather than trusting the filter.

Per company, among companies with at least one kept event in the group:

| Group | Median | 75th pct | 90th pct | 95th pct | 99th pct |
|---|---|---|---|---|---|
| Growth | 1 | 2 | 3 | 4 | 11 |
| Leadership | 1 | 2 | 3 | 4 | 7 |
| Risk | 1 | 2 | 3 | 6 | 17 |

So **three growth events in 90 days puts a company in the top 10% of companies that had any**, which is
why 3 earns the full growth value. One leadership event is already the median, which is why any
leadership change earns the full value.
