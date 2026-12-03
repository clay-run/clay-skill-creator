# Pick the deal this play is about, from the company's HubSpot deals (free). Input deals: $.result.results of the
# HubSpot deal lookup. Lost proposal prefers a closed-lost deal, stalled deal an open one; else the latest close date.
PLAY = "__PLAY__"
DEAL_PLAYS = ("lost_proposal", "stalled_deal")  # only these plays write to the person on the deal


def _get(context, key):
    try:
        return context.get_input(key)
    except Exception:
        return None


def handler(context):
    deals = _get(context, "deals") or []
    if isinstance(deals, dict):
        deals = deals.get("results") or []
    rows = []
    for d in deals:
        p = (d or {}).get("properties") or {}
        stage = str(p.get("dealstage") or "").lower()
        closed = str(p.get("hs_is_closed") or "").lower() == "true" or stage in ("closedwon", "closedlost")
        won = str(p.get("hs_is_closed_won") or "").lower() == "true" or stage == "closedwon"
        rows.append({"id": str(p.get("hs_object_id") or (d or {}).get("id") or ""), "name": p.get("dealname") or "",
                     "close": str(p.get("closedate") or "")[:10], "closed": closed, "won": won})
    rows = [r for r in rows if r["id"]]
    want = {"lost_proposal": lambda r: r["closed"] and not r["won"], "stalled_deal": lambda r: not r["closed"]}.get(PLAY)
    pool = [r for r in rows if want(r)] if want else []
    pick = sorted(pool or rows, key=lambda r: r["close"], reverse=True)[:1]
    d = pick[0] if pick else {"id": "", "name": "", "close": ""}
    return {"deal_id": d["id"], "has_deal": bool(d["id"]) and PLAY in DEAL_PLAYS, "deal_name": d["name"], "deal_close_date": d["close"], "deal_count": len(rows)}
