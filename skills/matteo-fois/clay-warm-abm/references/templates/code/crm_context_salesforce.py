import html
import json
import re

# The CRM context for the writer and the copy check, from Salesforce (free). Same outputs as every other CRM.
# Inputs (each the $.result of a read-only SOQL lookup, records inside; empty when the company has no Salesforce id):
# tasks and events = logged calls, emails and meetings on the account; opps = its opportunities; roles = the
# contact roles on those opportunities; people = its contacts. has_id is the find step's has_salesforce_id, play the
# account's play key from the trigger. The notes are the activities plus the chosen opportunity's description and
# next step, newest first. Lost proposal picks a closed-lost opportunity, stalled deal an open one, else the latest.
DEAL_PLAYS = ("lost_proposal", "stalled_deal")  # only these plays write to the person on the deal
MAX_CHARS = 3000
MAX_ENTRY = 800  # one long email body must not crowd out the rest


def _get(context, key):
    try:
        return context.get_input(key)
    except Exception:
        return None


def _rows(v):
    """The records of a SOQL result, whatever the wrapping: {records}, {result: {records}}, a list, or JSON text."""
    if isinstance(v, str):
        try:
            v = json.loads(v) if v.strip() else None
        except Exception:
            v = None
    if isinstance(v, dict):
        inner = v.get("records")
        if inner is None and isinstance(v.get("result"), dict):
            inner = v["result"].get("records")
        v = inner or []
    return [r for r in v if isinstance(r, dict)] if isinstance(v, list) else []


def _f(rec, path):
    """A field, nested (Contact: {Name}) or flat (Contact.Name), as text."""
    if path in rec:
        v = rec.get(path)
    else:
        v = rec
        for part in path.split("."):
            v = v.get(part) if isinstance(v, dict) else None
    return "" if v is None else str(v).strip()


def _clean(text):
    text = re.sub(r"<br\s*/?>|</p>", "\n", text or "", flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def _true(v):
    return str(v).strip().lower() == "true"


def _pick(opps, play):
    rows = [{"id": _f(o, "Id"), "name": _f(o, "Name"), "stage": _f(o, "StageName"), "close": _f(o, "CloseDate")[:10],
             "closed": _true(_f(o, "IsClosed")), "won": _true(_f(o, "IsWon")), "next": _f(o, "NextStep"),
             "desc": _clean(_f(o, "Description"))} for o in opps]
    rows = [r for r in rows if r["id"]]
    want = {"lost_proposal": lambda r: r["closed"] and not r["won"], "stalled_deal": lambda r: not r["closed"]}.get(play)
    pool = [r for r in rows if want(r)] if want else []
    pick = sorted(pool or rows, key=lambda r: r["close"], reverse=True)[:1]
    return pick[0] if pick else None


def handler(context):
    has_id = _true(_get(context, "has_id"))
    play = str(_get(context, "play") or "").strip()
    entries = []
    for kind, key in (("Activity", "tasks"), ("Meeting", "events")):
        for a in _rows(_get(context, key)):
            body = _clean(_f(a, "Description"))
            if not body:
                continue
            day = (_f(a, "ActivityDate") or _f(a, "CreatedDate"))[:10]
            subject = _f(a, "Subject")
            text = (subject + "\n" if subject else "") + body
            entries.append((day, (text[:MAX_ENTRY].rsplit(" ", 1)[0] + " ...") if len(text) > MAX_ENTRY else text))
    deal = _pick(_rows(_get(context, "opps")), play)
    if deal and (deal["desc"] or deal["next"]):
        parts = [f"Opportunity: {deal['name']} ({deal['stage']}, close date {deal['close']})"]
        parts += [f"Next step: {deal['next']}"] if deal["next"] else []
        parts += [deal["desc"]] if deal["desc"] else []
        entries.append((deal["close"], "\n".join(parts)))
    entries.sort(key=lambda e: e[0], reverse=True)
    notes = "\n\n".join(f"{day}\n{body}" for day, body in entries)
    if len(notes) > MAX_CHARS:
        notes = notes[:MAX_CHARS].rsplit("\n", 1)[0]
    lines, deal_names, deal_emails = [], [], []
    if deal and play in DEAL_PLAYS:
        for r in _rows(_get(context, "roles")):
            if _f(r, "OpportunityId")[:15] != deal["id"][:15]:
                continue
            name = _f(r, "Contact.Name")
            if not name:
                continue
            email = _f(r, "Contact.Email").lower()
            deal_names.append(name)
            if email:
                deal_emails.append(email)
            role = _f(r, "Role") + (" (primary)" if _true(_f(r, "IsPrimary")) else "")
            lines.append(", ".join(x for x in (name, _f(r, "Contact.Title"), email, role.strip()) if x))
    people = [f"{_f(c, 'Name')}|{_f(c, 'Email').lower()}" for c in _rows(_get(context, "people")) if _f(c, "Name")]
    return {"crm_notes": notes or "No notes in Salesforce for this company.",
            "deal_contacts": "\n".join(lines) or "No one is linked to this deal in Salesforce.",
            "deal_contact_names": "|".join(deal_names), "deal_contact_emails": "|".join(deal_emails),
            "account_people": "\n".join(people), "people_source": "crm" if has_id else "clay"}
