# Code-node handler for the "PredictLeads account ranker" workflow (see references/workflow-build.md).
# Runs inside Clay's code node: Python standard library only, no network, 1 second.
# Counts are always numbers: read the matching *_status (ok | no_data | error | not_requested) to
# tell a real zero from a failed or skipped call.
# It reads the outputs of the PredictLeads steps and returns one compact record per account, so the
# skill can date, judge and score the events without carrying article text or job descriptions.
#
# Inputs (pinned in the node's inputSchema):
#   domain -- the trigger's domain
#   jobs   -- whole output of "Active jobs, all departments"   ({"result": {...}, "success": ...})
#   dept   -- whole output of "Active jobs, your roles"  (absent when no roles were named)
#   news   -- whole output of "News events"


def _result(step):
    """Return (result_dict_or_None, status). status: ok | no_data | error | not_requested."""
    if step is None:
        return None, "not_requested"
    if not isinstance(step, dict):
        return None, "error"
    # A PredictLeads step that ran reports success: true, whether or not it found anything. A step that
    # failed under the workflow's continue_empty setting arrives with empty outputs and no success flag,
    # so anything without success: true is a failure, never "nothing found".
    if step.get("success") is not True:
        return None, "error"
    res = step.get("result")
    if res is None:
        return None, "no_data"
    if not isinstance(res, dict):
        return None, "error"
    return res, "ok"


def _job_total(step):
    res, status = _result(step)
    if status != "ok":
        return 0, status
    total = res.get("total_job_count")
    if isinstance(total, (int, float)):
        return int(total), "ok"
    # An empty result omits the count; treat it as zero only when no postings came back either.
    if not res.get("jobs"):
        return 0, "no_data"
    return 0, "error"


def _day(value):
    return value[:10] if isinstance(value, str) and value else None


def _events(step):
    res, status = _result(step)
    if status != "ok":
        return [], 0, 0, status
    events = res.get("events") or []
    total = res.get("total_event_count")
    out = []
    for e in events:
        if not isinstance(e, dict):
            continue
        art = e.get("news_article_attributes") or {}
        out.append({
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
    if not isinstance(total, (int, float)):
        total = len(out)
    status = "ok" if out else "no_data"
    return out, len(out), int(total), status


def handler(context):
    domain = context.get_input("domain")
    jobs_total, jobs_status = _job_total(context.get_input("jobs"))
    try:
        dept_in = context.get_input("dept")
    except Exception:
        dept_in = None
    dept_total, dept_status = _job_total(dept_in) if dept_in is not None else (0, "not_requested")
    # With title keywords, the action counts only the postings it returns (measured), so a full page
    # means "at least this many": dept_more is True when more matches exist than were returned.
    dept_res, _ = _result(dept_in)
    dept_more = bool(dept_res.get("more_matches_than_we_can_display")) if dept_res else False
    dept_titles = [(j.get("title") or "")[:120] for j in ((dept_res or {}).get("jobs") or [])
                   if isinstance(j, dict) and j.get("title")][:25]
    events, returned, news_total, news_status = _events(context.get_input("news"))
    return {
        "domain": domain or "",
        "jobs_total": jobs_total,
        "jobs_status": jobs_status,
        "dept_total": dept_total,
        "dept_status": dept_status,
        "dept_more": dept_more,
        "dept_titles": dept_titles,
        "news_total": news_total,
        "news_returned": returned,
        "news_status": news_status,
        "events": events,
    }
