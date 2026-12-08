"""Turn what the Clay CLI reads about one person into the input of the gather step, for a free sandbox test.

The CLI keys record fields by field id and puts activity metadata straight under "data"; inside a workflow,
fields arrive by display name and the activity is grouped by type. This does that conversion locally.

Usage (each file is the saved JSON output of the CLI command named):
  python3 "$SKILL/scripts/make_test_input.py" \
    --person-fields  people_fields.json     # clay audiences fields list --entity-type people
    --company-fields company_fields.json    # clay audiences fields list --entity-type companies
    --person         person.json            # clay audiences records get --entity-type people --ids <id>
    --company        company.json           # clay audiences records get --entity-type companies --ids <company id>   (optional)
    --activities     activities.json        # clay audiences activities list --entity-type people --entity-ids <id> --until <date>
    --colleagues     colleagues.json        # clay audiences records get --entity-type people --ids <ids>   (optional)
    --as-of          2026-12-15T17:00:00Z   # optional; leave it out for "now"
  > "$WORK/test_input.json"
"""
import argparse
import json


def names(path):
    return {f["id"]: f["name"] for f in json.load(open(path))["data"]}


def by_name(record, ids):
    return {ids.get(k, k): v for k, v in (record.get("fields") or {}).items() if v is not None}


p = argparse.ArgumentParser()
for flag in ("person-fields", "company-fields", "person", "activities"):
    p.add_argument("--" + flag, required=True)
for flag in ("company", "colleagues", "as-of"):
    p.add_argument("--" + flag)
a = p.parse_args()

people_ids, company_ids = names(a.person_fields), names(a.company_fields)
person = json.load(open(a.person))["data"][0]
events = {}
for e in json.load(open(a.activities))["data"]:
    events.setdefault(e["activityType"], []).append({
        "eventId": e["eventId"], "activityTime": e["activityTime"],
        "data": {"title": e.get("title") or "", "metadata": e.get("data") or {}}})
out = {
    "as_of": a.as_of or "",
    "person": by_name(person, people_ids),
    "company": [{"fields": by_name(r, company_ids)} for r in json.load(open(a.company))["data"]] if a.company else [],
    "events": events,
}
if a.colleagues:
    out["colleagues"] = [{"fields": by_name(r, people_ids)} for r in json.load(open(a.colleagues))["data"]]
print(json.dumps(out, ensure_ascii=False, indent=1))
