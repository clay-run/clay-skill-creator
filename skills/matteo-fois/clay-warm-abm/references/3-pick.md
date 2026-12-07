# Phase 3 · Pick the plays

Goal: one draft workflow and one draft sequence per play the person picked, plus the people segment each sequence
reads. Free to build. Nothing runs, nothing sends.

## The plays

| Play key | When | Email 1 | Email 2 (day 3, same thread) | Writes to |
|---|---|---|---|---|
| lost_proposal | Lost in the revisit window on a timing-type reason (or lost plus a fresh signal) | Their reason, what changed since (the date they set has passed), one question | What they liked, made smaller; 15-minute look | Person the loss note names, else on the deal, else the most senior sales or revenue leader |
| stalled_deal | Open deal past its close date | The agreed next step, a neutral read on the silence, easy-to-say-no question | The likely blocker, without blame; smallest next step | Person on the deal |
| champion_moved | A past champion now works here | Congrats, true shared history, how they handle it now; no pitch | Open door, wish them well | The champion |
| engaged | Engaged (MQL) but no deal | The exact thing they engaged with, one question | Discovery question on that topic | The person who engaged |
| new_head | New sales or marketing leader (signal) | What they inherited, the first-quarter fix, light ask | What a new leader inherits in 90 days | The new leader |
| pre_hire | Hiring a first sales leader (signal) | What the hire implies, system running before they start | What the hire needs from day one | Founder or CEO |

Default: all six; new_head and pre_hire need Clay signals. Referrals are always P1 (a person reaches out).
Every play reads the company's CRM notes first (HubSpot or Salesforce), so emails come from the rep's own words.
For any other CRM there are no notes to read: the writer works from the deal and contact records, and says so.

## Steps

1. Confirm the plays from the Phase 1 coverage (`audit.py --coverage`): build the ones marked BUILD, and say why
   each skipped one was skipped (too few accounts, no contacts with email, no signals, no Slack). They are in
   `icp.json` `plays`. Removing one later only stops new P2 accounts for it.
2. **Play workflows**, one per play (draft):

   ```bash
   python3 <skill>/scripts/build_workflow.py <skill>/references/templates/workflows/play.json --icp abm/icp.json --ids abm/ids.json --workspace <id> --set PLAY=lost_proposal
   ```

   Graph: P2 segment trigger, then the CRM part for `icp.json` `crm` (all free and read-only), ending in "Gather the
   CRM context"; then the writer agent (about 0.2 credits and 1 action per account), prepare and check the copy
   (free), save drafts and a 14-day hold on the account, mark the chosen contact. Each must print `"valid": true`.
   - `hubspot`: find the HubSpot record, read its notes (object 0-46), put them in order, the deal and its people,
     the account's people. Needs `app:hubspot` in ids.json (the builder picks the only connection; else
     `clay app-accounts list --filter type=hubspot`).
   - `salesforce`: find the Salesforce record (Account id from `Sync status`), then, only when there is one, five
     read-only SOQL lookups: activity, meetings, opportunities, opportunity contacts, the account's people. Needs
     `app:salesforce`: the builder reads it from `clay workflows actions list` (the Salesforce actions'
     `availableAppAccounts`) when there is one connection; with several, it lists them to pick from.
   - `other`: one free step, no CRM reads, no connection needed.
3. **Sequence audiences** (people segments, free): `build_segments.py ... --group campaigns --count`, then
   `--apply`. Each holds the one chosen contact of every **Ready for sequence** draft of that play, with an email.
   Needs review drafts never get in.
4. **Sequences**, one per play, as drafts:

   ```bash
   python3 <skill>/scripts/build_sequence.py --play lost_proposal --icp abm/icp.json --ids abm/ids.json --workspace <id>
   ```

   Email 1 starts a thread on day 0; email 2 replies in the same thread 3 days later. Both are filled from the
   account's draft fields, so the sequence sends exactly the approved text. The lead list is the play's people
   segment. The CLI cannot launch a sequence, and you never ask it to.
5. **Optional P1 alert to Slack** (only if they want it): needs a Slack connection in Clay and a channel. Get the
   channel id with `clay workflows actions dynamic-fields ad402586-6ea0-418c-8f42-3eae964728e9
   send-message-to-channel-botname targetSlackChannel --type select --account <slack aa> --inputs '{}'`, add
   `app:slack` to ids.json, then build `references/templates/workflows/p1_alert.json` with `--set SLACK_CHANNEL=<id>`. It posts
   one message per P1 account asking a person to decide. It reads the notes the same way as the plays (the
   Salesforce part skips the contact reads), writes nothing to the CRM and sends nothing to the prospect.

## Self-check

`python3 <skill>/scripts/selfcheck.py --ids abm/ids.json --icp abm/icp.json --workspace <id> --phase 3`: one valid
play workflow with every node per play, the sequence audiences, one draft sequence with 2 steps per play, all in the
state file. Report the phase as done only after "SELF-CHECK CLEAN".

## The stop

Show a table: play, workflow (link, valid), sequence (link, draft, 2 steps), people segment (count, usually 0 until
drafts exist). Ask: "These are all drafts. Shall I write the first emails? I'll start with one account so you can
check them against its notes (Phase 4)."
