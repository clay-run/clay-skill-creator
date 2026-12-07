#!/usr/bin/env python3
"""Phase 1 audit. Read only, 0 credits. Every number is a Clay call made now.

Usage:
  python3 scripts/audit.py --workspace <id> --ids abm/ids.json --discover       # before the ICP questions
  python3 scripts/audit.py --workspace <id> --ids abm/ids.json --won-profile    # suggested ICP from closed-won
  python3 scripts/audit.py --workspace <id> --ids abm/ids.json --icp abm/icp.json --coverage   # per play, after the ICP

--discover     what the CRM really holds: deals won/lost/open, lost in 12 months, stalled, close-date coverage,
               lost-reason shape (dropdown, free text or empty) and its values, pipelines, lifecycle values,
               people-to-company link rate, size warnings. Filters never use stage names: only is_closed,
               is_won and close_date, which mean the same whatever the CRM.
--won-profile  closed-won companies by industry, size band, country and revenue band: offered as default ICP answers.
--coverage     for each CRM-history segment (and so each play): eligible accounts, % with a contact who has an
               email, % with written grounding (a lost reason or deal description), and a build / skip
               recommendation with the reason.
The analysis lives in pure functions (reason_shape, size_band, profile, recommend) so it is tested offline.
"""
import argparse
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

TINY_LOST = 50
HUGE_COMPANIES = 50000
MIN_ELIGIBLE = 5
MIN_CONTACTABLE = 0.30
MIN_GROUNDED = 0.30


# ---------- pure analysis (no Clay calls) ----------

def reason_shape(values):
    """values: list of (value, count) for lost deals. Returns (shape, filled, distinct)."""
    filled = sum(c for v, c in values if v not in (None, "", "(no reason)"))
    total = sum(c for _, c in values)
    distinct = len([v for v, c in values if v not in (None, "", "(no reason)")])
    if total == 0 or filled == 0:
        return "empty", 0, 0
    if distinct > 25 and distinct / max(filled, 1) > 0.5:
        return "free_text", filled, distinct
    return "dropdown", filled, distinct


def size_band(n):
    try:
        n = float(n)
    except (TypeError, ValueError):
        return "unknown"
    for top, label in ((10, "1-10"), (50, "11-50"), (200, "51-200"), (500, "201-500"), (1000, "501-1000"), (5000, "1001-5000")):
        if n <= top:
            return label
    return "5000+"


def _load_parser():
    """Use the exact revenue parser the Clay code node uses (references/templates/code/fit_rules.py)."""
    import re
    src = open(os.path.join(os.path.dirname(HERE), "references", "templates", "code", "fit_rules.py")).read()
    start, end = src.index("UNIT = {"), src.index("def handler(context):")
    ns = {"re": re}
    exec(src[start:end], ns)
    return ns["parse_revenue"]


parse_revenue = _load_parser()


def revenue_band(v):
    rev = parse_revenue(v)
    if rev is None:
        return "unknown"
    mid = rev[0] if rev[1] == float("inf") else (rev[0] + rev[1]) / 2
    for top, label in ((1e6, "under $1M"), (1e7, "$1M-$10M"), (5e7, "$10M-$50M"), (2.5e8, "$50M-$250M")):
        if mid < top:
            return label
    return "$250M+"


def profile(records, keys):
    """records: list of field dicts. keys: dict label -> field id. Returns label -> Counter (top 8)."""
    out = {}
    for label, fid in keys.items():
        c = collections.Counter()
        for f in records:
            v = f.get(fid)
            if label == "Size":
                v = size_band(v)
            elif label == "Revenue":
                v = revenue_band(v)
            c[str(v) if v not in (None, "") else "unknown"] += 1
        out[label] = c.most_common(8)
    return out


def recommend(segment, eligible, contactable, grounded, needs_grounding):
    """Return (build: bool, reason: str) for one play's segment."""
    if eligible is None:
        return False, "no data for this segment"
    if eligible < MIN_ELIGIBLE:
        return False, f"only {eligible} eligible accounts (under {MIN_ELIGIBLE}): not worth a play yet"
    cr = (contactable or 0) / eligible
    if cr < MIN_CONTACTABLE:
        return False, f"only {round(cr * 100)}% have a contact with an email: fix contacts first"
    if needs_grounding and grounded is not None:
        gr = grounded / eligible
        if gr < MIN_GROUNDED:
            return True, (f"build, but expect many Needs review drafts: only {round(gr * 100)}% have a lost reason or "
                          "deal description to write from")
    return True, f"{eligible} accounts, {round(cr * 100)}% contactable"


def warnings(lost_deals, companies):
    out = []
    if lost_deals is not None and lost_deals < TINY_LOST:
        out.append(f"Small CRM: {lost_deals} lost deals (under {TINY_LOST}). The lost-deal plays will be small; "
                   "results are still useful but counts will be low.")
    if companies is not None and companies >= HUGE_COMPANIES:
        out.append(f"Large CRM: {companies} companies. Start with a pilot scope (10 to 50 domains), and run "
                   "scoring and plays in batches with an estimate for each.")
    return out


# ---------- Clay calls ----------

def main():
    from build_workflow import clay, CliError
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--ids", required=True)
    ap.add_argument("--icp")
    ap.add_argument("--months", type=int, default=12)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--discover", action="store_true")
    mode.add_argument("--won-profile", action="store_true")
    mode.add_argument("--coverage", action="store_true")
    a = ap.parse_args()
    ids = json.load(open(a.ids)) if os.path.exists(a.ids) else {}
    days = int(round(a.months * 365 / 12))

    def count(q):
        return clay("audiences", "records", "search-count", "--query", q).get("count")

    def get_records(entity, rec_ids):
        out = []
        for i in range(0, len(rec_ids), 100):
            chunk = ",".join(str(x) for x in rec_ids[i:i + 100])
            out += [r.get("fields") or {} for r in clay("audiences", "records", "get", "--entity-type", entity, "--ids", chunk).get("data") or []]
        return out

    try:
        ws = str(((clay("workspaces", "current") or {}).get("workspace") or {}).get("id") or "")
        if ws != str(a.workspace):
            print(f"WRONG WORKSPACE: current is {ws}, expected {a.workspace}.")
            sys.exit(4)
        lost = "is_closed = true and is_won = false"
        recent = f"close_date >= today() - interval {days} day"

        if a.discover:
            companies = clay("audiences", "records", "search-count", "--entity-type", "companies").get("count")
            deals = count("count from opportunities") or 0
            lost_n = count(f"count from opportunities where {lost}")
            rows = [
                ("Companies", companies),
                ("Deals, total", deals),
                ("Deals won", count("count from opportunities where is_won = true")),
                ("Deals lost", lost_n),
                ("Deals open", count("count from opportunities where is_closed = false")),
                ("Deals with a close date", count("count from opportunities where close_date is_not_null")),
                (f"Deals lost in the last {a.months} months", count(f"count from opportunities where {lost} and {recent}")),
                (f"Open deals past their close date (last {a.months} months)", count(f"count from opportunities where is_closed = false and close_date < today() and {recent}")),
                (f"Companies with a deal lost 3 to {a.months} months ago", count(f"count from companies where opportunities.exists({lost} and {recent} and close_date < today() - interval 91 day)")),
                ("Companies with at least one linked person", count("count from companies where people.exists(name is_not_null)")),
            ]
            for name, n in rows:
                print(f"{name:62} {n}")
            for w in warnings(lost_n, companies):
                print("WARNING: " + w)

            lr = ids.get("field:Closed Lost Reason")
            if lr:
                rids = clay("audiences", "records", "search-ids", "--query", f"select from opportunities where {lost} and {recent}", "--limit", "5000").get("data") or []
                c = collections.Counter(str(f.get(lr)) if f.get(lr) not in (None, "") else "(no reason)" for f in get_records("deals", rids))
                shape, filled, distinct = reason_shape(list(c.items()))
                print(f"\nClosed lost reason, last {a.months} months: {shape} ({filled} of {sum(c.values())} lost deals have one, {distinct} distinct values)")
                for v, n in c.most_common(30):
                    print(f"  {n:5}  {v}")
                if shape == "empty":
                    print("  No lost reasons: the revisit window will use dates only. Ask the person how a 'not now' loss is recorded.")
                elif shape == "free_text":
                    print("  Free text: pick short words that mark a timing loss (for example budget, timing, board) and a bad-fit loss.")
            else:
                print("\nNo Closed Lost Reason field mapped: the revisit window will use dates only.")

            dfields = {f.get("name"): f.get("id") for f in clay("audiences", "fields", "list", "--entity-type", "deals").get("data") or []}
            pipe = next((fid for n, fid in dfields.items() if "pipeline" in str(n).lower()), None)
            if pipe:
                vals = clay("audiences", "fields", "list-values", pipe, "--entity-type", "deals").get("data") or []
                print("\nPipelines: " + ", ".join(f"{v.get('value')} ({v.get('count')})" for v in vals))
            for key, entity in (("Lifecycle Stage", "companies"), ("Lifecycle Stage (contact)", "people")):
                fid = ids.get("field:" + key)
                if fid:
                    vals = clay("audiences", "fields", "list-values", fid, "--entity-type", entity).get("data") or []
                    print(f"\n{key} values: " + ", ".join(f"{v.get('value')} ({v.get('count')})" for v in vals[:15]))
            return

        if a.won_profile:
            rids = clay("audiences", "records", "search-ids", "--query", "select from companies where opportunities.exists(is_won = true)", "--limit", "1000").get("data") or []
            recs = get_records("companies", rids)
            keys = {"Industry": ids.get("field:Industry", "industry"), "Size": ids.get("field:Employee count", "employee_count"),
                    "Country": ids.get("field:Country", "location_country"), "Revenue": ids.get("field:Annual revenue", "revenue")}
            print(f"Closed-won companies read: {len(recs)}")
            for label, top in profile(recs, keys).items():
                print(f"\n{label}:")
                for v, n in top:
                    print(f"  {n:5}  {v}")
            print("\nOffer these as the default ICP answers; the person confirms or changes them.")
            return

        if a.coverage:
            import build_segments as b
            icp = json.load(open(a.icp))
            out_dir = os.path.join(os.path.dirname(os.path.abspath(a.ids)), "segments")
            os.makedirs(out_dir, exist_ok=True)
            plays = {"CRM Lost proposal": "lost_proposal (with a fresh signal)", "CRM Revisit window": "lost_proposal",
                     "CRM Stalled deal": "stalled_deal", "CRM Champion moved": "champion_moved", "CRM Engaged": "engaged",
                     "CRM Referral": "P1 alert (referrals are always P1)"}
            needs_grounding = {"CRM Lost proposal", "CRM Revisit window", "CRM Stalled deal"}
            email_leaf = b.leaf("people", "email", "NotEmpty")
            ground = []
            if ids.get("field:Closed Lost Reason"):
                ground.append(b.leaf("deals", ids["field:Closed Lost Reason"], "NotEmpty"))
            if ids.get("field:Deal Description"):
                ground.append(b.leaf("deals", ids["field:Deal Description"], "NotEmpty"))
            print("Coverage is measured on the whole CRM segment, never the pilot scope.")
            print(f"{'Segment':26} {'Play':36} {'Eligible':>8} {'Contact w/ email':>17} {'Grounded':>9}  Recommendation")
            for name, desc, flt in b.crm_segments(dict(icp, scope_domains=[]), ids):
                def cnt(extra):
                    f2 = {"type": "GroupOp", "combinationMode": "And", "items": [flt] + extra}
                    p = os.path.join(out_dir, "_coverage.json")
                    json.dump(f2, open(p, "w"))
                    return clay("audiences", "records", "search-count", "--entity-type", "companies", "--filter", p).get("count")
                el = cnt([])
                ct = cnt([email_leaf]) if el else 0
                gr = cnt([{"type": "GroupOp", "combinationMode": "Or", "items": ground}]) if (el and ground and name in needs_grounding) else None
                build, why = recommend(name, el, ct, gr, name in needs_grounding)
                pct = lambda x: "n/a" if x is None else (f"{round(100 * x / el)}%" if el else "0%")  # noqa: E731
                print(f"{name:26} {plays.get(name, ''):36} {el:>8} {pct(ct):>17} {pct(gr):>9}  {'BUILD' if build else 'SKIP'}: {why}")
            sig = clay("signals", "list").get("data") or []
            print(f"\nnew_head and pre_hire need Clay signals: {len(sig)} signal(s) exist in this workspace. "
                  "Build those plays only if the person wants signals (billed per record checked).")
            print("Notes: the share of accounts with CRM notes is only known by reading them (HubSpot or Salesforce lookup; "
                  "other CRMs: no notes are read). Offer a sample read of up to 20 accounts on a yes; until then 'Grounded' is the proxy.")
    except CliError as e:
        print("STOPPED: " + str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
