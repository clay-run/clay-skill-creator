# Reshaping the blueprint

Edit the working copy of the blueprint JSON, then run `scripts/build_workflow.py <file> --plan`. The plan check fails when:
- an `@reference` points at a node you removed. Fix every input and edge that used it.
- an agent prompt uses a `{{variable}}` that no input supplies. Remove the variable and every instruction that relies on it, or add the input.

It does **not** check two things, so grep for these by hand after every cut:
- the single-brace `{names}` that the brief and copy prompts read from each contact item. They must match keys that `prepare_each_contact_s_play` or `join_brief_to_contact` emit.
- the `{{…}}` expressions inside tool nodes' `inputMappingConfig`.

It also lists every record field the code nodes read. Once the CLI is signed in, run `--check` as well. It reads the workspace without writing anything, and reports which of those fields, managed functions and AI connections are missing. A field the code reads that the workspace lacks doesn't fail. It quietly becomes `Not on file`, so rename it in the code or drop that signal.

Every node has the same shape the Clay CLI takes for `clay workflows nodes create`:
- `inputSchema.properties` maps each input to a `sourceNodeId` and `sourcePath`.
- `incomingEdges` lists the parents.
- Agents carry `agentPrompt`, `agentModel` and `outputSchema`.
- Code nodes carry `code`.
- Tool nodes carry `tools[0].inputMappingConfig`.

## Swap in the seller (always)

The blueprint is Clay selling Clay. Each agent prompt says it works "for a Clay sales team", explains "where Clay fits" and "why it matters for Clay", and the brief's CTA options are Clay's own (a meeting before renewal, or a free data test). The scoring step's `Product profile` reads Clay usage fields (`Clay workspaces`, `Clay active users (30d)`). Before building for anyone else:
- **Prompts.** In every agent prompt, replace Clay with their company and product. Do the same for the one-line description of what the product does, and in `research_*` the "why it matters for Clay" relevance field.
- **Proof and CTAs.** Replace Clay's proof points and CTA options with theirs, from Phase 3.
- **Product usage.** Point `Product profile` at their product-usage fields, or set it to `Not on file`.
- **Customer story.** The copy prompts allow two fixed claims ("150+ data vendors", "100 of your target accounts"). Replace them with the user's own proof points from Phase 3, or remove them.
- **Check.** Grep the working file for `Clay`, `data test`, `competitor`, `vendor`, `renewal` and `GTM` afterwards. The only `Clay` hits left should be the Clay actions and functions the workflow calls. Each of the other words should either fit the new play or be gone. Most of the hits are in code, not prompts (see [Play constants in code](#play-constants-in-code)).

## Play constants in code

The takeout logic lives in the code nodes as well as the prompts. Change these together when the play changes:

| Node | What's takeout-specific |
|---|---|
| `identify_best_contact_at_account` | Signal weights and suppression rules. The priority formula, which leans on renewal, competitor calls and `Clay active users (30d)`. The CTA rule `"meeting" if renewal else "data test"`. The GTM title words used for seniority. The account-profile line "What similar Clay customers do". |
| `prepare_each_contact_s_play` | **A second copy of all of the above**, in `_account_logic`. Make every edit in both nodes, or the contact queue and the account disagree with no error. |
| `join_brief_to_contact` | `CTA_TRACKS` at the top, the CTA tracks the brief may pick. The last one is the default. Keep it matching the CTA rule above. |
| `assemble_each_contact_s_play_and_cadence` | The "data test" fallback CTA, and the cadence days (1, 3, 4, 6). |
| `qualify_and_parse_initiatives` | `GTM_WORDS` (the job-posting roles) and the Clay relevance wording. |
| `qualify_new_contacts_for_the_play` | The RevOps, sales and GTM title patterns that rank search results. |

## Plays that start from a person

The blueprint runs once per **account** that joins a segment. Some catalog plays start from a **person** instead: champion job change, new leader in the buying seat, and named web visitors. This is the biggest reshape in the skill, and it means editing code. Tell the user it's a bigger build than the other plays, and test it more carefully. Do it before the other recipes, then swap in the seller.

**1. The trigger.**
- A job-change signal on Audiences watches CONTACT records in people segments. Make a people segment of the people to watch first, such as past champions on closed-won deals. Then create the signal on it (`clay signals create --help`). Signals are created Paused unless you pass `--activate`, and check monthly unless you set `--schedule`.
- Build with `--signal-id <sig_…> --entity-type CONTACT` (build.md).
- **Read the trigger's output before writing any code.** This skill doesn't document where a signal puts the new company, the previous company or the new title. Build once, then read the trigger node's output schema (`clay workflows nodes get <wf> <triggerNodeId>`), or seed the test data and read a row. Map those paths, then reshape.

**2. Three nodes read the trigger as the account.** `pull_contacts_at_account` (its join key), `identify_best_contact_at_account` and `prepare_each_contact_s_play` (their `account` input, `$.fields`) all assume the trigger record is a company. With a person trigger it's the person, so every account field silently reads the wrong record. Insert these steps between the trigger and `pull_contacts_at_account`:
- **Look up the new company** in Audiences by the domain from step 1.
- **Create it if missing**, with `upsert-audiences-record` (companies, keyed on domain). Tell the user before the first run that new company records get created.
- **Look up the old company** by the previous company's domain from the signal. Don't use the person's CRM company: a CRM sync may already have moved them. The old company holds what the hook needs (the outcome, such as a `Customer results` field) and usually the rep who should send.
- **Gate on ICP.** A rules step on the new company's size, region and other must-haves (interview 2b). Stop the run here when it fails, before any research or search spends credits.

Then point all three nodes' `account` inputs at the new-company lookup. Join contacts by company domain: a newly created company has no CRM id.

**3. Put the trigger person into the contact list.** The person who moved is attached to the old company, so `pull_contacts_at_account` won't return them. Exempting them from suppression does nothing on its own. In **both** scoring nodes, add the trigger person's record to the records (dedupe by LinkedIn URL) and score them first. Exempt them from `Left company`, `Bounced` and the no-email rule, because their old address is expected to bounce. Keep `Opted out` for everyone.

**4. Replace their old email and phone.** In `prepare_each_contact_s_play`, the email and phone job lists are built from whether a contact has an email or phone, not from the `needs_email` / `needs_phone` flags. So for the trigger person, blank the stale email and phone before those lists are built. The waterfalls then look up current ones.

**5. The hook and the sender.**
- Pass the old company's outcome and the old account owner into `prepare_each_contact_s_play`'s item, and from there to the brief. Tag the outcome `[CRM]` in the brief prompt.
- Use the old account's owner as the sender, then the new company's owner, then a default the user names. A new company usually has no owner, and the template's copy would sign off "Not on file".
- Ask the user whether the copy may name the person who moved when writing to their new colleagues.

**6. Test.** A new signal has no events yet, so `test-data seed` finds nothing. Add a test row by hand in the trigger's output shape (`clay workflows test-data add --help`): a real past champion and their real new company. Test one mover whose new company is in Audiences, one whose company isn't, and one that should fail the ICP gate.

## Play catalog

Use these when the team's own plays don't fit. Each changes the trigger, the scoring and the hook. The rest of the blueprint stays.

| Play | Trigger (segment or signal) | Scoring leans on | Hook and CTA |
|---|---|---|---|
| **Competitor takeout** (the blueprint) | Accounts where a competitor came up on calls in the last 90 days | Spoke about the vendor, said they're replacing it, opportunity role | What they said, plus a public initiative. Meeting before the renewal, or a free side-by-side data test |
| **Closed-lost win-back** | Opportunities lost 3 to 12 months ago | Champion and evaluator on the lost opp, still in role | What changed since then. Short re-look |
| **Champion job change** ([starts from a person](#plays-that-start-from-a-person)) | Signal: a past champion or user starts a new company | The mover first, then their new team | "You used us at X." Intro meeting |
| **New leader in the buying seat** ([starts from a person](#plays-that-start-from-a-person)) | Signal: new VP or Head in the target persona | The new leader, then their directs | The first-90-days agenda. Point of view plus meeting |
| **Hiring for the role you serve** | Job postings for that role, posted in the last 30 days | The hiring manager's function | Help the team they're building. Meeting |
| **High-intent web visits** | Pricing or comparison page visits in the last 14 days | Named visitors, then their function leaders | The page topic, without being creepy. Answer plus meeting |
| **Product-led expansion** | Free or low-tier workspaces with rising usage | Most active users, then budget holders | Their usage. Upgrade or team rollout |
| **Event follow-up** | Event attendees and booth scans | Attendees, then their leaders | The session they attended. Follow-up meeting |

For each play, change:
- **Trigger:** the segment filter, or the signal (build.md).
- **`identify_best_contact_at_account` and `prepare_each_contact_s_play`:** the signals and weights. Both nodes carry the same scoring, so edit both ([Play constants in code](#play-constants-in-code)).
- **The two research agents:** the research question. Keep the bounded search budget and the date filter.
- **`generate_contact_brief` and the three copy agents:** the hook and the CTA track.
- **Field names:** the `Takeout ·` prefix becomes the play's name. Rename them in the JSON before building, and the build script creates the new fields.

## No target accounts

Clay sources the accounts in a small separate workflow, and the play triggers on the segment it fills:
1. Write a companies query from their ICP with `clay searches query-mode reference`. Test it with `clay searches query-mode create` and `run --limit 20`, and show the user the sample before building. Exclude what they already have with `clay.exclude_company_identifiers(@audience_segment("ALL"))`.
2. Sourcing workflow: manual or scheduled trigger → `data_source` node with `{"kind": "cpj_criteria", "entityType": "companies", "dslQuery": …}` → list-mode `upsert-audiences-record` (companies, keyed on domain) over the results.
3. Create the segment for the play (for example "Sourced: ICP fit, not yet worked") and point the play's trigger at it.

## No contacts

The blueprint already handles this. When no existing contact qualifies, the account takes the "No eligible contact" route to `find_better_fit_contacts_at_the_account`. To make search the main source:
- **Titles.** Set the target titles and seniority in its `dslQuery`. Test the query directly first: a title list that's too narrow returns nobody. Use `is_similar_to` with both "Head of …" and "Director of …" forms.
- **Ranking.** Adjust the function and level weights in `qualify_new_contacts_for_the_play`.
- **How many.** `prepare_each_contact_s_play` keeps the top search candidate only (`candidates[:1]`). Raise it to the number of contacts per account the user wants, up to 10.
- **Say it before the first run.** Search results are real people, saved into their Audiences.

## First-party data

`identify_best_contact_at_account` reads these Audiences fields, and `prepare_each_contact_s_play` reads the same ones. A missing field scores zero and nothing breaks, so map what they have and remove what they don't.

First, the join key. `pull_contacts_at_account` finds the account's contacts by `Salesforce Account ID`, on the trigger and on each person. In a workspace without that field (HubSpot, or a domain join), point it at their own key, both in that node's filter and in its input from the trigger. The build stops if a field the workflow only reads doesn't exist, so it never creates an empty join key that matches nobody.

| Signal | Field it reads (people) | Typical source | Points |
|---|---|---|---|
| Mentioned the competitor on a call | `Spoke about vendor on call`, `Vendor mentions`, `What they said on calls` | Call recordings | 60 |
| Said they're replacing it | `Said replacing` | Call recordings | 25 |
| Champion / decision maker on an opp | `Opp role` | CRM opportunity contact roles | 35 / 30 |
| Flagged champion | `Flagged champion` | CRM | 20 |
| On an open opp | `On open opp` | CRM | 15 |
| Met with us in the last 90 / 180 days | `Last meeting with us` | CRM activity | 25 / 12 |
| Emailed by us in the last 60 / 180 days | `Last email from us` | CRM or sequencer | 15 / 6 |
| Senior + GTM function | `Title`, `Job level`, `Persona` | CRM or enrichment | 30 / 15 / 8 |
| LinkedIn engagement | `LinkedIn engagements (90d)`, `LinkedIn connected to owner` | Social tool | 5 |
| Recent activity | `Last activity` | CRM | 5 |
| Suppression | `Opted out`, `Bounced`, `Left company`, `Email` | CRM or sequencer | removes the contact |

Account fields it reads include:
- Owner: `Account owner`, `Owner email`, `Owner meeting link`.
- Opportunities and calls: `Account stage`, `Open opps`, `Competitor mentions (90d)`, `Last competitor call`, `Renewal mentioned`, `Call excerpt`, `Positioning`.
- Profile: `Tech on file`, `Sales team size`, `Product usage summary`.

Then:
- **Rename** each field read in the code to the user's field name, or rename their field in Audiences.
- **No call data:**
  - Remove the call signals from the weights in both scoring nodes.
  - Rework the priority formula. It adds points for renewal, competitor calls and recent calls, so without them an account tops out near 40 and nothing is ever Hot. Lower the tier thresholds (Hot ≥ 60, Warm ≥ 35) or weight the signals they do have.
  - Remove `pull_recent_activities_and_call_transcri`, and repoint its children's edges to `identify_best_contact_at_account`.
  - Drop the `call_moments` and `moments` inputs, and the prompt text that uses them. `--plan` lists any `{{variable}}` left in agent prompts. Grep the brief and copy prompts for `{call_summary}`, which it doesn't check.
  - In the account-plan, brief and copy prompts, remove the `[Gong]` source tag and the call-first hook order.
  - Remove the call and renewal fields from `save_rollup_and_call_sheet` (`Call summary`, `Renewal raised by`, `Mention types summary`).
- **Warehouse data** (Enterprise only) arrives as ordinary Audiences fields once synced. Treat it like CRM fields.

## Third-party signals

- **Another research question:** copy `research_ai_initiatives`, change its scope block and output fields, and attach it to the same parent so it runs in parallel. Then:
  - Add it as an input on `qualify_and_parse_initiatives`.
  - Merge its lines in that node's code.
  - Keep the 12-month date filter.
- **A Clay action** (funding, tech stack, headcount): find it with `clay workflows actions` and add it as a tool node under the same parent. Pass its output to `generate_account_plan_and_call_sheet` and `generate_contact_brief` as a new input. Tag the input in the prompt as `[Public …]`.
- **A signal that should start the play:** use an `audience_signal` trigger instead of a segment trigger. Find the signal with `clay signals list` or create it (`clay signals create --help`), then build with `--signal-id` (build.md). If the signal fires on a person, follow [Plays that start from a person](#plays-that-start-from-a-person).
- **Job postings for a different role:** change the title filter on `gtm_engineer_job_postings` and the role words in `qualify_and_parse_initiatives` (`GTM_WORDS`).
- **Enrichment:** keep Enrich Person. Drop `enrich_mobile_phone` if they won't call. Its input in `assemble_each_contact_s_play_and_cadence` is optional.

## Copy and voice

The three copy prompts each have a `3. STYLE & TONE RULES` section with shared bans (no em dashes, no gendered pronouns, never name the vendor), length targets and attribution rules. To add the team's voice:
1. From their best copy, pull out patterns:
   - Opener type.
   - Sentence length.
   - How proof shows up.
   - CTA phrasing.
   - Banned words.
   - Sign-off.
2. Add a block at the top of section 3: **"Voice from our best-performing outbound"**. List the patterns as rules, plus at most two short excerpts marked *illustrative, never copy*.
3. Keep the existing bans and attribution rules. Adjust the length targets to their best performers, about 25% under the real limit.
4. Positioning, value props and case studies go into `generate_contact_brief`'s inputs or prompt, not the copy prompts. The brief picks the hook, and the copy executes it.

Re-test on the same 1 to 3 accounts after each prompt change and compare the outputs side by side.

## Writing outside Clay

Only on request, and only after the test runs look right. Add the write as a final list-mode tool node after `assemble_each_contact_s_play_and_cadence`: a CRM task, a sequencer enrollment or a Slack message. Show the user the exact payload on one test record first.
