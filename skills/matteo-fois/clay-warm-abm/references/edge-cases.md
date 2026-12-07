# Edge cases: every CRM is different

Hundreds of different CRMs run this skill (HubSpot, Salesforce and others, all through Clay Audiences). Discover what this one holds, show it, and decide with the person.
Never assume a value from the example ICP or from another CRM.

## Discover, never assume

`scripts/audit.py --discover` reads the real data before any filter is written. Show what it found and agree the
mapping with the person ("Which of these reasons mean not a fit?"). Then `--won-profile` suggests ICP answers from
their own closed-won companies, and `--coverage` shows per play whether the data is there.

| Case | How to spot it | What to do |
|---|---|---|
| **Custom stage ids** (stages are numbers like `1234567`, or renamed) | `audit.py --discover` "Deals by stage" shows odd values | Nothing: the filters never use stage values, only `is_closed`, `is_won` and `close_date`, which mean the same in every CRM. Do not add stage filters. |
| **Several pipelines** | `--discover` prints "Pipelines: ..." | Ask whether every pipeline is new business. If one is renewals or partners, say its lost deals will appear too; if they want it out, add a pipeline leaf to the CRM filters by hand (deal field, `NotEqual`) and count again before saving. |
| **No lost reasons** (field missing or all empty) | `--discover` says "No lost reasons" or shape `empty` | Ask how they record a "not now" loss. If nowhere: set `revisit.date_only: true` (lost 3 to 12 months ago, any reason) and tell them the revisit window is wider and less precise. The lost proposal segment then has no reason exclusion. |
| **Free-text lost reasons** | shape `free_text` (many distinct values) | Show the most common ones. Agree short words that mark a timing loss (`revisit.reasons`, matched as "contains any") and a bad-fit loss (`lost_exclude_reasons`). Count the revisit segment and read 5 examples back to them before saving. |
| **No notes** | Phase 4 test shows "No notes in HubSpot (or Salesforce) for this company", or the CRM is `other` | The writer falls back to the deal record (reason, close date, description). Without either, the writer must flag it in risk_flags and the draft is Needs review. Never a weaker, generic email. Suggest the rep note format in `4-write.md`. |
| **Missing close dates** | `--discover` "Deals with a close date" below the deal total | Deals without a close date fall out of every time-based segment. Say how many. Ask if they can backfill close dates in their CRM; otherwise accept the gap. |
| **Unlinked contacts** | `--discover` "Companies with at least one linked person" much lower than companies; preflight check 5 | No contact can be chosen. Fix in the CRM's People import (the link to their company), re-import, run preflight again. Do not build plays until it passes. |
| **Contacts without email** | `--coverage` "Contact w/ email" under 30% | That play is skipped with the reason. Email finding is out of scope for v1; say so. |
| **Tiny CRM** (under 50 lost deals) | `--discover` warning | Fine to run, but say the plays will be small and the lanes noisy. Prefer the plays with the most eligible accounts. |
| **Huge CRM** (50,000+ companies) | `--discover` warning | Sample first: set `scope_domains` to a pilot list (10 to 50 exact domains; matched exactly, never as a substring) for the first pass. Scale estimates: per-run estimate x the segment count, said out loud before each batch. `runs test --record-ids` takes up to 10,000 ids per call: batch beyond that and check spend after the first batch. |
| **No mailbox** | `clay sequences options` lists no sender accounts | Sequences stay drafts. Give the steps to connect a mailbox in Sequencer; the skill never connects one. |
| **No Slack** | `clay app-accounts list --filter type=slack` is empty | Skip the P1 alert. P1 accounts are still listed in the P1 segment and in the final summary for a person to act on. |
| **No signals wanted** | they decline signals | Leave out new_head and pre_hire. Scoring still works: intent is 0 and lanes come from warmth. |
| **No website visitor tool** | default | `website_visits` stays false; the site_* warmth and plays never fire. |
| **Prefix already exists** | preflight check 8 FAIL | Ask: is it their own earlier run (point at that run's working folder and continue), or someone else's objects (pick another prefix)? The builders refuse to modify a same-name object not in this run's state file. |
| **Salesforce** | preflight check 6 says Salesforce | Set `"crm": "salesforce"`. The plays read the account's tasks and events (logged calls, emails, meetings), its opportunities, their contact roles and its contacts, read-only. Not read: Enhanced Notes, classic Notes, activities Salesforce has archived (closed and over a year old by default). Lost reason is usually a custom field: map it with `setup_fields.py` or ask; the customer marker is usually Account Type, with a list of values. |
| **Salesforce company with no id** | preflight check 7 INFO, or "Find the Salesforce record" shows no id | Nothing is read from Salesforce for it; the writer uses the record in Audiences, and the copy check confirms the contact in Clay (the writer's contact id must be the Clay id for that email). Say so. |
| **Any other CRM** (Pipedrive, Attio, a CSV, ...) | preflight check 6 says another CRM | Set `"crm": "other"`. No notes are read and no connection is needed; the emails come from the deal and contact records in Audiences. Expect more Needs review where the deal record is thin, and say it before Phase 3. |
| **No HubSpot or Salesforce connection** | preflight check 6 connection FAIL | Ask: connect it in Clay (Settings, Connections), or build without notes with `--crm other` (their yes). |
| **Customers inside the CRM segments** | lifecycle customer | Scoring gives them "Customer" and no play. The champion segment already excludes customers. |
| **A revisit date in the future** | the note says "come back in March" and March has not come | The writer flags it in risk_flags, so the draft is Needs review. Never claim the date has passed. |
| **Interrupted run** | `./abm/clay-warm-abm.state.json` exists | `python3 <skill>/scripts/state.py show --ids abm/ids.json` shows the phases done and the objects made. Ask whether to continue that run; the builders update in place. |
| **Changed answers mid-run** | they change the ICP after Phase 2 | Rebuild scoring (updates in place), then rescore the affected accounts (set Rescore true or a run with a yes). Time-based rules need a rescore too. |

## Ramp, don't blast (Phase 4)

1 account, then 3, then 10, then the rest. After every batch run `scripts/check_batch.py`: word counts, grounding
(the brief's "Why now" names a dated note or a record field) and the Needs review rate. Over 30% Needs review, or any
draft that does not say where it came from: stop, explain in plain words, fix the cause, rerun those accounts.

## Self-check at every phase end

`scripts/selfcheck.py --phase 1|2|3` recounts fields, segments (saved count = fresh count), workflow nodes against
the template, graph validity and sequences, against the state file. Report a phase as done only after
"SELF-CHECK CLEAN".
