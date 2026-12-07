#!/usr/bin/env python3
"""Build the saved segments from icp.json and ids.json: count first, then create or update. Draft-safe.

Usage:
  python3 scripts/build_segments.py --icp icp.json --ids ids.json --workspace <id> --group crm   --print   # show filters only
  python3 scripts/build_segments.py --icp icp.json --ids ids.json --workspace <id> --group crm   --count   # count, no writes
  python3 scripts/build_segments.py --icp icp.json --ids ids.json --workspace <id> --group crm   --apply   # create/update
Groups:
  crm        CRM history: Lost proposal, Revisit window, Stalled deal, Champion moved, Engaged, Referral
  lanes      Scoring queue, P1 Act today, one P2 per picked play, P3 Nurture, P4 Enrich first, P5 Not a fit, Waiting
  campaigns  one people segment per picked play: the chosen contact of a Ready draft, with an email
Each segment is named '<prefix> <name>'. An existing segment with that exact name is updated, never duplicated.
Every count comes from `clay audiences records search-count --filter`, run now. Creating segments spends no credits.
Writes seg:<name> ids into ids.json and the filters into <ids dir>/segments/<name>.json.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_workflow import clay, CliError, list_all_pages  # noqa: E402
import state  # noqa: E402

ROOTS = {"companies": ("account_entity_field_values", "ACCOUNT"), "people": ("contact_entity_field_values", "CONTACT"),
         "deals": ("opportunity", "CUSTOM")}
PLAY_LABELS = {"lost_proposal": "Lost proposal", "stalled_deal": "Stalled deal", "champion_moved": "Champion moved",
               "engaged": "Engaged, no deal", "new_head": "New sales leader", "pre_hire": "Pre-hire"}


def display(name):
    head, _, play = name.partition(" ")
    if head in ("P2", "Sequence") and play in PLAY_LABELS:
        return head + " " + PLAY_LABELS[play]
    return name


def leaf(entity, key, op, value=None, unit=None):
    root, etype = ROOTS[entity]
    n = {"type": "BinOp", "key": key, "dataPath": [root, "field", key], "operator": op, "entityType": etype}
    if value is not None:
        n["value"] = value
    if unit:
        n["timeUnit"] = unit
    return n


def group(mode, *items):
    return {"type": "GroupOp", "combinationMode": mode, "items": [i for i in items if i]}


def need(ids, key):
    if key not in ids:
        raise SystemExit(f"ids.json has no '{key}'. Run setup_fields.py first (or map it by hand).")
    return ids[key]


def norm_domain(d):
    d = str(d or "").strip().lower()
    for pre in ("https://", "http://"):
        if d.startswith(pre):
            d = d[len(pre):]
    if d.startswith("www."):
        d = d[4:]
    return d.split("/")[0].strip(".")


def scope(icp, ids):
    """Pilot scope: exact domain equality, one Equal leaf per domain in an Or group. Never contains:
    'rookforge.example' must not pull in 'brookforge.example'."""
    doms = sorted({norm_domain(d) for d in (icp.get("scope_domains") or []) if norm_domain(d)})
    if not doms:
        return None
    key = ids.get("field:Domain", "domain")
    return group("Or", *[leaf("companies", key, "Equal", d) for d in doms])


def crm_segments(icp, ids):
    sc = scope(icp, ids)
    lost_reason = ids.get("field:Closed Lost Reason")
    out = []
    lost = [leaf("deals", "is_won", "False"), leaf("deals", "is_closed", "True"),
            leaf("deals", "close_date", "WithinLast", int(icp.get("lost_months", 12)), "month")]
    if lost_reason:
        lost += [leaf("deals", lost_reason, "NotContain", r) for r in icp.get("lost_exclude_reasons", []) if r]
    out.append(("CRM Lost proposal", "A deal closed lost in the last %s months, not lost as a bad fit." % icp.get("lost_months", 12),
                group("And", *lost, sc)))
    rv = icp.get("revisit") or {}
    if (not lost_reason or not rv.get("reasons")) and rv.get("date_only"):
        out.append(("CRM Revisit window", "Lost %s to %s months ago (dates only: this CRM has no usable lost reasons)." % (rv.get("min_months", 3), rv.get("max_months", 12)),
                    group("And", leaf("deals", "is_won", "False"), leaf("deals", "is_closed", "True"),
                          leaf("deals", "close_date", "WithinLast", int(rv.get("max_months", 12)), "month"),
                          leaf("deals", "close_date", "NotWithinLast", int(rv.get("min_months", 3)), "month"), sc)))
    elif lost_reason and rv.get("reasons"):
        out.append(("CRM Revisit window", "Lost %s to %s months ago on a timing-type reason: the time they asked for has passed." % (rv.get("min_months", 3), rv.get("max_months", 12)),
                    group("And", leaf("deals", "is_won", "False"), leaf("deals", "is_closed", "True"),
                          leaf("deals", "close_date", "WithinLast", int(rv.get("max_months", 12)), "month"),
                          leaf("deals", "close_date", "NotWithinLast", int(rv.get("min_months", 3)), "month"),
                          leaf("deals", lost_reason, "ContainAny", list(rv["reasons"])), sc)))
    out.append(("CRM Stalled deal", "An open deal whose close date passed in the last %s months." % icp.get("stalled_months", 12),
                group("And", leaf("deals", "is_closed", "False"),
                      leaf("deals", "close_date", "WithinLast", int(icp.get("stalled_months", 12)), "month"), sc)))
    markers = icp.get("crm_markers") or {}
    cust = markers.get("customer")
    cust_leaf = None
    if cust and ("field:" + cust["field"]) in ids:
        vals = cust["value"] if isinstance(cust["value"], list) else [cust["value"]]  # one value or a list
        nots = [leaf("companies", ids["field:" + cust["field"]], "NotEqual", v) for v in vals]
        cust_leaf = nots[0] if len(nots) == 1 else group("And", *nots)
    for key, name, desc in (("champion", "CRM Champion moved", "A past champion now works here, and the company is not a customer."),
                            ("engaged", "CRM Engaged", "Engaged with you but has no deal yet."),
                            ("referral", "CRM Referral", "An open deal that came from a referral.")):
        m = markers.get(key)
        if not m or not m.get("value") or ("field:" + m["field"]) not in ids:
            continue
        items = [leaf(m["entity"], ids["field:" + m["field"]], m.get("operator", "Equal"), m["value"])]
        if key == "champion" and cust_leaf:
            items.append(cust_leaf)
        if key == "referral":
            items.insert(0, leaf("deals", "is_closed", "False"))
        out.append((name, desc, group("And", *items, sc)))
    return out


def lane_segments(icp, ids):
    f = lambda k: need(ids, "field:" + k)  # noqa: E731
    sc = scope(icp, ids)
    out = [("Scoring queue", "Companies that need a score: never scored, or sent back by a change.",
            group("And", group("Or", leaf("companies", f("Scored At"), "Empty"), leaf("companies", f("Rescore"), "True")), sc) if sc
            else group("Or", leaf("companies", f("Scored At"), "Empty"), leaf("companies", f("Rescore"), "True"))),
           ("P1 Act today", "Referrals, and top-fit warm accounts with a fresh signal. A person acts today.",
            group("And", leaf("companies", f("Priority"), "Equal", "P1")))]
    for play in icp.get("plays") or []:
        out.append(("P2 " + play, "P2 accounts whose one play is %s. Starts that play's workflow." % PLAY_LABELS.get(play, play),
                    group("And", leaf("companies", f("Priority"), "Equal", "P2"), leaf("companies", f("Play"), "Equal", play))))
    out += [("P3 Nurture", "Good fit, not ready for a play. Keep warm.", group("And", leaf("companies", f("Priority"), "Equal", "P3"))),
            ("P4 Enrich first", "Missing data: enrich or check by hand before scoring means anything.", group("And", leaf("companies", f("Priority"), "Equal", "P4"))),
            ("P5 Not a fit", "Failed a fit rule. Left out of every play.", group("And", leaf("companies", f("Priority"), "Equal", "P5"))),
            ("Waiting", "A fit with nothing to act on yet, or inside its cooldown.", group("And", leaf("companies", f("Priority"), "Equal", "Hold")))]
    return out


def campaign_segments(icp, ids):
    f = lambda k: need(ids, "field:" + k)  # noqa: E731
    out = []
    for play in icp.get("plays") or []:
        out.append(("Sequence " + play, "The one chosen contact of each Ready %s draft, with an email. The sequence's lead list." % PLAY_LABELS.get(play, play),
                    group("And", leaf("people", f("Chosen For Play"), "Equal", play), leaf("people", "email", "NotEmpty"),
                          leaf("companies", f("Play Status"), "Equal", "Ready for sequence"),
                          leaf("companies", f("Priority"), "Equal", "P2"), leaf("companies", f("Play"), "Equal", play))))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--icp", required=True)
    ap.add_argument("--ids", required=True)
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--group", required=True, choices=["crm", "lanes", "campaigns"])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--print", action="store_true")
    mode.add_argument("--count", action="store_true")
    mode.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    icp = json.load(open(a.icp))
    ids = json.load(open(a.ids)) if os.path.exists(a.ids) else {}
    segs = {"crm": crm_segments, "lanes": lane_segments, "campaigns": campaign_segments}[a.group](icp, ids)
    entity = "people" if a.group == "campaigns" else "companies"
    prefix = icp["prefix"]
    out_dir = os.path.join(os.path.dirname(os.path.abspath(a.ids)), "segments")
    os.makedirs(out_dir, exist_ok=True)

    if a.print:
        for name, desc, flt in segs:
            print(f"## {prefix} {display(name)}\n{desc}\n{json.dumps(flt)}\n")
        return
    try:
        ws = str(((clay("workspaces", "current") or {}).get("workspace") or {}).get("id") or "")
        if ws != str(a.workspace):
            print(f"WRONG WORKSPACE: current is {ws}, expected {a.workspace}. Nothing was changed.")
            sys.exit(4)
        existing = {}
        st = state.bind(a.ids, a.workspace, icp) if a.apply else state.load(a.ids)
        if a.apply:
            for s in (list_all_pages("audiences", "list", "--entity-type", entity)):
                existing[s.get("name")] = s.get("id")
        rows = []
        for name, desc, flt in segs:
            full = f"{prefix} {display(name)}"
            path = os.path.join(out_dir, re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-") + ".json")
            json.dump(flt, open(path, "w"))
            n = clay("audiences", "records", "search-count", "--entity-type", entity, "--filter", path).get("count")
            sid = existing.get(full, "")
            action = "count only"
            if a.apply:
                if sid and not state.owns(st, sid):
                    action = "LEFT ALONE (exists, not created by this run)"
                    rows.append((full, n, action, sid))
                    continue
                if sid:
                    clay("audiences", "update", sid, "--filter", path, "--description", desc)
                    action = "updated"
                else:
                    sid = clay("audiences", "create", "--entity-type", entity, "--name", full, "--description", desc, "--filter", path)["id"]
                    state.record(a.ids, "segment", sid, full, entity)
                    action = "created"
                ids["seg:" + name] = sid
            rows.append((full, n, action, sid))
        for full, n, action, sid in rows:
            print(f"{full:42} {str(n):>7}  {action:10} {sid}")
        if any(r[2].startswith("LEFT ALONE") for r in rows):
            print("STOPPED: a segment with the same name exists and was not created by this run. Pick another prefix.")
            json.dump(ids, open(a.ids, "w"), indent=1, sort_keys=True)
            sys.exit(1)
    except CliError as e:
        print("STOPPED: " + str(e))
        json.dump(ids, open(a.ids, "w"), indent=1, sort_keys=True)
        sys.exit(1)
    if a.apply:
        json.dump(ids, open(a.ids, "w"), indent=1, sort_keys=True)
        print("Saved " + a.ids)


if __name__ == "__main__":
    main()
