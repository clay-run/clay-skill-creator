---
name: call-prep-brief
description: |
  Builds a call prep workflow on Clay Audiences with the Clay CLI: for one lead, it gathers what only your company knows (CRM history, call notes, product usage at the lead's company, recent activity) and has a Claygent write a short brief for the rep, each bullet tagged with its source, plus an opener the rep can say or send. The writer uses your internal records only, never the web, and the opener never reveals that you track the lead's activity. It interviews you first (what you sell, who reads the brief, what your best reps check before a call, where your call notes and product data live, how the opener should sound) and builds the brief from your answers, not from a generic template. It saves the brief, the opener and the date on the person. Use whenever someone asks: prepare my reps for calls in Clay, write a call brief from our CRM and call notes, pre-call prep from our own data, an opener for a follow-up call, summarize a lead's history before a call. Do NOT use it to research people or companies on the web, to enrich records, to score or route leads, or to send anything to a lead.
---

# Call prep brief (what your own records say, before the rep dials)

**The best pre-call research is already in your own systems, and nobody reads it.** The lost reason from April, the line the lead said on the last call, the six people at their new company already using your free plan: each sits in a different place, and a rep with three minutes before a call opens LinkedIn instead. A web-research agent finds what everyone can find. This skill brings back what only you know.

In the reference dataset this skill was built on (fictional, see the worked example), a lead said no in April because her founder owned the budget, then changed jobs in December. Her LinkedIn says "VP Operations, Larkmesh". Her records say she told the rep "I'd buy this tomorrow if it were my call", that the reporting mattered most, and that six of her new colleagues are already on the free plan. Only the second version gets the call.

So the workflow does two separate things:

- **Gather**, in a code step: the fields, notes and activity the user chose in the interview, as plain text. Only what the user chose reaches the model.
- **Write**, in a Claygent: a brief for the rep (one bullet per thing their best reps check, each tagged with its source) and an opener for the lead.

## Declared inputs

| Input | What it is | If it is missing |
|---|---|---|
| A Clay workspace with Audiences | People records, ideally with activity (calls, meetings, emails, events) and a related company | The skill does not run |
| The Clay CLI, signed in | `clay --version` works and `clay audiences fields list --entity-type people` answers | Install and sign in first; the skill does not run |
| The leads to prepare | One record id to start, ideally someone a rep has talked to | Start with one person a rep knows well |
| Your business context | What you sell, to whom, who reads the brief and before which call | Collected in Step 1. The prompt is written from it |
| What a rep needs before a call | What your best reps check, ranked: each becomes one bullet | Collected in Step 1. No default bullets |
| Where each source lives | CRM fields, the activity that holds call notes and the key the notes are under, how product usage is stored, job change metadata, which activity counts as a recent signal | Found in Step 0, confirmed in Step 1. A source the user doesn't confirm is left out |
| The opener's rules | Where it is used (phone, email, LinkedIn), length, language, tone, phrases to avoid | Collected in Step 1 |
| Where to save | Three new people fields: brief, opener, prepared on | Names proposed in Step 1; created in Step 5 |

## What this skill touches

- **Reads** — Audiences people, their companies, their activity, and the colleagues at the same company who use the product, in your own workspace.
- **Writes** — one new workflow and one new Claygent ("Call prep" by default), three new people fields (brief, opener, prepared on), and those three fields on each person the workflow runs on for today's date.
- **Never** — deletes a record or an activity, writes to any field other than its three, overwrites a field it didn't create, publishes the workflow, approves a Clay approval request on the user's behalf, sends anything to a lead, or sends data anywhere except the Claygent step in your own Clay workspace.
- **Halts** — Step 1 other, Step 4 write-approval.

## Step 0 — Check the platform, and say where the work runs

Tell the user, in one sentence: "This reads your Audiences people, companies and activity, and writes one new workflow, one Claygent and three brief fields on the people you prepare."

**First, find this skill's own files.** This SKILL.md comes with a `scripts/` folder (the gather code step, the prompt template, the step templates and two small helpers), and every command below calls them through its absolute path, so they work from whatever folder you are in. Set `SKILL` to the absolute path of the folder this SKILL.md is in, say it to the user once, and check the files are there:

```
SKILL="<absolute path of the folder holding this SKILL.md>"
ls "$SKILL/scripts/gather_node.py" "$SKILL/scripts/brief_prompt.txt" "$SKILL/scripts/fill.py" "$SKILL/scripts/make_test_input.py" "$SKILL/scripts/templates/"
```

If any is missing, stop: only the SKILL.md was copied. Tell the user to install the whole skill (the install command on its marketplace page, or the full package unzipped into their skills folder) and start again. Never rewrite a missing script from memory: the code and templates are the tested part of this skill.

1. `clay --version` and `clay audiences fields list --entity-type people | jq -r '.data[].name'`, then the same with `--entity-type companies`. If either fails, stop: the user needs the CLI installed and signed in to the right workspace. Keep both outputs: Step 3 needs them as files.
2. Ask for two or three people a rep has actually talked to, and run `clay audiences activities list --entity-type people --entity-ids <ids> --until <a date far enough ahead to include everything>`. For each activity, note its `activityType`, its `title`, and the keys under `data` (its metadata). Look for:
   - **call notes**: a `call` or `meeting` activity, or an event, whose metadata holds the text of the notes (a key such as `notes` or `summary`). Note the key.
   - **job changes**: an activity whose metadata holds the previous title or company.
   - **signals**: anything a rep would want to know happened recently (a pricing page visit, a reply, a webinar).
3. Read the same people's records and their companies: `clay audiences records get --entity-type people --ids <ids>`, then `--entity-type companies` with the ids under `relatedRecords`. Fields come back by id; match them to the names from item 1. Note which fields hold a CRM stage, a lost reason, an owner, and any usage number on the company.
4. Check how product users are stored, if they are: either as people records (a field such as "Source = product", plus a person field holding the company name exactly as on the lead's record), or as a number on the company (active users, seats).
5. Tell the user what you found, in a few lines: the fields that could matter, the kinds of activity and what each holds, how product usage is stored. Flag anything that looks sensitive (pay, compensation, deal values, health, personal matters), in a field or inside note text: it stays out of what you propose unless the user asks for it.

Where the work runs: the lookups and the gather step are Clay's own Audiences actions and a code step, which used no credits in the reference workspace. The Claygent that writes the brief does: about 2 credits per brief there. Check the estimate Clay shows on the first run in yours.

## Step 1 — Learn what a rep needs, then turn it into a brief (interview; do not guess)

The gathering and writing logic is in this skill. What goes into the brief, from where, and how the opener sounds belongs to the user: it depends on what they sell, who calls and what their best reps already check. So ask about **their calls**, not about prompts. Propose the bullets and the wording yourself from their answers, and let them correct you.

Make a working folder outside the skill and copy the two files you will fill, so the skill's own files stay clean templates. The `CONFIG` block of the gather step is empty on purpose: it refuses to run until it holds the user's answers. The prompt has `[[FILL: …]]` markers that must all be replaced.

```
WORK=$(mktemp -d) && cp "$SKILL/scripts/gather_node.py" "$SKILL/scripts/brief_prompt.txt" "$WORK/"
```

Ask one topic at a time and wait for each answer. Write every answer down: each bullet, field and rule later in this step must trace back to one.

**If the user won't do the interview** ("just use the standard brief", "you pick"): say once, plainly, that a generic brief reads like a generic brief, and that the value here is the user's own sources, which only they can confirm. Then offer the short version, in one message:

1. What do you sell, and to whom, in one line?
2. Of the sources found in Step 0 (list them: CRM fields, call notes, product usage, job changes, signals), which should a rep see before a call? Yes or no for each. And is there anything that must never reach the model? (Name what you flagged in Step 0.)
3. Where is the opener used (phone, email, LinkedIn), and how long should it be?

From those three you can propose everything else: one bullet per source they kept, in the order CRM, call notes, product, signals, the last one ending with the first question to ask; the opener with the style rules already in the template, in English; the brief in English; "rep" as the reader; the product named as in their answer to question 1; the default field and workflow names. Anything flagged in Step 0 stays out unless they said otherwise. In the readback, say which values came from a default rather than an answer. If the user declines the short version too, or answers only some of it ("you pick the sources"), ask once for the missing answers in a single line; if they still don't give them, **stop**: do not pick sources yourself and do not build. Keep the answers they gave, and say the brief can be built as soon as they have the rest.

1. **The calls.** Ask:
   - What do you sell, and to whom, in one line? And what do your reps call the product? (Both go into the prompt.)
   - Anything a rep always keeps in mind about your market? (For example, which competitors you replace best.) Optional; it goes into the prompt as context.
   - Who reads the brief: AEs before a discovery call, SDRs before a first call, customer success before a renewal?
   - When does it run: when a lead is routed, before every meeting, on demand? Say plainly that this skill builds a workflow run on demand (one person at a time, or from another workflow); running it on routing or before meetings is the next step described in Step 7, not built here.
   - In which language should the brief be written?

2. **What a rep needs.** Ask: "Think of the three minutes before a call. What do your best reps look up, and in what order?" Get three to five answers, ranked. Each becomes one bullet, so ask for each: "Where would they find that today?" and tie it to one source from Step 0. Typical ones: what changed since the last conversation and whether the reason it didn't close still holds (CRM, job changes); what the lead cared about, in their own words (call notes); what their team already does with the product (product usage); why call now, and the first question (recent signals).

3. **The sources, field by field.** For each source the bullets need, confirm with the user exactly what is read:
   - CRM: which person fields and which company fields, by display name, with the label the rep should read ("Why we lost" for "Closed lost reason").
   - Call notes: which activities hold them (there can be several, such as calls and meetings), and under which metadata key. Show one real note from Step 0 and ask: "Is this the kind of note a rep should see?" Only the last five calls go to the writer, each cut at 1,500 characters; ask if that fits.
   - Product usage: colleagues who use the product (which person field marks them and with what value, which person field holds the company name; and should the brief name them, or only count them and list their titles?), and/or usage numbers on the company.
   - Job changes: which metadata keys hold the previous job, with a label for each.
   - Recent signals: which activities count and how far back "recent" goes (30 days unless they say otherwise). A signal can carry what the activity says, from a metadata key (the text of an email reply, for example), cut at 300 characters: ask for which ones the rep needs the words, not just the date. Signals are listed by date; if one matters most ("the security questionnaire is the strongest sign"), say so in that bullet's wording. One activity can feed two bullets: a job change can be in the CRM history and a signal.

   Then ask: **"Is there anything here the model should never see?"** (deal values, personal notes, health data in a call note). A prompt is a destination: leave out what the user names, and say in the readback exactly what will be sent.

   A field or a whole source can be left out exactly. Something **inside** note or reply text cannot: when the user wants to keep a source but not part of what it says ("keep the call summaries, but no salary details"), give them the choices and let them pick, without calling any of them a guarantee:
   - leave that source out;
   - drop every sentence containing words they name (`DROP_SENTENCES_WITH`, for example "salary", "compensation"): a word filter, so a sentence that says it another way still goes through;
   - send fewer calls (`MAX_CALLS`), which limits how much goes, not what;
   - add a rule to the prompt that the brief and opener never repeat it: this controls what is written, not what is sent;
   - clean the notes where they come from, outside this skill.
   Say in the readback which of these is in place and what can still reach the model.

4. **The opener.** Ask where it is used (said on the phone, the first lines of an email, a LinkedIn message), how long (sentences or words), in which language, in what tone, and which phrases to avoid (their own banned list). If the language depends on the lead and a field holds it ("Preferred language"), add that field to the CRM fields and tell the opener to follow it, with a fallback ("French if FR, English otherwise"). One rule is not up for discussion: the opener never mentions page visits, post likes or anything else that reveals the lead's activity is tracked. Those are for the rep only.

5. **Names.** Propose the names of the three people fields ("Call brief", "Opener", "Brief prepared on") and of the workflow and the Claygent ("Call prep"). Each field must be new or used only by this workflow: it is overwritten on every run.

**Example brief, only if the user asks for one.** The Representative output section below shows one, from one fictional help-desk company. It shows the shape of an answer; never copy its bullets unless the user has said those are what their reps check.

Write the answers into the working copies:

- The working copy of the gather step: `PRODUCT`, `PERSON_FIELDS` and `COMPANY_NAME_FIELD` (checked against the field names from Step 0), then each source the user confirmed. A signal or call-notes rule recognizes an activity by `type` (the activity type), `title_contains`, or `metadata` values, as seen in Step 0; `text` names the metadata key whose words are sent. Leave out every source the user didn't confirm: the writer then reads "Not available: this source is not set up."
- The working copy of the prompt: replace every `[[FILL: …]]` marker with their answers (a marker that says "or nothing" may be replaced by nothing). Rules the user adds for both the brief and the opener, such as never repeating pay details, go in the marker for added rules. The bullets go one per line, in their order, each ending with its source tag: `[CRM]`, `[Call notes]`, `[Product]` or `[Signals]`. Keep the rest of the template: the internal-records-only rule and the no-tracking rule are part of the skill.

Read both back to the user in plain language: the bullets in order with their sources; every field, note and activity that will be sent to the model; the opener's rules; the names. Mark every value that came from a default rather than one of their answers, and wait for their yes. This is the Step 1 halt.

## Step 2 — Decide the save rule

The brief is saved only when the run's date is **today** (UTC): leave `as_of` empty, or pass today. Any other date is a replay: the brief is written from the activity up to that date and shown, never saved. It answers "what would the rep have known before the call on the 3rd?" without touching the record. CRM and company fields are always read as they are now, even on a replay. Tell the user this once; it is not configurable in this skill.

## Step 3 — Free checks before anything is written

1. The working copy must compile and must not raise "CONFIG is not filled in", and the prompt must have no marker left. Both commands print nothing when it's right:
   ```
   python3 -m py_compile "$WORK/gather_node.py"
   grep -n '\[\[FILL' "$WORK/brief_prompt.txt"
   ```
2. Gather one real person in Clay's sandbox, from what the CLI read in Step 0. Save the outputs of the Step 0 commands as files in `$WORK` (fields lists, the person, their company, their activity, and, if product users are people records, two or three colleagues by id), then:
   ```
   python3 "$SKILL/scripts/make_test_input.py" --person-fields "$WORK/people_fields.json" --company-fields "$WORK/company_fields.json" \
     --person "$WORK/person.json" --company "$WORK/company.json" --activities "$WORK/activities.json" \
     [--colleagues "$WORK/colleagues.json"] > "$WORK/test_input.json"
   clay workflows code test --file "$WORK/gather_node.py" --inputs "$WORK/test_input.json"
   ```
   It must answer `"success": true`. Show the user the four gathered texts (`crm_history`, `call_notes`, `product_usage`, `recent_signals`) and ask: "Is this what a rep should know about this person, and is anything here that shouldn't go to the model?" A source that reads "not set" or "No calls on record." for someone who has them means a field name or a rule is wrong: fix it and run again. With `as_of` left out, `save` must be true.

## Step 4 — One gate: the fields, the workflow, the Claygent, the first run

Show the user, in one message, then wait for their yes (the Step 4 halt):

- the three people fields that will be created: brief (text), opener (text), prepared on (date);
- the workflow that will be created, and its steps (eight, or seven without the colleague lookup), and the Claygent it creates;
- exactly what is sent to the model on each run: the fields, notes and activity listed in the Step 1 readback, and nothing else;
- the cost: Claygent credits on every run (about 2 per brief in the reference workspace);
- that the first run will be on one person they name, that Clay will hold it for their approval, and that it will write the three fields on that person.

## Step 5 — Build

Every script is called through `$SKILL` (Step 0), so run from any folder; the filled templates go to the working folder.

1. Check the names are free: `clay workflows list | jq -r '.data[] | select(.name == "<workflow name>") | .id'` and `clay claygents list --search "<Claygent name>" | jq -r '.data[] | select(.name == "<Claygent name>") | .id'` must print nothing. If either prints an id, stop and ask the user for another name.
2. Create the three fields: `clay audiences fields create --entity-type people --name "<name>" --data-type <text|text|date>`. Note each id (F_BRIEF, F_OPENER, F_PREPARED_ON). If product users are people records, note the ids of the marker field (F_MARKER) and of the person field holding the company name (F_COMPANY) from the Step 0 fields list.
3. `clay workflows create --name "<workflow name>"` → W. Then the trigger, with `as_of` optional (empty means now):
   `clay workflows triggers create W --input '{"triggerType":"manual","inputSchema":{"type":"object","properties":{"record_id":{"type":"string"},"as_of":{"type":"string"}},"required":["record_id"]}}'` → its `workflowNodeId` is TRIGGER.
4. Create the steps in order with [scripts/fill.py](scripts/fill.py), which fills the ids and embeds your working copies. Check each create returns a `nodeId` before the next:
   - [scripts/templates/1_read_events.json](scripts/templates/1_read_events.json) `TRIGGER=` → EVENTS
   - [scripts/templates/2_look_up_person.json](scripts/templates/2_look_up_person.json) `TRIGGER= EVENTS=` → PERSON
   - [scripts/templates/3_look_up_company.json](scripts/templates/3_look_up_company.json) `PERSON=` → COMPANY
   - Only if product users are people records: [scripts/templates/4_find_colleagues.json](scripts/templates/4_find_colleagues.json) `PERSON= COMPANY= F_COMPANY= F_MARKER= "MARKER_VALUE=<the value that marks a product user>" "COMPANY_FIELD_NAME=<display name of the person field holding the company name>"` → COLLEAGUES
   - The gather step, with the override that embeds your working copy (below): [scripts/templates/5_gather.json](scripts/templates/5_gather.json) `TRIGGER= EVENTS= PERSON= COMPANY= COLLEAGUES=`, or without the colleague step [scripts/templates/5_gather_no_colleagues.json](scripts/templates/5_gather_no_colleagues.json) `TRIGGER= EVENTS= PERSON= COMPANY=` → GATHER
   - [scripts/templates/6_write_brief.json](scripts/templates/6_write_brief.json) `GATHER= "AGENT_NAME=<Claygent name>"` with the override that embeds your working copy of the prompt (below) → BRIEF
   - [scripts/templates/7_todays_brief.json](scripts/templates/7_todays_brief.json) `GATHER= BRIEF=` → CHECK
   - [scripts/templates/8_save_brief.json](scripts/templates/8_save_brief.json) `TRIGGER= GATHER= BRIEF= CHECK= F_BRIEF= F_OPENER= F_PREPARED_ON=`

   Each one:
   ```
   python3 "$SKILL/scripts/fill.py" "$SKILL/scripts/templates/<template>" KEY=id … > "$WORK/step.json" && clay workflows nodes create W --input "$WORK/step.json"
   python3 "$SKILL/scripts/fill.py" "$SKILL/scripts/templates/5_gather.json" TRIGGER=… EVENTS=… PERSON=… COMPANY=… COLLEAGUES=… gather_node.py="$WORK/gather_node.py" > "$WORK/step.json"
   python3 "$SKILL/scripts/fill.py" "$SKILL/scripts/templates/6_write_brief.json" GATHER=… "AGENT_NAME=Call prep" brief_prompt.txt="$WORK/brief_prompt.txt" > "$WORK/step.json"
   ```
   `fill.py` stops with "missing ids for: …" or "empty id for …" when an id is missing.
5. `clay workflows graph validate W` must say `"valid": true`.

## Step 6 — Run, read with a rep, and give one verdict

1. Run it on the person from Step 3: `clay workflows runs test W --inputs '{"record_id":"<id>"}'`. A new workflow's first run returns `approval_required`: that is Clay holding it for a human, not a failure. Never approve it yourself. Show the user the exact command from `.error.details.actionApprovalRequestId` in its own code block, `clay approvals approve <request id>`, and say that adding `--always-allow` lets later runs of this workflow go through without asking. Approving starts the run.
2. Read the result: `clay workflows runs steps W <runId> | jq -r '.data[] | select(.nodeName=="Write the brief and opener") | .stepOutputs.structuredOutputs | "\(.brief)\n\n\(.opener)"'`.
3. **Check every fact.** Put the brief next to the gather step's output from the same run (the step named "Gather what we know"). Every name, date, number and quote in the brief must appear there. A fact that doesn't is invented: tighten the prompt (for example "quote only sentences that appear in the call notes") and run again.
4. Run it on two more people: one with a full history and one with almost nothing (no calls, no product users). The thin one must say there is nothing on record, not fill the gap.
5. Ask the user to have a rep read the three briefs: "Would you have made this call differently with it? Is anything missing, wrong, or noise?" Change a bullet or the opener in the working copy of the prompt and push only the prompt:
   ```
   python3 -c "import json,sys;print(json.dumps({'agentPrompt':open(sys.argv[1]).read()}))" "$WORK/brief_prompt.txt" > "$WORK/prompt.json" && clay workflows nodes update W BRIEF --input "$WORK/prompt.json"
   ```
   A missing source goes back to Step 1, topic 3.
6. **Optional, and worth it: replay a past call.** Ask for a call that happened recently, with its date. Run with `"as_of"` set to the day before. Replays never save. Ask the rep who made the call: "Would this brief have helped?"
7. The verdict is single-valued: **keep it** or **adjust it** (back to Step 1 for the bullet, source or opener rule named, then re-run).

## Step 7 — Deliver

Give the user the workflow URL, the readback from Step 1 (bullets, sources, what reaches the model, opener rules), and the briefs from Step 6. Then say what comes next, without doing it: trigger it where reps work (when a lead is routed to a rep, or before each meeting on the calendar), and put the brief where the rep will see it (the CRM task, the Slack alert, the meeting invite).

## Representative output

What a rep reads, shown on the reference dataset (fictional people, a help desk selling to startups). The bullets and their order came from that company's answers in Step 1.

### The brief

```
- Priya moved from Brambletick to Larkmesh as VP Operations at a 120-person Series B company; the prior loss was because Brambletick's founder owned spend and deferred until the next round, so whether that constraint still applies at Larkmesh is unknown. [CRM]
- Priya said, "I'd buy this tomorrow if it were my call," and later that first-response-time reporting "was the part that mattered most." [Call notes]
- Six Larkmesh Support Agents use TicketHeron's free plan, and all six were active in the last 30 days. [Product]
- Priya joined Larkmesh on Dec 8, commented on a TicketHeron post about support handoffs on Dec 10, and visited pricing on Dec 14; ask, "How are support handoffs and first-response-time reporting working at Larkmesh today?" [Signals]
```

### The opener

```
When we spoke at Brambletick, you said first-response-time reporting mattered most, but the founder owned spend and chose to wait for the next round. Now that you've joined Larkmesh as VP Operations, would it make sense to revisit how your team handles support handoffs and response-time reporting?
```

Saved on the person: the brief, the opener, and prepared on `2026-12-15`. The pricing visit and the LinkedIn comment are in the brief for the rep and absent from the opener.

## Clay actions used

All three are Clay's own Audiences actions; in the reference workspace none of them used credits. The Claygent step does.

- Read the lead's activity: `get-audiences-activity`, package `b1ab3d5d-b0db-4b30-9251-3f32d8b103c1`
- Look up the person, their company and their colleagues: `lookup-in-audiences`, package `b1ab3d5d-b0db-4b30-9251-3f32d8b103c1`
- Save the brief: `upsert-audiences-record`, package `b1ab3d5d-b0db-4b30-9251-3f32d8b103c1`

## What this skill does not claim

- The brief is written by a language model. The prompt keeps it to the gathered records and Step 6 checks every fact, but a run can still phrase something wrong; the rep reads it before using it.
- Clay's models have web search available; the prompt tells the writer not to use it, which is an instruction, not a technical block.
- The wording changes from run to run; the facts come from the same records.
- The full eight-step workflow was built from these templates and run end to end in one Clay workspace on a 48-person reference dataset: a replay wrote a brief and saved nothing, a run for today saved the brief, the opener and the date. It has not been run on a production CRM, and it has not been measured against call outcomes.
- The example brief comes from one fictional company; its bullets are not a recommended structure.
- Colleagues are found by an exact match on a person field holding the company name, so a colleague whose company is spelled differently is missed.
- Call notes are read from activity metadata. Notes kept only in a transcript, an attachment or another tool are not read unless they are synced onto the activity.
- On a replay, activity stops at the date asked for, but CRM and company fields are read as they are now.
- Only the last five calls reach the writer, each cut at 1,500 characters (`MAX_CALLS`, `MAX_NOTE_CHARS`), and the text a signal carries is cut at 300 (`MAX_SIGNAL_CHARS`).
- Fields and whole sources can be kept out of the prompt exactly; text inside a note or a reply cannot. `DROP_SENTENCES_WITH` is a word filter, and a prompt rule against repeating something controls what is written, not what is sent.
- The workflow runs on demand. The opener's language can follow a field on the lead; the brief is written in one language.
- Triggering it from routing or the calendar, and pushing the brief into the CRM or Slack, are described in Step 7 but not built by this skill.
- The save rule uses UTC dates, so a run just after midnight UTC saves under the new day.

## What good looks like

- Every source the user confirmed shows real content for the Step 3 person, and nothing they excluded appears in the gathered text.
- Every fact in the brief appears in the gather step's output from the same run.
- A lead with no history gets a short brief that says so, not a confident one.
- The opener refers to things the lead knows you know (the last conversation, their new role), never to what they did on your website.
- A rep reads the brief in under a minute and knows the first question to ask.

## Rules

- Never rewrite or approximate a missing script or template: install the whole skill.
- Never guess a source, a field name or a metadata key: read it from the workspace and confirm it with the user.
- Ask about the user's calls, not about prompts: the user says what reps need, the skill proposes the bullets, the user corrects them. Every bullet must trace back to an answer.
- Never copy the example brief's bullets as the answer. Show it only if the user asks for an example.
- Never fill `CONFIG` or the prompt with your own guesses because the user won't answer. Offer the three-question short version; if they decline it too, stop.
- Send the model only what the user confirmed in Step 1, and nothing they asked to keep out.
- When the user wants a source kept but part of its text out, give them the choices in Step 1, topic 3, and say plainly what can still reach the model. Never present a word filter or a prompt rule as a guarantee.
- Keep the internal-records-only rule and the no-tracking rule in the prompt.
- Never approve a Clay approval request; give the user the command.
- Never write to any field other than the three brief fields, and never reuse a field that holds other data.
- Always pass the date explicitly when replaying; leave it empty only for "now".

## Worked example

A help desk selling to startups prepares its AEs for follow-up calls. In the interview, the founder says their best AE checks four things before a call: what changed since the deal was lost, what the lead said on past calls, whether their team already uses the free plan, and what they did recently. Those became the four bullets, tagged [CRM], [Call notes], [Product] and [Signals]. The sources were the CRM stage field, the call notes under the `notes` key of call activities, the job change metadata (previous title, company, stage, size), colleagues whose "Source system" is "product" at the same company, the company's free plan user count, and pricing, LinkedIn and job change events from the last 30 days. The opener: two sentences said on the phone, 45 words at most, no "just checking in", no exclamation marks.

- **Priya**, who said no in April and changed jobs on December 8, gets the brief above: the old objection to requalify, her own words, six colleagues on the free plan, and a first question.
- **Nadir**, Director of Operations at another company, has never had a call. His brief says there are no call notes instead of inventing any, and counts the three colleagues on the free plan with their roles.
- Replayed on December 1, before her move, Priya's brief has no job change and no December signals: the rep would have seen a closed-lost lead with nothing new.
