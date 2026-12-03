# Turn CRM-segment membership into one warmth value per company (free).
# Inputs (from the merge "Which CRM segment fired"): account_id, current_warmth, and one from_<segment> per
# CRM segment trigger. A from_<segment> value is the record id when that trigger fired, empty otherwise.
RANK = ["referral", "champion_moved", "lost_revisit", "lost_proposal", "stalled_deal", "engaged"]
FLAGS = [("from_referral", "referral"), ("from_champion", "champion_moved"), ("from_revisit", "lost_revisit"),
         ("from_lost", "lost_proposal"), ("from_stalled", "stalled_deal"), ("from_engaged", "engaged")]


def _get(context, key):
    try:
        return context.get_input(key)
    except Exception:
        return None


def handler(context):
    current = str(_get(context, "current_warmth") or "").strip()
    new = ""
    for key, name in FLAGS:
        if _get(context, key) not in (None, "", 0):
            new = name
            break
    rank = {n: i for i, n in enumerate(RANK)}
    warmer = bool(new) and (current not in rank or rank[new] < rank[current])
    return {"account_id": _get(context, "account_id") or 0,
            "crm_warmth": new if warmer else current,
            "rescore": True, "warmer": warmer}
