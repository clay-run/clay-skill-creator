# The CRM context for the writer and the copy check, from HubSpot (free). Every CRM ends its part of the play in a
# step with these same outputs, so the writer and the copy check never depend on the CRM.
# Inputs: notes = the ordered notes text ("Put the notes in order", $.hubspot_notes); contacts = people on the
# chosen deal and people = people on the company (both HubSpot contact lookups, $.result.results). contacts is
# empty when the company has no deal: that is normal.


def _get(context, key):
    try:
        return context.get_input(key)
    except Exception:
        return None


def _list(v, key):
    if isinstance(v, dict):
        v = v.get(key) or []
    return v if isinstance(v, list) else []


def handler(context):
    lines, deal_emails, deal_names = [], [], []
    for c in _list(_get(context, "contacts"), "results"):
        p = (c or {}).get("properties") or {}
        name = " ".join(x for x in (p.get("firstname"), p.get("lastname")) if x).strip()
        if not name:
            continue
        email = str(p.get("email") or "").strip().lower()
        deal_names.append(name)
        if email:
            deal_emails.append(email)
        lines.append(", ".join(x for x in (name, p.get("jobtitle"), email, p.get("hs_buying_role")) if x))
    people = []
    for c in _list(_get(context, "people"), "results"):
        p = (c or {}).get("properties") or {}
        name = " ".join(x for x in (p.get("firstname"), p.get("lastname")) if x).strip()
        if name:
            people.append(f"{name}|{str(p.get('email') or '').strip().lower()}")
    notes = str(_get(context, "notes") or "").strip()
    return {"crm_notes": notes or "No notes in HubSpot for this company.",
            "deal_contacts": "\n".join(lines) or "No one is linked to this deal in HubSpot.",
            "deal_contact_names": "|".join(deal_names), "deal_contact_emails": "|".join(deal_emails),
            "account_people": "\n".join(people), "people_source": "crm"}
