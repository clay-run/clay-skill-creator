import json
import re
from datetime import datetime, timedelta, timezone

# "Prepare and check the copy": turns the writer agent's fields into the play brief and the email fields, and
# runs fixed checks. Any finding makes the draft "Needs review", which never reaches a campaign.
# Clay code node: Python standard library only. __PLAY__ and the ICP block are filled in by scripts/render.py.
ICP = json.loads(r'''__ICP_JSON__''')
DEFAULT_PLAY = "__PLAY__"

COOLDOWN_DAYS = int(ICP.get("cooldown_days") or 14)
EMAIL1_WORDS = (55, 90)
EMAIL2_WORDS = (30, 60)
SUBJECT_MAX_WORDS = 5
PLAYS = {"lost_proposal": "Lost proposal", "stalled_deal": "Stalled deal", "champion_moved": "Champion moved",
         "engaged": "Engaged, no deal", "new_head": "New sales leader", "pre_hire": "Pre-hire",
         "site_segment_page": "In-market segment fit"}
# Plays whose email 1 carries the user's proof sentence. Every other play keeps email 1 free of proof.
PROOF_IN_EMAIL1 = {"new_head", "pre_hire"}
NO_RISK = {"", "none", "n/a", "no", "-", "null", "none."}
# Phrases a draft must never contain: leaked instructions, offers nobody made, tracking talk, follow-up cliches,
# and anything that tells the prospect where the facts came from (notes, CRM, Clay).
BANNED = ["re-pitch", "repitch", "reduced rate", "discount", "% off", "special offer", "free trial", "visited our",
          "saw you on our", "on our website", "your visit", "tracking pixel", "we tracked", "tracking your", "as an ai", "i hope this finds you",
          "following up", "follow up on my", "just checking in", "check in once", "checking in", "circling back", "reaching out",
          "quick note", "quick question", "money back", "money-back", "guarantee", "risk-free", "no cost",
          "full refund", "great fit", "most companies", "most teams", "most people", "bump this", "bumping this",
          "resurfacing", "floating this", "simpler first step", "from the record", "one more fact", "new angle",
          "one more thought", "quick follow", "previous email", "last email", "my email", "as mentioned",
          "following on", "curious", "stayed with me", "the record shows", "records show", "our records",
          "our notes", "my notes", "the notes", "your notes", "debrief", "in our crm", "our crm", "crm record",
          "hubspot notes", "hubspot record", "our hubspot", "salesforce notes", "salesforce record", "our salesforce",
          "in clay", "clay record", "clay audiences", "according to our",
          "leverage", "synergy", "seamless", "cutting-edge", "innovative", "empower", "last touch", "touchpoint",
          "deal stage", "pipeline stage", "meant a lot", "it showed", "really enjoyed", "took the slot",
          "happens often at this stage", "usually go quiet", "usually goes quiet"]
BANNED += [b.lower() for b in (ICP.get("banned_extra") or []) if str(b).strip()]
# Words that show the draft leaned on a score or enrichment field instead of the CRM or the notes. Kept narrow for
# the emails (real copy says "a priority" or "the ABM program"); wider for why_now, which must name a note or field.
LEAK_EMAIL = ["score", "scoring", "scored", "tier a", "tier b", "tier c", "rationale", "enrichment", "fit line",
              "intent score", "play brief", "claygent"]
LEAK_WHY = LEAK_EMAIL + ["tier", "lane", "priority", "warmth", "rescore", "cooldown"]
PROOFS = [p.strip() for p in (ICP.get("proof") or []) if str(p).strip()] if ICP.get("use_proof") else []
KEYS = ("account_id", "play", "company", "best_contact_name", "best_contact_title", "contact_reason", "channel",
        "why_now", "subject", "para_1", "para_2", "para_3", "linkedin_note", "risk_flags", "email2_p1", "email2_p2",
        "best_contact_id", "best_contact_email", "deal_contact_names", "deal_contact_emails", "account_people",
        "crm_notes", "people_source", "chosen_id", "chosen_name")
NUM = re.compile(r"\$\s?\d[\d.,]*\s?[kmb]?\+?|\d+(?:\.\d+)?\s?%|\b\d[\d,]*\+")


def _s(v):
    return "" if v is None else str(v).strip()


def _words(text):
    return len(re.findall(r"[A-Za-z0-9$%'’-]+", text))


def _has(low, phrase):
    """Phrase match on word edges, so "our crm" does not match "your crm"."""
    pre = r"\b" if phrase[:1].isalnum() else ""
    post = r"\b" if phrase[-1:].isalnum() else ""
    return re.search(pre + re.escape(phrase) + post, low) is not None


def _named(person, notes):
    """True when the notes mention this person by full name (any case) or by first name as a capitalized whole word
    in the original notes, so 'will' or 'mark' never match. A capitalized month can still match a person named June:
    that fails safe to Needs review."""
    person = person.strip()
    first = person.split(" ")[0] if person else ""
    if not person:
        return False
    if _has(notes.lower(), person.lower()):
        return True
    first = first[:1].upper() + first[1:].lower()
    return len(first) > 1 and re.search(r"\b" + re.escape(first) + r"\b", notes) is not None


def _norm(text):
    return " ".join(text.replace("’", "'").lower().split())


def _numbers(text):
    return {x.replace(" ", "").lower() for x in NUM.findall(text.lower())}


ALLOWED_NUMBERS = set()
for _p in PROOFS:
    ALLOWED_NUMBERS |= _numbers(_p)
    ALLOWED_NUMBERS |= {x.rstrip("+") for x in _numbers(_p)}


def _proof_issues(text, allowed_here):
    """Numbers must come from a verified proof sentence, quoted word for word as its own sentence."""
    out = []
    low = _norm(text)
    found = _numbers(text)
    if [x for x in found if x not in ALLOWED_NUMBERS]:
        out.append("unverified number")
    for p in PROOFS:
        pn = _numbers(p)
        if pn and pn & found:
            if not allowed_here:
                out.append("proof point not allowed in this email")
                continue
            pl = _norm(p)
            i = low.find(pl)
            if i < 0 or (i > 0 and low[i - 2:i] not in (". ", "? ")):
                out.append("proof not word for word")
    return out


def _common(text, first, name):
    out = []
    low = text.lower()
    hits = [b for b in BANNED if _has(low, b)]
    if hits:
        out.append("banned phrase: " + ", ".join(hits))
    if "\u2014" in text or "\u2013" in text:
        out.append("dash")
    if "http" in low or "www." in low:
        out.append("link")
    if "!" in text:
        out.append("exclamation mark")
    if low.startswith(("hi ", "hi,", "hello", "hey ", "dear ")):
        out.append("greeting")
    if name and first and low.startswith(first.lower()):
        out.append("starts with their name")
    return out


def handler(context):
    d = {}
    for k in KEYS:
        try:
            d[k] = context.get_input(k)
        except Exception:
            d[k] = None
    now = datetime.now(timezone.utc)
    play = _s(d["play"]) or DEFAULT_PLAY
    name, title = _s(d["best_contact_name"]), _s(d["best_contact_title"])
    first = name.split(" ")[0] if name else ""
    channel = "linkedin" if _s(d["channel"]).lower().startswith("linked") else "email"
    subject = " ".join(_s(d["subject"]).split())
    paras = [" ".join(_s(d[k]).split()) for k in ("para_1", "para_2", "para_3")]
    body = "\n\n".join(p for p in paras if p)
    fparas = [" ".join(_s(d[k]).split()) for k in ("email2_p1", "email2_p2")]
    follow = "\n\n".join(x for x in fparas if x)

    issues = []
    if any(not p for p in paras):
        issues.append("needs exactly 3 paragraphs")
    n = _words(body)
    if n > EMAIL1_WORDS[1]:
        issues.append(f"{n} words, over {EMAIL1_WORDS[1]}")
    elif n < EMAIL1_WORDS[0]:
        issues.append(f"{n} words, under {EMAIL1_WORDS[0]}")
    issues += _common(body + "\n\n" + subject, first, name)
    if paras[0].startswith("I "):
        issues.append("opens with I")
    if any(p.startswith("Most ") for p in paras):
        issues.append("paragraph starts with Most")
    if not subject:
        issues.append("no subject")
    elif len(subject.split()) > SUBJECT_MAX_WORDS:
        issues.append("subject over 5 words")
    if subject != subject.lower():
        issues.append("subject not all lowercase")
    issues += _proof_issues(body + " " + subject, play in PROOF_IN_EMAIL1)

    fissues = []
    if any(not x for x in fparas):
        fissues.append("needs 2 paragraphs")
    fn = _words(follow)
    if fn > EMAIL2_WORDS[1]:
        fissues.append(f"{fn} words, over {EMAIL2_WORDS[1]}")
    elif fn < EMAIL2_WORDS[0]:
        fissues.append(f"{fn} words, under {EMAIL2_WORDS[0]}")
    fissues += _common(follow, first, name)
    fissues += _proof_issues(follow, True)
    w1, w2 = re.findall(r"[a-z0-9$%'-]+", body.lower()), re.findall(r"[a-z0-9$%'-]+", follow.lower())
    runs1 = {tuple(w1[i:i + 10]) for i in range(len(w1) - 9)}
    if any(tuple(w2[i:i + 10]) in runs1 for i in range(len(w2) - 9)):
        fissues.append("repeats email 1 (10 or more words in a row)")
    if fissues:
        issues.append("email 2: " + ", ".join(fissues))

    leaks = [w for w in LEAK_EMAIL if _has((body + " " + subject + " " + follow).lower(), w)]
    if leaks:
        issues.append("mentions scoring or enrichment: " + ", ".join(leaks))
    wleaks = [w for w in LEAK_WHY if _has(_s(d["why_now"]).lower(), w)]
    if wleaks:
        issues.append("why now cites a scoring or enrichment field, not the CRM or a note: " + ", ".join(wleaks))
    rleaks = [w for w in LEAK_WHY if _has(_s(d["risk_flags"]).lower(), w)]
    if rleaks:
        issues.append("risk flag cites a scoring or enrichment field (ignore it, check the CRM): " + ", ".join(rleaks))
    # The chosen contact must be one of this account's people in the CRM (by name: a CRM often has no emails), the
    # Clay person found by the email the writer chose must carry the same name, the person on the deal when the deal
    # has people (unless the notes name someone else), and the person the notes name, if any. When the CRM was not
    # read (people_source "clay": a CRM other than HubSpot or Salesforce, or no Salesforce id), the account agent picks
    # from this account's contacts in Clay, so the id it returned must be the Clay id found for that email.
    people = []
    for line in _s(d["account_people"]).splitlines():
        pname, _, pmail = line.partition("|")
        if pname.strip():
            people.append((pname.strip().lower(), pmail.strip().lower()))
    email = _s(d["best_contact_email"]).lower()
    notes = _s(d["crm_notes"])  # original case: first names match only as capitalized words
    in_clay = _s(d["people_source"]).lower() == "clay" and not people
    if not people and not in_clay:
        issues.append("no people found for this account")
    elif name:
        if people and name.lower() not in [p[0] for p in people]:
            issues.append("contact is not one of this account's people")
        clay_id = _s(d["chosen_id"]).split(".")[0]
        if not clay_id.isdigit():
            issues.append("no Clay person has that email")
        elif _s(d["chosen_name"]).lower() != name.lower():
            issues.append("contact name does not match the Clay person with that email")
        elif in_clay and _s(d["best_contact_id"]).split(".")[0] != clay_id:
            issues.append("could not confirm the contact is one of this account's people (the writer's id is not the Clay id for that email)")
    deal_list = [x.strip().lower() for x in _s(d["deal_contact_names"]).split("|") if x.strip()]
    named = sorted({p for p in [q[0] for q in people] + deal_list if _named(p, notes)})
    if name and named and name.lower() not in named:
        issues.append("the notes name " + ", ".join(n.split(" ")[0].title() for n in named) + " but the draft goes to someone else")
    deal_names = [x.strip().lower() for x in _s(d["deal_contact_names"]).split("|") if x.strip()]
    deal_mails = [x.strip().lower() for x in _s(d["deal_contact_emails"]).split("|") if x.strip()]
    if play in ("lost_proposal", "stalled_deal") and deal_names and name and name.lower() not in deal_names and email not in deal_mails and not _named(name, notes):
        issues.append("someone is linked to the deal (" + _s(d["deal_contact_names"]).replace("|", ", ")
                      + ") but the draft goes to another person the notes do not name")
    if not name:
        issues.append("no contact chosen")
    if not email:
        issues.append("no email for the contact")
    risk = _s(d["risk_flags"])
    has_risk = risk.lower().rstrip(".") not in NO_RISK
    ready = bool(name and email and body and follow) and not has_risk and not issues
    check = "; ".join(([risk] if has_risk else []) + (["copy check: " + ", ".join(issues)] if issues else [])) or "none"
    brief = "\n".join(x for x in [
        "Play: " + PLAYS.get(play, play),
        "Why now: " + (_s(d["why_now"]) or "not given"),
        "Contact: " + (", ".join(x for x in (name, title) if x) or "no contact found") + " via " + ("LinkedIn" if channel == "linkedin" else "email"),
        ("Why them: " + _s(d["contact_reason"])) if _s(d["contact_reason"]) else "",
        ("LinkedIn note: " + _s(d["linkedin_note"])) if _s(d["linkedin_note"]) else "",
        "Check first: " + check,
    ] if x)
    return {
        "account_id": d["account_id"] or 0,
        "play_brief": brief,
        "best_contact": ", ".join(x for x in (name, title) if x) or "No contact found",
        "email_subject": subject,
        "email_draft": ("Hi " + (first or "there") + ",\n\n" + body) if body else "",
        "email_p1": paras[0], "email_p2": paras[1], "email_p3": paras[2],
        "email_followup": follow,
        "email2_p1": fparas[0], "email2_p2": fparas[1],
        "word_count": n, "word_count_email2": fn,
        "play_status": "Ready for sequence" if ready else "Needs review",
        "check_result": check,
        "cooldown_until": (now + timedelta(days=COOLDOWN_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "contact_id": _s(d["chosen_id"]).split(".")[0] if ready else "",  # Clay's id for the verified email, never the agent's
        "chosen_play": play if ready else "",
    }
