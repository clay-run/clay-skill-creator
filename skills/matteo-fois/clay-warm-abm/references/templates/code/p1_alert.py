import json
import re
from datetime import datetime, timedelta, timezone

# Build the P1 brief and the Slack message from the brief agent's fields (free). Nothing is sent to the prospect:
# the Slack post asks a person to decide. Clay code node, standard library only. ICP block filled by render.py.
ICP = json.loads(r'''__ICP_JSON__''')
COOLDOWN_DAYS = int(ICP.get("cooldown_days") or 14)
NO_RISK = {"", "none", "n/a", "no", "-", "null"}
BANNED = ("the notes", "our notes", "debrief", "crm", "hubspot", "clay", "tracking", "visited", "website")
BANNED += ("salesforce",) if str(ICP.get("crm") or "").lower() == "salesforce" else ()  # the user's own CRM, like HubSpot
KEYS = ("account_id", "company", "play", "rationale", "why_now", "best_contact_name", "best_contact_title",
        "best_contact_id", "contact_reason", "channel", "first_line", "talking_points", "risk_flags")


def _s(v):
    return "" if v is None else str(v).strip()


def handler(context):
    d = {}
    for k in KEYS:
        try:
            d[k] = context.get_input(k)
        except Exception:
            d[k] = None
    now = datetime.now(timezone.utc)
    name, title = _s(d["best_contact_name"]), _s(d["best_contact_title"])
    first = " ".join(_s(d["first_line"]).split())
    issues = []
    low = first.lower()
    if "\u2014" in first or "\u2013" in first or "!" in first:
        issues.append("dash or exclamation mark in the first line")
    hits = [b for b in BANNED if re.search(r"\b" + re.escape(b) + r"\b", low)]
    if hits:
        issues.append("first line mentions: " + ", ".join(hits))
    if len(first.split()) > 30:
        issues.append("first line over 30 words")
    if not name:
        issues.append("no contact found")
    risk = _s(d["risk_flags"])
    has_risk = risk.lower().rstrip(".") not in NO_RISK
    check = "; ".join(([risk] if has_risk else []) + issues) or "none"
    contact = ", ".join(x for x in (name, title) if x) or "no contact found"
    brief = "\n".join(x for x in [
        "Play: P1 · " + (_s(d["play"]) or "act today"),
        "Why now: " + (_s(d["why_now"]) or "not given"),
        "Contact: " + contact + " via " + (_s(d["channel"]) or "email"),
        ("Why them: " + _s(d["contact_reason"])) if _s(d["contact_reason"]) else "",
        ("First line: " + first) if first else "",
        ("Talking points: " + _s(d["talking_points"])) if _s(d["talking_points"]) else "",
        "Check first: " + check,
    ] if x)
    message = ("P1 · act today: " + (_s(d["company"]) or "an account") + "\n" + brief +
               "\n\nNothing has been sent. Reply here with who will reach out, or why to wait.")
    return {
        "account_id": d["account_id"] or 0,
        "play_brief": brief,
        "slack_message": message[:3500],
        "best_contact": contact,
        "play_status": "Awaiting a person" if not issues else "Needs review",
        "cooldown_until": (now + timedelta(days=COOLDOWN_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
