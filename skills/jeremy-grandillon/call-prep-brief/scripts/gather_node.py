"""Call prep: gathers what your own records say about one lead, for the brief writer.
Runs as a Clay workflow code step (Python standard library).

Inputs: as_of (ISO date-time, empty = now), person (Audiences person fields by display name),
company (list of Audiences company records), events (get-audiences-activity result),
colleagues (optional: list of Audiences person records, people at the same company who use your product).
Edit only the CONFIG block: everything below it is generic. Only what CONFIG names reaches the model.
"""
import re
from datetime import datetime, timezone

# ---- CONFIG: filled in from the interview (Step 1), with the user's own answers ----
# Empty on purpose: the step refuses to run until PRODUCT and at least one source are filled in.
PRODUCT = ""  # your product as your reps name it, e.g. "Acme"
PERSON_FIELDS = {"name": "Name", "title": "Title"}  # display names on the person record; check them in Step 0
COMPANY_NAME_FIELD = "Company name"  # display name of the name field on the company record

CRM_PERSON_FIELDS = [
    # (label the rep reads, person field display name), e.g.
    # ("CRM stage", "Lifecycle stage"), ("Why we lost", "Closed lost reason"),
]
CRM_COMPANY_FIELDS = [
    # (label, company field display name), e.g. ("Employees", "Employee count"), ("Funding", "Funding stage"),
]
CALL_NOTES = [
    # each kind of activity that holds notes, and the metadata key the notes are under, e.g.
    # {"match": {"type": "call"}, "text": "summary"}, {"match": {"type": "meeting"}, "text": "notes"},
]
JOB_CHANGE = None
# How to recognize a job change, and which metadata keys hold the previous job, e.g.
# JOB_CHANGE = {"match": {"metadata": {"kind": "job_change"}},
#               "previous": [("Title", "previous_title"), ("Company", "previous_company")]}
PRODUCT_USERS = None
# Set it when step 4 finds colleagues who use your product. {"names": False} counts them and lists
# their job titles; {"names": True} also names them.
PRODUCT_COMPANY_FIELDS = [
    # usage numbers on the company record, e.g. ("Active users, last 30 days", "Free plan users"),
]
SIGNALS = [
    # recent activity the rep should know about; "text" adds what the activity says (a metadata key), e.g.
    # {"label": "Pricing page", "match": {"title_contains": "pricing"}},
    # {"label": "Email reply", "match": {"type": "email"}, "text": "snippet"},
]
DROP_SENTENCES_WITH = []  # words: a sentence of a note or reply containing one never reaches the model,
                          # e.g. ["salary", "salaries", "compensation"]. A word filter, not a guarantee.
SIGNAL_DAYS = 30       # how far back "recent" goes
MAX_CALLS = 5          # the most recent calls with notes that reach the writer
MAX_NOTE_CHARS = 1500  # longer notes are cut
MAX_SIGNAL_CHARS = 300  # the text a signal adds is cut here
# ---- end of CONFIG ----

if not PRODUCT or not (CRM_PERSON_FIELDS or CALL_NOTES or PRODUCT_USERS or PRODUCT_COMPANY_FIELDS or SIGNALS):
    raise ValueError("CONFIG is not filled in: run the Step 1 interview and write PRODUCT and at least one "
                     "source before using this step.")

NOT_SET_UP = "Not available: this source is not set up."
if isinstance(CALL_NOTES, dict):  # one rule written without the list
    CALL_NOTES = [CALL_NOTES]


def parse(ts):
    if not ts:
        return datetime.now(timezone.utc)
    t = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def day(t):
    return t.strftime("%b ") + str(t.day) + t.strftime(", %Y")


def show(value):
    if value in (None, ""):
        return "not set"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def clean(text, limit):
    """Drop every sentence holding a DROP_SENTENCES_WITH word, then cut to the limit."""
    text = str(text or "").strip()
    if DROP_SENTENCES_WITH:
        words = re.compile(r"\b(" + "|".join(re.escape(w) for w in DROP_SENTENCES_WITH) + r")\b", re.I)
        kept = [s for s in re.split(r"(?<=[.!?])\s+", text) if not words.search(s)]
        if len(kept) < len(re.split(r"(?<=[.!?])\s+", text)):
            kept.append("(Part of this was left out.)")
        text = " ".join(kept)
    return text[:limit] + "…" if len(text) > limit else text


def matches(rule, event):
    m = rule["match"]
    if "type" in m and event["type"] != m["type"]:
        return False
    if "title_contains" in m and m["title_contains"].lower() not in event["title"].lower():
        return False
    for key, want in (m.get("metadata") or {}).items():
        if str(event["meta"].get(key)) != str(want):
            return False
    return True


def handler(context):
    as_of = parse(context.get_input("as_of"))
    person = context.get_input("person") or {}
    companies = context.get_input("company") or []
    company = (companies[0].get("fields") or {}) if companies else {}
    colleagues = context.get_input("colleagues") or []

    events, seen = [], set()
    for kind, items in (context.get_input("events") or {}).items():
        for e in items if isinstance(items, list) else []:
            data = e.get("data") or {}
            meta = data.get("metadata")
            if not isinstance(meta, dict):  # some outputs put the metadata keys straight under "data"
                meta = {k: v for k, v in data.items() if k not in ("title", "source", "sourceId")}
            t = parse(e.get("activityTime"))
            key = e.get("eventId") or (kind, data.get("title"), t.isoformat())
            if t > as_of or key in seen:  # nothing after the date asked for, nothing twice
                continue
            seen.add(key)
            events.append({"type": kind, "title": data.get("title") or e.get("title") or "", "meta": meta, "time": t})
    events.sort(key=lambda e: e["time"])

    name = person.get(PERSON_FIELDS["name"]) or "This lead"
    company_name = company.get(COMPANY_NAME_FIELD) or "an unknown company"

    # 1. CRM history: stage and other fields, past jobs, the job today
    crm = ["%s: %s." % (label, show(person.get(field))) for label, field in CRM_PERSON_FIELDS]
    if JOB_CHANGE:
        for e in events:
            if matches(JOB_CHANGE, e):
                before = ", ".join("%s %s" % (label, show(e["meta"].get(key))) for label, key in JOB_CHANGE["previous"])
                crm.append("%s: %s. Before: %s." % (day(e["time"]), e["title"] or "job change", before))
    facts = ", ".join("%s %s" % (label, show(company.get(field))) for label, field in CRM_COMPANY_FIELDS)
    crm.append("Today: %s at %s%s." % (person.get(PERSON_FIELDS["title"]) or "unknown title", company_name,
                                       " (%s)" % facts if facts else ""))

    # 2. Call notes, the most recent ones, oldest first
    if CALL_NOTES:
        calls = []
        for e in [e for e in events if any(matches(r, e) for r in CALL_NOTES)][-MAX_CALLS:]:
            rule = next(r for r in CALL_NOTES if matches(r, e))
            note = clean(e["meta"].get(rule["text"]), MAX_NOTE_CHARS) if rule.get("text") else ""
            calls.append("%s, %s: %s" % (day(e["time"]), e["title"], note or "(no notes)"))
        call_notes = "\n".join(calls) or "No calls on record."
    else:
        call_notes = NOT_SET_UP

    # 3. Product usage at the company
    product = []
    if PRODUCT_USERS:
        users = [c.get("fields") or {} for c in colleagues]
        if users:
            titles = sorted({u.get(PERSON_FIELDS["title"]) or "unknown role" for u in users})
            line = "%d people at %s use %s. Their job titles: %s." % (len(users), company_name, PRODUCT, ", ".join(titles))
            if PRODUCT_USERS.get("names"):
                line += " Their names: %s." % ", ".join(u.get(PERSON_FIELDS["name"]) or "?" for u in users)
            product.append(line)
        else:
            product.append("Nobody at %s uses %s." % (company_name, PRODUCT))
    for label, field in PRODUCT_COMPANY_FIELDS:
        product.append("%s: %s." % (label, show(company.get(field))))
    product_usage = " ".join(product) if (PRODUCT_USERS or PRODUCT_COMPANY_FIELDS) else NOT_SET_UP

    # 4. Recent signals from the lead
    if SIGNALS:
        recent = []
        for e in events:
            s = next((s for s in SIGNALS if matches(s, e)), None)
            if s and (as_of - e["time"]).days < SIGNAL_DAYS:
                line = "%s: %s" % (day(e["time"]), e["title"] or s["label"])
                said = clean(e["meta"].get(s["text"]), MAX_SIGNAL_CHARS) if s.get("text") else ""
                recent.append(line + (' "%s"' % said if said else ""))
        recent_signals = "\n".join(recent) or "No activity in the last %d days." % SIGNAL_DAYS
    else:
        recent_signals = NOT_SET_UP

    return {
        "name": name,
        "first_name": name.split()[0],
        "title": person.get(PERSON_FIELDS["title"]) or "",
        "company": company_name,
        "today": day(as_of),
        "crm_history": " ".join(crm),
        "call_notes": call_notes,
        "product_usage": product_usage,
        "recent_signals": recent_signals,
        "save": as_of.date() == datetime.now(timezone.utc).date(),
        "prepared_on": as_of.strftime("%Y-%m-%d"),
    }
