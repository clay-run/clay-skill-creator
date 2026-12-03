from datetime import datetime, timezone

# Optional: turn a Clay signal event into the account's last signal and send it back to scoring (free).
KEY = {"JobPost": "pre_hire", "NewHire": "new_head", "News": "funding", "CompanyTopicIntent": "topic_research",
       "JobChange": "leader_move", "Promotion": "new_head"}
LABEL = {"JobPost": "Job post", "NewHire": "New hire", "News": "Funding news", "CompanyTopicIntent": "Researching",
         "JobChange": "Job change", "Promotion": "Promotion"}
PICK = ("job_title", "title", "headline", "new_title", "topic", "topic_name", "name", "company_name", "url")


def _get(context, key):
    try:
        return context.get_input(key)
    except Exception:
        return None


def _first(data, keys):
    if isinstance(data, dict):
        for k in keys:
            v = data.get(k)
            if isinstance(v, (str, int, float)) and str(v).strip():
                return str(v).strip()
        for v in data.values():
            found = _first(v, keys) if isinstance(v, (dict, list)) else None
            if found:
                return found
    if isinstance(data, list):
        for v in data:
            found = _first(v, keys)
            if found:
                return found
    return ""


def handler(context):
    stype = str(_get(context, "signal_type") or "")
    when = str(_get(context, "activity_time") or "") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    what = _first(_get(context, "data") or {}, PICK)
    who = ", ".join(x for x in (str(_get(context, "person_name") or ""), str(_get(context, "person_title") or "")) if x)
    detail = LABEL.get(stype, stype or "Signal") + (": " + what if what else "") + (" (" + who + ")" if who else "") + " · " + when[:10]
    account_id = _get(context, "account_id")
    return {"account_id": account_id or 0, "has_account": bool(account_id), "last_signal": KEY.get(stype, ""),
            "last_signal_at": when, "detail": detail[:400], "rescore": True}
