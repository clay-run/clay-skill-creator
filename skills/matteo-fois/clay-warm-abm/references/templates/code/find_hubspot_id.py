import json

# Read the company's HubSpot record id from its Clay sync status (free).
# Input sync_status is wired from the trigger's $.fields['Sync status'], shaped like
# {"HUBSPOT": {"<portal id>": {"<hubspot company id>": "SYNCED_IN"}}}.


def handler(context):
    try:
        raw = context.get_input("sync_status")
    except Exception:
        raw = None
    raw = raw or "{}"
    try:
        status = json.loads(raw) if isinstance(raw, str) else (raw or {})
    except Exception:
        status = {}
    company_id = ""
    for _portal, records in ((status or {}).get("HUBSPOT") or {}).items():
        for record_id in (records or {}):
            company_id = str(record_id)
            break
        if company_id:
            break
    return {"hubspot_company_id": company_id, "has_hubspot_id": bool(company_id)}
