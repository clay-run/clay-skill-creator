# The blueprint: Competitor Takeout Play

`references/competitor_takeout_play.json` holds 24 nodes in build order. One run covers one account. Contacts are looped inside the run in list mode, so one account's 10 contacts are processed at the same time.

```
Trigger: account joins segment
 └ Pull contacts at account (Audiences lookup, people)
    └ Identify best contact at account (code: suppress, score, rank top 10, priority tier)
       ├ Determine if contact is a good fit (rules)
       │   ├ Has a contact ──────────────────────────────┐
       │   └ No eligible contact                         │
       │       └ Find better-fit contacts (people search)│
       │          └ Qualify new contacts (code, list)    │
       └ Pull recent activities and call transcripts     │
          ├ Research GTM initiatives (agent, web) ┐      │
          ├ Research AI initiatives (agent, web)  ├ Qualify and parse initiatives (code)
          └ GTM Engineer Job Postings (Clay jobs) ┘      │
                                                         ▼
                              Prepare each contact's play (code: joins both routes)
          ┌──────────────┬───────────────┬──────────────┼───────────────────┐
  Account plan (agent)  Enrich person  Enrich email   Enrich mobile   Contact brief (agent)
          │              (all list mode; email and mobile run only where missing)
  Save rollup on company         └─────────────┴──────────┴──── Join brief to contact
                                          ┌───────────────┼──────────────┐
                                  LinkedIn (agent)   Email (agent)   Call script (agent)
                                          └───────────────┴──────────────┘
                                          Assemble play and cadence (code)
                                          Save each contact's play (Audiences, people)
```

## Nodes and what changes them

| Node (key) | What it does | Change it when |
|---|---|---|
| `competitor_take_out_segment` | Trigger: an account joins a segment | Always: point it at their segment or signal (build.md). For a play that starts from a person, see adapt.md |
| `pull_contacts_at_account` | Audiences lookup for people, joined by `Salesforce Account ID` | Their join key differs, e.g. company domain or a HubSpot company ID. The field must exist: the build won't create a key it only reads |
| `identify_best_contact_at_account` | **The play's logic, in code.** Drops opted-out, bounced and departed contacts, scores the rest, keeps the top 10, writes why each was picked, sets priority tier and CTA track, and packages the account and person profiles for the prompts | Almost always: new signals, weights and field names (adapt.md). Make the same edit in `prepare_each_contact_s_play` |
| `determine_if_contact_is_a_good_fit` | Two rules on `has_contact`, true or false | Rarely. If contacts always come from search, remove it (adapt.md) |
| `find_better_fit_contacts_at_the_account` | Clay people search at the account: current senior GTM titles, excluding people already in Audiences | Their target titles and seniority |
| `qualify_new_contacts_for_the_play` | Scores search results by function, then level. Requires a LinkedIn profile | Their persona priorities |
| `pull_recent_activities_and_call_transcri` | Audiences activity for the account: calls, web visits | They have no call or web data (drop it, and drop the pins on it) |
| `research_gtm_initiatives` | Web research agent, bounded searches, GTM initiatives in the last 12 months | The play needs a different research question |
| `research_ai_initiatives` | Same, for AI programs that touch go-to-market | Not relevant to the play |
| `gtm_engineer_job_postings` | Clay job data: open roles matching a title filter | Their product helps a different role |
| `qualify_and_parse_initiatives` | Code: keeps only initiatives dated in the last 12 months, merges the two researchers, collapses job postings to one line per role | You add or remove a research source |
| `prepare_each_contact_s_play` | Code: joins the two contact routes, builds one item per contact plus the email and phone job lists, and exposes the committee for the account plan. It **re-runs the same scoring** as `identify_best_contact_at_account` (in `_account_logic`) | Whenever the scoring step changes: copy the same edit here |
| `generate_account_plan_and_call_sheet` | Agent: call summary, who raised the renewal, public signals, buying committee with an angle per person, account angle, 5-line call-sheet card | The play's account angle differs |
| `save_rollup_and_call_sheet` | Writes the plan onto the company record | Field names (created by the build script) |
| `enrich_person`, `enrich_work_email`, `enrich_mobile_phone` | Clay managed functions in list mode, found by name in the workspace at build time. Email and mobile run only for contacts missing them | They don't want phone numbers, or want other enrichments |
| `generate_contact_brief` | Agent per contact: who they are, where you fit, sharpest hook, timing, persona angle, CTA track. It runs alongside enrichment, so it works from first-party data and research. The public profile reaches the copy steps | Their positioning, proof points and CTA tracks |
| `join_brief_to_contact` | Code: pairs each brief with its contact by index, and keeps the brief's CTA only if it's in `CTA_TRACKS` | Only `CTA_TRACKS`, when the play's CTAs change |
| `linkedin_message`, `outbound_copy`, `call_script` | Opus copy agents per contact. They share style bans, length targets, attribution rules and "never name the vendor" | Voice, length, proof and CTA (adapt.md, copy and voice) |
| `assemble_each_contact_s_play_and_cadence` | Code: merges copy, enrichment and cadence (day 1 LinkedIn connect note, day 3 DM, day 4 email, day 6 call) | Their cadence |
| `save_each_contact_s_play` | Writes everything onto the contact record, keyed on LinkedIn URL | Field names (created by the build script) |

## Engine facts the blueprint depends on

- **Agent outputs are flat strings.** Every field is a string. Use the literal `NONE` when there's nothing to say, never `""`. An empty pinned value fails the next step.
- **Fill blanks in code.** Code steps write `Not on file` or `NONE` for missing data before any agent sees it.
- **Code steps have a 1 second limit and return JSON.** Keep them to logic, not network calls.
- **List mode.** A list node reads `listEntriesRef` (a path to an array). Agents in list mode receive the entry as `{{input}}`. Downstream steps read the whole list at `$.results`. Empty lists skip at no cost.
- **Rule routes.** Each route has one edge. Two either/or routes can converge on one node: the route not taken is skipped.
- **Dates.** Models don't reliably hold date windows or word counts, so the 12-month initiative filter lives in code. Set length targets about 25% under the hard limit.
- **Attribution.** Public facts belong to the company. What a colleague said on a call is "your team mentioned", never "you said".
