# Phase 4 · Write the emails

Goal: two emails per P2 account, written from the rep's own CRM notes (other CRMs: the deal and contact records),
checked, and saved as drafts on the account. Ramp, don't blast: 1 account, then 3, then 10, then the rest, each batch on a yes with an estimate and
checked before the next. Nothing sends.

## The email standard

- Email 1 (day 0): subject (2 to 4 lowercase words) and three short paragraphs, **55 to 90 words**.
- Email 2 (day 3, reply in the same thread): two short paragraphs, **30 to 60 words**. It stands alone and never
  refers to email 1.
- Every claim traces to a note or a CRM field. No invented people, facts, numbers, dates, quotes or offers.
- Written as the person who had the conversation ("you mentioned"), never naming notes, a debrief, the CRM, its
  name (HubSpot, Salesforce) or Clay. Only say "the date you set has passed" when it has.
- No prices, discounts, guarantees, links, em or en dashes, exclamation marks, buzzwords, or "following up" lines.
- The one proof sentence (if the person gave one) only word for word, and only where the play allows it.
- The copy check enforces the rules it can (counts, banned phrases, dashes, links, greeting, numbers, proof wording,
  contact id). Anything it flags, or any risk the writer flags, makes the draft **Needs review**, and Needs review
  drafts never reach a sequence.

**The bar** (gold standard, a made-up demo company). Closed lost note: "Board wants profitability first ... Ask me
again after June. ... liked the three-week setup and working inside Salesforce. Next step: revisit in June 2026."

> Back in December, Falconwell put the ABM program on hold while the board focused on getting profitable. That made
> sense, and we left it there.
>
> We're past the June you mentioned. Assuming client concentration still worries you, I'd show what the plan looks
> like now, built so pipeline doesn't lean on a few clients.
>
> Is profitability where the board wanted it?

Email 2: "You liked that the setup took three weeks and that we would work inside Salesforce. That can start small:
one channel, working the accounts already in your CRM, on the tools you already run. / Would 15 minutes, no
commitment, fit this quarter?" (61 and 42 words.)

## Steps

1. **Pick the first account.** From the play's P2 segment:
   `clay audiences records search-ids --entity-type companies --audience-id <P2 seg> --limit 5`, then
   `records get` to show names. Prefer one with a closed lost note (for lost_proposal).
2. **Ask with the estimate**: `clay workflows estimate-credits <play wf>`, quoted as "about X, up to 2.5 x X" per
   account (about 0.2, up to 0.5: the writer agent's cost varies with the notes and deal it reads). "Write
   the emails for <company>? About <x> credits. It reads their CRM notes, writes both emails and saves them on
   the account as a draft. Nothing is sent."
3. On yes: `clay workflows runs test <play wf> --audience-segment <P2 seg> --record-ids <ids>`. Approval required:
   follow `safety.md`. Poll `clay workflows runs list <wf> --limit 5` and `clay workflows runs get <runId>` until
   done; `runs get` also gives the real spend. If it failed, `clay workflows runs steps <wf> <runId>` shows which step and why; see `troubleshooting.md`.
4. **Show the result next to its source.** Read `runs steps` for the note text the writer saw ("Put the notes in
   order" output) and the account fields (Play Brief, Email Subject, Email P1 to P3, Email 2 P1 and P2, Play Status).
   Show: the closed lost note (or the record facts used), then email 1 and email 2, the word counts, the contact and
   why them, and the status. Check by eye: the reason and date match the note, the right person, nothing invented.
   You may also run `python3 <skill>/scripts/check_copy.py --icp abm/icp.json --play <play> --draft <fields.json>`.
5. **Check the batch** (also for this first account):

   ```bash
   python3 <skill>/scripts/check_batch.py --ids abm/ids.json --workspace <id> --accounts <ids of this batch>
   ```

   Word counts (55 to 90, 30 to 60), status, grounding (the brief's "Why now" names a dated note or a record field),
   contact chosen, and the Needs review rate. Exit 2 means STOP: over 30% Needs review, or a draft that does not say
   where it came from. Explain the cause in plain words, fix it (data, prompt answers in `icp.json`, banned list),
   rebuild the workflow (the builder updates in place) and rerun those accounts. Never suggest a bigger batch after
   a STOP.
   Then `python3 <skill>/scripts/selfcheck.py --ids abm/ids.json --icp abm/icp.json --workspace <id> --phase 4
   --play <play> --accounts <ids>`: drafts written, word counts, contact marked, in the sequence audience.
6. Ask: "Are these good enough to write the next ones like this?"
7. **Then 3, then 10**, same flow: estimate (`estimate-credits` x accounts, say "estimate"), yes, run, check_batch,
   show. Real spend from `clay workflows runs get` next to the estimate each time.
8. **The rest** of the P2 segment only on an explicit yes: count with `search-count`, estimate (count x per-run
   estimate), say it out loud, then `runs test --record-ids` with the ids (up to 10,000 per call; batch beyond).
   Run check_batch on a sample of 20 from the result. Stop if spend runs over the estimate.

The CRM reads are first exercised on the first account's run here: confirm in `runs steps` that "Gather the CRM
context" shows its notes and people. HubSpot: "Read the notes in HubSpot" returned the notes. Salesforce: "Find the
Salesforce record" found an Account id and the five "Read ... in Salesforce" steps ran; no id means the reads were
skipped and the email comes from the record alone. If a read returned nothing for an account that has notes in the
CRM, stop and see `troubleshooting.md`. For any other CRM there is nothing to check here: the context says no notes
were read.

## Getting ready to send (the person does this in Clay)

The skill never launches anything. Tell them, as steps:
1. Read the drafts: Audiences, the play's P2 segment, columns Play Brief, Email Subject, Email P1 to P3, Email 2.
   Fix or clear anything they do not like; Needs review accounts stay out of the sequence.
2. Connect a sending mailbox in Sequencer (Settings, mailboxes). Then attach it to the sequence (in Clay, or
   `clay sequences update <id> --input '{"settings":{"senderAccountIds":["<mailbox id>"]}}'` from
   `clay sequences options` after their yes).
3. Open the sequence (link), check the preview for one lead, then launch it themselves.
Once launched, people who enter the sequence's segment are enrolled (Clay bills 1 action per lead), and Clay
rechecks segment membership and reads the latest field values before each send.

## The stop

After each batch: the emails next to their notes, the statuses, real spend vs estimate. One question: "Approve
these drafts, change something, or stop here?"
