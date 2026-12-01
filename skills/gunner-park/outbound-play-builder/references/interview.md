# Interview

Ask one topic at a time. After each answer, write one line saying what you'll do with it ("Using your Salesforce opp roles for scoring"), so the user can correct you early. Keep a running answer sheet in the working folder (`play_answers.md`). It feeds Phase 4.

## 1. The play

**1a. Past plays.** "What outbound plays has your team run in the last year, and which ones worked?"
Follow-ups:
- How did you judge it? Meetings booked, pipeline, reply rate, deals.
- Who was targeted, what triggered the outreach, and what was the ask?
- What made the good ones work? A specific signal, a persona, an offer, timing.

**1b. Plays they want to run.** "What plays do you want to run that you haven't, or haven't been able to?"
Follow-ups:
- What's stopped you so far? Usually data, time or tooling.
- What would make an account a fit for it right now?

**1c. Decide (provisionally).** Say which play you'll build and why, in one line. Treat it as a working pick: confirm or switch once section 2 shows what data they have. Use the first rule that applies:
1. A wanted play whose trigger and signals the data is likely to support. Build it.
2. A past play that worked. Rebuild it with sharper signals and per-contact copy.
3. Neither. Propose two plays from the catalog in adapt.md that fit the data they have, and let them pick.

Then confirm the play in one sentence:
> "For [accounts matching X], when [trigger Y], reach [persona Z] with [hook], asking for [CTA]."

## 2. Data foundation

**2a. Target accounts.** "Do you already have a list of target accounts? Where does it live: Clay Audiences, your CRM, a spreadsheet?"
- In Audiences: ask which segment, or what filter defines the play's accounts.
- In the CRM: check that the CRM syncs into Audiences (`clay audiences list`). If it doesn't, they connect it in Clay first.
- In a spreadsheet: import into Audiences, or source fresh.
- None: "Do you want Clay to source them?" If yes, go to **2b**.

**2b. ICP** (when sourcing accounts, and for plays that start from a person, where it gates the person's new company). Turn each must-have into something a field or Clay data can check. "HR team of 5+" can't be checked directly, so ask what stands in for it, such as headcount or HR job postings:
- Industry or vertical, employee range, geography (HQ or offices).
- Must-have tech, or tech that rules an account out.
- Business model or customer type, growth signals, exclusions (current customers, open opps, competitors).
- A rough number of accounts per run.

**2c. Contacts.** "Do you have contacts at these accounts? Roughly how many per account, and how current?"
- If few or none: "Should Clay find them?" Then ask which titles and seniority count as the right person, and how many per account (the blueprint queues up to 10 and writes copy for each).
- If they have contacts: which fields mark someone as reachable (email, opt-out, bounced, left the company)?

**2d. First-party data.** "For these accounts and contacts, what do you already know that could drive the play?" Go source by source:
- **CRM**: owner and owner email, account stage and type, open opportunities and contact roles (champion, decision maker), last meeting and last email from you, opt-outs and bounces.
- **Call recordings** (Gong, Chorus and similar): mentions of competitors or pains, who said it, when, and whether a renewal came up.
- **Web visits and intent**: which pages, which people.
- **Product usage**, for PLG or existing customers: workspaces, active users, feature adoption.
- **Data warehouse**: Snowflake, BigQuery, Databricks and similar. Say plainly: *syncing a warehouse into Audiences is Enterprise only.* If they aren't on Enterprise, ask whether the same facts exist in the CRM.

For each source, record whether it exists, whether it's in Audiences already, and the field names. Unknowns are fine: the build drops a signal it can't fill.

**2e. Third-party signals.** "Outside your own systems, what tells you an account is worth reaching now, or gives you something real to say?" Offer these and let them pick:
- Company initiatives: GTM changes, AI programs, expansion, earnings commitments (research agent).
- Job postings for the roles your product helps (Clay job data).
- Funding, acquisitions, leadership hires, headcount growth.
- Tech stack: installs or removals.
- Hiring or departures of a specific persona.

Then ask: "Which enrichments do you want on each person (email, mobile, profile details)?" The blueprint has Enrich Person plus email and mobile waterfalls that run only when a value is missing.

## 3. Output and voice

**3a. Format.** State it rather than asking: each contact gets a LinkedIn connect note and DM, a cold email (subject + body) and a call package (opener, voicemail, 3 discovery questions, 3 objections with rebuttals, CTA). The account gets a plan and a call-sheet card.

**3a2. What you sell.** The blueprint's prompts sell Clay, and every one of them gets rewritten around these answers. Ask:
- "In one sentence, what does your product do, and for whom?"
- "What are two or three results customers got, with a name or number you're allowed to use?" These replace the blueprint's proof points. Use only what the user confirms is approved for outbound.
- "Where do customer outcomes live? A CRM field, a case-study list, a doc?" Plays that reference a past relationship (champion job change, win-back, expansion) need the outcome at *that* customer as an input, not a generic claim. If it isn't stored anywhere, the hook falls back to the product and the team they worked with, so say so.
- "Which CTAs does this play offer, and which is the default?" These become `CTA_TRACKS` and the scoring step's CTA rule.

**3b. Their best copy.** "Can you share your best-performing outbound: emails, LinkedIn messages, call talk tracks? Plus anything else that captures your voice: messaging docs, value props, case studies, objection handling."
Ask what made each example work, then note:
- Length.
- Opener style.
- How they use proof.
- What the CTA looks like.
- Words they never use.

**3c. Sender and CTA.**
- Which field holds the rep's name and email?
- Is there a meeting link?
- What's the default ask: meeting, free test or trial, intro? Does it change when there's urgency, such as a renewal?

**3d. Where it lands.** "Should anything go outside Clay: CRM tasks, a sequencer, Slack?" Default: Audiences only until the test runs look right.
