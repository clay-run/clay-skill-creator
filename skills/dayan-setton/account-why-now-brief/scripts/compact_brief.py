# Code-node handler for the "PredictLeads account brief" workflow (see references/workflow-build.md).
# Runs inside Clay's code node: Python standard library only, no network, 1 second.
# Counts are always numbers: read the matching *_status (ok | no_data | error | not_requested) to
# tell a real zero from a failed or skipped call.
# It reads the outputs of the PredictLeads steps and returns one compact record for the account, so
# the skill can write the brief without carrying article text or job descriptions.
#
# Inputs (pinned in the node's inputSchema; each is a step's whole output, {"result": ..., "success": ...}):
#   domain, jobs, dept (the role step; absent when no roles were named), news, financing, tech, connections


def _result(step):
    """Return (result_dict_or_None, status). status: ok | no_data | error | not_requested."""
    if step is None:
        return None, "not_requested"
    # A PredictLeads step that ran reports success: true, whether or not it found anything. A step that
    # failed under the workflow's continue_empty setting arrives with empty outputs and no success flag,
    # so anything without success: true is a failure, never "nothing found".
    if not isinstance(step, dict) or step.get("success") is not True:
        return None, "error"
    res = step.get("result")
    if res is None:
        return None, "no_data"
    if not isinstance(res, dict):
        return None, "error"
    return res, "ok"


def _day(value):
    return value[:10] if isinstance(value, str) and value else None


def _total(res, key, items):
    total = res.get(key)
    return int(total) if isinstance(total, (int, float)) else len(items)


def _input(context, name):
    try:
        return context.get_input(name)
    except Exception:
        return None


def _jobs(step):
    res, status = _result(step)
    if status != "ok":
        return {"status": status, "total": 0, "more": False, "postings": []}
    jobs = res.get("jobs") or []
    total = res.get("total_job_count")
    if not isinstance(total, (int, float)):
        if jobs:
            return {"status": "error", "total": 0, "more": False, "postings": []}
        return {"status": "no_data", "total": 0, "more": False, "postings": []}
    postings = []
    for j in jobs:
        if not isinstance(j, dict):
            continue
        countries = [l.get("country") for l in (j.get("location_data") or []) if isinstance(l, dict) and l.get("country")]
        postings.append({
            "title": (j.get("title") or "")[:200],
            "categories": j.get("categories") or [],
            "seniority": j.get("seniority"),
            "posted_at": _day(j.get("posted_at")),
            "first_seen_at": _day(j.get("first_seen_at")),
            "countries": countries,
        })
    return {"status": "ok", "total": int(total), "more": bool(res.get("more_matches_than_we_can_display")), "postings": postings}


def _news(step):
    res, status = _result(step)
    if status != "ok":
        return {"status": status, "total": 0, "events": []}
    events = []
    for e in res.get("events") or []:
        if not isinstance(e, dict):
            continue
        art = e.get("news_article_attributes") or {}
        events.append({
            "category": e.get("category"),
            "headline": (e.get("headline") or "")[:300],
            "summary": (e.get("summary") or "")[:400],
            "effective_date": _day(e.get("effective_date")),
            "found_at": _day(e.get("found_at")),
            "first_seen_at": _day(e.get("first_seen_at")),
            "confidence": e.get("confidence"),
            "company1_importance": e.get("company1_importance"),
            "company2_importance": e.get("company2_importance"),
            "location": (e.get("location") or "")[:200],
            "countries": sorted({l.get("country") for l in (e.get("location_data") or [])
                                 if isinstance(l, dict) and l.get("country")}),
            "url": art.get("url"),
        })
    return {"status": "ok" if events else "no_data", "total": _total(res, "total_event_count", events), "events": events}


def _financing(step):
    res, status = _result(step)
    if status != "ok":
        return {"status": status, "total": 0, "rounds": []}
    rounds = []
    for f in res.get("events") or []:
        if not isinstance(f, dict):
            continue
        urls = f.get("source_urls") or []
        rounds.append({
            "effective_date": _day(f.get("effective_date")),
            "found_at": _day(f.get("found_at")),
            "financing_type": f.get("financing_type"),
            "financing_type_normalized": f.get("financing_type_normalized"),
            "amount_normalized": f.get("amount_normalized"),
            "url": urls[0] if urls else None,
        })
    return {"status": "ok" if rounds else "no_data", "total": _total(res, "total_event_count", rounds), "rounds": rounds}


def _tech(step):
    res, status = _result(step)
    if status != "ok":
        return {"status": status, "total": 0, "technologies": []}
    techs = []
    for t in res.get("technologies") or []:
        if not isinstance(t, dict):
            continue
        techs.append({
            "title": t.get("title"),
            "score": t.get("score"),
            "categories": t.get("categories") or [],
            "first_seen_at": _day(t.get("first_seen_at")),
            "last_seen_at": _day(t.get("last_seen_at")),
        })
    return {"status": "ok" if techs else "no_data", "total": _total(res, "total_count", techs), "technologies": techs}


def _connections(step):
    res, status = _result(step)
    if status != "ok":
        return {"status": status, "total": 0, "connections": []}
    conns = []
    for c in res.get("connections") or []:
        if not isinstance(c, dict):
            continue
        conns.append({
            "category": c.get("category"),
            "company_name": c.get("company_name"),
            "domain": c.get("domain"),
            "first_seen_at": _day(c.get("first_seen_at")),
            "last_seen_at": _day(c.get("last_seen_at")),
        })
    return {"status": "ok" if conns else "no_data", "total": _total(res, "total_connections", conns), "connections": conns}


def handler(context):
    jobs = _jobs(_input(context, "jobs"))
    dept_in = _input(context, "dept")
    dept = _jobs(dept_in) if dept_in is not None else {"status": "not_requested", "total": 0}
    news = _news(_input(context, "news"))
    fin = _financing(_input(context, "financing"))
    tech = _tech(_input(context, "tech"))
    conn = _connections(_input(context, "connections"))
    return {
        "domain": _input(context, "domain") or "",
        "jobs_status": jobs["status"], "jobs_total": jobs["total"], "jobs_more": jobs["more"],
        "postings": jobs["postings"],
        "dept_status": dept["status"], "dept_total": dept["total"], "dept_more": dept.get("more", False),
        "dept_titles": [p["title"] for p in dept.get("postings", [])][:25],
        "news_status": news["status"], "news_total": news["total"], "events": news["events"],
        "financing_status": fin["status"], "financing_total": fin["total"], "rounds": fin["rounds"],
        "tech_status": tech["status"], "tech_total": tech["total"], "technologies": tech["technologies"],
        "connections_status": conn["status"], "connections_total": conn["total"],
        "connections": conn["connections"],
    }
