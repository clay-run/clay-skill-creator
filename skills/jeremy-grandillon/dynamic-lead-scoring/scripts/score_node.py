"""Dynamic lead score: fit + decaying intent. Runs as a Clay workflow code step (Python standard library).

Inputs: as_of (ISO date-time, empty = now), person (Audiences person fields by display name),
company (list of Audiences company records), events (get-audiences-activity result).
Edit only the CONFIG block: everything below it is generic.
"""
import re
from datetime import datetime, timezone

# ---- CONFIG: filled in from the interview (Step 1), with the user's own answers ----
# Empty on purpose: the score refuses to run until SIGNALS and BANDS are filled in.
SIGNALS = [
    # label, how to recognize the activity, points when fresh, days to lose half its value, e.g.
    # {"label": "Pricing visit", "match": {"title_contains": "pricing"}, "points": 20, "half_life": 7},
    # {"label": "Demo", "match": {"type": "meeting"}, "points": 20, "half_life": 14},
]
FIT = [
    # field (display name, person first then company), test, points, e.g.
    # {"field": "Title", "contains_any": ["vp", "head", "director"], "points": 10},
    # {"field": "Employee count", "between": [20, 300], "points": 10},
]
ACCOUNT_SIGNALS = [
    # a number on the company record that counts as intent, e.g. active users of your free plan
    # {"label": "Team on the free plan", "field": "Free plan users", "per_unit": 5, "max": 30, "titles": ["vp", "head"]},
]
JOB_CHANGE = None
# Optional. When a job change happened after the scoring date, judge the old job instead:
# JOB_CHANGE = {"match": {"metadata": {"kind": "job_change"}},
#               "previous": {"Title": "previous_title", "Employee count": "previous_employee_count"}}
BUYER_TITLES = []        # empty = everyone's activity counts fully
NON_BUYER_FACTOR = 0.3   # share of intent kept for people whose title matches none of BUYER_TITLES
BANDS = [
    # (lowest score, name), highest first, ending with 0, e.g.
    # (75, "Route to AE"), (45, "Nurture"), (0, "Hold"),
]
# ---- end of CONFIG ----

if not SIGNALS or not BANDS or BANDS[-1][0] != 0:
    raise ValueError("CONFIG is not filled in: run the Step 1 interview and write SIGNALS and BANDS "
                     "(the last band starts at 0) before using this step.")


def parse(ts):
    if not ts:
        return datetime.now(timezone.utc)
    t = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def has_word(text, words):
    """True when one of the words or phrases appears as a whole word: "coo" matches "COO", not "coordinator"."""
    text = str(text or "").lower()
    return any(re.search(r"\b" + re.escape(w.lower()) + r"\b", text) for w in words)


def lookup(name, person, company):
    value = person.get(name)
    return company.get(name) if value in (None, "") else value


def fit_points(person, company):
    total, hits = 0, []
    for rule in FIT:
        value = lookup(rule["field"], person, company)
        ok = False
        if value not in (None, ""):
            if "contains_any" in rule:
                ok = has_word(value, rule["contains_any"])
            elif "between" in rule:
                try:
                    ok = rule["between"][0] <= float(value) <= rule["between"][1]
                except ValueError:
                    ok = False
            elif "in" in rule:
                ok = str(value) in rule["in"]
            elif "equals" in rule:
                ok = str(value) == str(rule["equals"])
        if ok:
            total += rule["points"]
            hits.append(rule["field"])
    return total, hits


def matches(signal, event):
    m = signal["match"]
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

    events = []
    for kind, items in (context.get_input("events") or {}).items():
        for e in items if isinstance(items, list) else []:
            data = e.get("data") or {}
            meta = data.get("metadata")
            if not isinstance(meta, dict):  # some outputs put the metadata keys straight under "data"
                meta = {k: v for k, v in data.items() if k not in ("title", "source", "sourceId")}
            events.append({"id": e.get("eventId"), "type": kind, "title": data.get("title") or e.get("title") or "",
                           "meta": meta, "time": parse(e.get("activityTime"))})

    moved = False
    if JOB_CHANGE:  # before a job change they didn't work here yet: use the old values, and no company signals
        later = sorted((e for e in events if e["time"] > as_of and matches(JOB_CHANGE, e)), key=lambda x: x["time"])
        if later:
            moved = True
            person, company = dict(person), dict(company)
            for field, key in JOB_CHANGE["previous"].items():
                old = later[0]["meta"].get(key)
                if old not in (None, ""):
                    person[field] = old
                    company[field] = old

    title = person.get("Title")
    buyer = not BUYER_TITLES or has_word(title, BUYER_TITLES)
    fit, fit_hits = fit_points(person, company)

    seen, reasons, duplicates, last = set(), [], 0, None
    for e in sorted(events, key=lambda x: x["time"]):
        if e["time"] > as_of:
            continue  # replaying a past date ignores what happened after it
        key = e["id"] or (e["type"], e["title"], e["time"].isoformat())
        if key in seen:
            duplicates += 1  # a replayed or re-synced event never counts twice
            continue
        seen.add(key)
        last = e["time"]
        signal = next((s for s in SIGNALS if matches(s, e)), None)
        if signal:
            age = (as_of - e["time"]).total_seconds() / 86400
            now = signal["points"] * 0.5 ** (age / signal["half_life"])
            reasons.append((now, "%s +%d (%s)" % (signal["label"], round(now), e["time"].strftime("%b ") + str(e["time"].day))))

    for s in ACCOUNT_SIGNALS if not moved else []:
        try:
            units = float(company.get(s["field"]) or 0)
        except ValueError:
            units = 0
        if units and (not s.get("titles") or has_word(title, s["titles"])):
            pts = min(s["max"], s["per_unit"] * units)
            reasons.append((pts, "%s +%d (%d)" % (s["label"], round(pts), units)))

    reasons.sort(reverse=True)
    intent = sum(r[0] for r in reasons)
    factor = 1.0 if buyer else NON_BUYER_FACTOR
    score = int(round(min(100, fit + intent * factor)))
    band = next(name for floor, name in BANDS if score >= floor)
    top = [r[1] for r in reasons if round(r[0]) >= 1][:4]
    text = "Fit %d. %s" % (fit, ", ".join(top) if top else "No recent signals")
    if not buyer:
        text += ". Not a buyer: activity counted at %d%%" % round(NON_BUYER_FACTOR * 100)
    return {
        "score": score,
        "fit": fit,
        "intent": round(intent, 1),
        "band": band,
        "reasons": text,
        "days_silent": (as_of - last).days if last else -1,
        "duplicates_ignored": duplicates,
        "save": as_of.date() == datetime.now(timezone.utc).date(),
        "scored_on": as_of.strftime("%Y-%m-%d"),
    }
