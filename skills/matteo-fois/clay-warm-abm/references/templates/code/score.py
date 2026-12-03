import json
from datetime import datetime, timezone

# Score one account: fit -> tier; warmth + intent -> lane (P1 to P5); one play per account.
# Clay code node: Python standard library only. The ICP block below is filled in from the user's icp.json
# by scripts/render.py. Do not edit it by hand in Clay.
ICP = json.loads(r'''__ICP_JSON__''')

LINE = {s["key"]: s["label"] for s in ICP["segments"]}
MULTIPLIER = {s["key"]: float(s["multiplier"]) for s in ICP["segments"]}
SIZE_POINTS = ICP["employees"]["points"]
REGION_POINTS = {r["name"]: int(r["points"]) for r in ICP["regions"]}
TIERS = ICP.get("tiers") or {"A": 85, "B": 65, "C": 50}
GATES = ICP.get("gates") or {}
HOLD_COLD_SEGMENT = ICP.get("hold_cold_segment") or ""
PLAYS = set(ICP.get("plays") or [])
FLOOR_LABEL = ICP.get("revenue_floor_label") or "the revenue floor"

# Warmest first. Index = rank (lower is warmer).
WARMTH = ["referral", "champion_moved", "site_late_stage", "lost_revisit", "lost_proposal",
          "stalled_deal", "site_segment_page", "engaged", "cold"]
# lost_revisit = lost inside the revisit window on a timing-type reason: the time they asked for has passed.
# Signal strength before the 30-day fade.
SIGNAL_WEIGHT = {"site_late_stage": 90, "new_head": 80, "pre_hire": 70, "funding": 60,
                 "site_segment_page": 60, "leader_move": 60, "engaged": 50,
                 "topic_research": 40, "site_visit": 40}
FADE_DAYS = 30
FRESH = 30  # intent at or above this counts as a new signal


def _get(context, key):
    try:
        return context.get_input(key)
    except Exception:
        return None


def _s(context, key):
    v = _get(context, key)
    return "" if v is None else str(v).strip()


def _b(context, key):
    v = _get(context, key)
    return v is True or str(v).strip().lower() == "true"


def _date(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00")[:25])
    except ValueError:
        try:
            parsed = datetime.strptime(value[:10], "%Y-%m-%d")
        except ValueError:
            return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _intent(key, at, now):
    if key not in SIGNAL_WEIGHT or not at:
        return 0
    age_days = max(0.0, (now - at).total_seconds() / 86400)
    return round(SIGNAL_WEIGHT[key] * max(0.0, 1 - age_days / FADE_DAYS))


def _allowed(play):
    return not PLAYS or play in PLAYS


def handler(context):
    now = datetime.now(timezone.utc)
    region, revenue = _s(context, "hq_region"), _s(context, "revenue_band")
    size, segment = _s(context, "employee_band") or "unknown", _s(context, "segment")

    # 1. Gates: any fail is Out (lane P5).
    gate_fail = []
    hq_unknown = region in ("", "Unknown")
    if not hq_unknown and region not in REGION_POINTS:
        gate_fail.append("outside target regions")
    if revenue == "below_floor":
        gate_fail.append("revenue under " + FLOOR_LABEL)
    if size == "small" and revenue != "above_floor":
        gate_fail.append("too small without proven revenue")
    if GATES.get("competitor", True) and _b(context, "competitor"):
        gate_fail.append("competitor")
    if GATES.get("b2c", True) and _b(context, "consumer_business"):
        gate_fail.append("B2C")
    if GATES.get("pre_revenue", True) and _b(context, "pre_revenue_or_solo"):
        gate_fail.append("pre-revenue or solo")

    # 2. Fit: line score x line multiplier, then tier.
    if segment in LINE:
        line_score = 50 + int(SIZE_POINTS.get(size, SIZE_POINTS.get("unknown", 10))) + REGION_POINTS.get(region, 0)
        fit = round(line_score * MULTIPLIER[segment])
    else:
        fit = 0
    if gate_fail:
        tier = "Out"
    elif fit == 0 or hq_unknown:
        tier = "Review"
    else:
        tier = "A" if fit >= TIERS["A"] else "B" if fit >= TIERS["B"] else "C" if fit >= TIERS["C"] else "D"

    # 3. Intent: last signal's weight, fading to 0 over 30 days.
    last_signal = _s(context, "last_signal")
    signal_key = last_signal.split(":")[0]
    intent = _intent(signal_key, _date(_s(context, "last_signal_at")), now)
    fresh = intent >= FRESH

    # 4. Warmth: warmest of the CRM history and a fresh website visit.
    candidates = [_s(context, "crm_warmth") or "cold"]
    if fresh and signal_key in ("site_late_stage", "site_segment_page"):
        candidates.append(signal_key)
    candidates = [c for c in candidates if c in WARMTH] or ["cold"]
    warmth = min(candidates, key=WARMTH.index)
    warm = warmth != "cold"
    # A visit that made the account warm does not also count as a separate new signal.
    if signal_key == warmth and signal_key in ("site_late_stage", "site_segment_page"):
        fresh = False

    # 5. Lane grid. Internal values: P1, P2, P3, Hold, Out.
    if tier in ("Out", "D"):
        lane = "Out"
    elif tier == "Review":
        lane = "Hold"
    elif tier == "A":
        lane = "P1" if (warm and fresh and revenue == "above_floor") else "P2" if (warm or fresh) else "P3"
    elif tier == "B":
        lane = "P2" if (warm and fresh) else "P3" if (warm or fresh) else "Hold"
    else:  # C
        lane = "P3" if (warm and fresh) else "Out" if not (warm or fresh) else "Hold"
    if HOLD_COLD_SEGMENT and segment == HOLD_COLD_SEGMENT and not warm and not fresh and lane == "P3":
        lane = "Hold"  # optional: this line without warmth or a signal waits instead of nurture
    # Always-P1 routes, whatever the tier, unless a gate failed or tier D.
    if tier not in ("Out", "D") and warmth in ("referral", "site_late_stage"):
        lane = "P1"
    # Revisit window: comes back as P2 without a new signal (never P1 on that alone).
    if warmth == "lost_revisit" and tier in ("A", "B") and lane in ("P3", "Hold"):
        lane = "P2"

    # 6. One play, warmest reason first.
    play = ""
    if lane in ("P1", "P2"):
        if warmth in ("referral", "site_late_stage", "champion_moved", "stalled_deal", "site_segment_page", "engaged"):
            play = warmth
        elif warmth in ("lost_proposal", "lost_revisit"):
            play = "lost_proposal" if (fresh or warmth == "lost_revisit") else ""
        elif fresh and signal_key in ("new_head", "pre_hire"):
            play = signal_key
        # A P2 play the user did not pick has no workflow: nurture instead. P1 routes always alert.
        if lane == "P2" and play and not _allowed(play):
            play = ""
        if not play:
            lane = "P3"

    # 7. Customers never enter a new-business play.
    if _b(context, "customer"):
        lane, play = "Customer", ""

    # 8. Cooldown: an account with a draft in flight keeps its current lane and play (only warmth and intent update),
    # so it stays in its sequence audience. A new P1 or P2 inside the hold waits. Referrals never wait.
    cooldown = _date(_s(context, "cooldown_until"))
    if cooldown and cooldown > now and lane in ("P1", "P2") and warmth != "referral":
        cur, cur_play = _s(context, "current_priority"), _s(context, "current_play")
        lane, play = (cur, cur_play) if (cur in ("P1", "P2") and cur_play) else ("Hold", "")

    # Public lane names: P4 = enrich first (tier Review), P5 = not a fit (Out). Hold = a fit, waiting.
    priority = "P5" if lane == "Out" else "P4" if (lane == "Hold" and tier == "Review") else lane

    line_name = LINE.get(segment, "No ICP line")
    reasons = "; ".join(gate_fail) if gate_fail else f"{line_name}, fit {fit}"
    rationale = (f"Tier {tier} ({reasons}). Warmth {warmth}, intent {intent}"
                 f"{' from ' + last_signal if last_signal and intent else ''}. {priority}"
                 f"{' · ' + play if play else ''}."
                 f"{' Revisit window open: lost long enough ago on a timing-type reason.' if warmth == 'lost_revisit' else ''}"
                 f"{' Inside cooldown until ' + _s(context, 'cooldown_until')[:10] + '.' if (cooldown and cooldown > now) else ''}"
                 f" {_s(context, 'fit_evidence')}").strip()[:900]
    return {
        "account_id": _get(context, "account_id") or 0,
        "fit_score": fit, "tier": tier, "fit_line": line_name if segment in LINE else "",
        "warmth": warmth, "intent_score": intent, "priority": priority, "play": play,
        "rationale": rationale, "scored_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "rescore": False,
    }
