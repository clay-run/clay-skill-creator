#!/usr/bin/env python3
"""End-of-phase self-check: recount what was built against the plan and the state file. Read only.

Usage:
  python3 scripts/selfcheck.py --ids abm/ids.json --icp abm/icp.json --workspace <id> --phase 1|2|3

Checks, for the phase:
  1  every engine field exists with its recorded name; every CRM segment in the plan exists, is in the state file,
     and its saved count equals a fresh count of its filter; the warmth workflow validates and has its nodes
  2  the lane segments (as 1); the scoring workflow validates and has every node of its template
  4  (--play, --accounts) each account has a draft, word counts in range, and each Ready draft has its contact
     marked and in the play's sequence audience
  3  one play workflow per picked play (validates, all nodes), the sequence audiences, one draft sequence per play
     with 2 steps
Prints PASS or FAIL per line and exits 2 on any FAIL. Report success to the person only after a clean self-check.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from build_workflow import clay, CliError, PLAY_LABELS, select_head  # noqa: E402
import build_segments as b  # noqa: E402
import state  # noqa: E402

FAILS = []


WARNS = []


def line(ok, what):
    print(("PASS  " if ok else "FAIL  ") + what)
    if not ok:
        FAILS.append(what)


ICP = {}


def template_nodes(name):
    """The planned node names, with the CRM head for icp.json's crm."""
    spec = json.loads(select_head(open(os.path.join(ROOT, "references", "templates", "workflows", name)).read(), ICP))
    return [t["name"] for t in spec.get("triggers", []) if not t.get("optional")] + [n["name"] for n in spec["nodes"]]


def check_segments(group, icp, ids, st, out_dir):
    segs = {"crm": b.crm_segments, "lanes": b.lane_segments, "campaigns": b.campaign_segments}[group](icp, ids)
    entity = "people" if group == "campaigns" else "companies"
    for name, _desc, flt in segs:
        sid = ids.get("seg:" + name)
        full = f"{icp['prefix']} {b.display(name)}"
        if not sid:
            line(False, f"segment {full}: not built (no id)")
            continue
        line(state.owns(st, sid), f"segment {full}: recorded in the state file")
        try:
            saved = clay("audiences", "records", "search-count", "--entity-type", entity, "--audience-id", sid).get("count")
        except CliError as e:
            line(False, f"segment {full}: cannot be read ({e})")
            continue
        p = os.path.join(out_dir, "_selfcheck.json")
        json.dump(flt, open(p, "w"))
        fresh = clay("audiences", "records", "search-count", "--entity-type", entity, "--filter", p).get("count")
        line(saved == fresh, f"segment {full}: saved count {saved} = fresh count {fresh}")


def check_workflow(name, template, st, ids, extra_skip=()):
    wf = ids.get("wf:" + name)
    if not wf:
        line(False, f"workflow {name}: not built")
        return
    line(state.owns(st, wf), f"workflow {name}: recorded in the state file")
    g = clay("workflows", "graph", "get", wf)
    have = {n.get("name") for n in (g.get("summary") or g).get("nodes") or []}
    want = [n for n in template_nodes(template) if n not in extra_skip]
    missing = [n for n in want if n not in have]
    line(not missing, f"workflow {name}: {len(want) - len(missing)} of {len(want)} planned nodes" + (f" (missing: {', '.join(missing)})" if missing else ""))
    v = clay("workflows", "graph", "validate", wf)
    line(bool(v.get("valid")), f"workflow {name}: graph valid" + ("" if v.get("valid") else f" ({v.get('errors')})"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", required=True)
    ap.add_argument("--icp", required=True)
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--phase", required=True, choices=["1", "2", "3", "4"])
    ap.add_argument("--play", help="phase 4: the play")
    ap.add_argument("--accounts", help="phase 4: the accounts just written")
    a = ap.parse_args()
    icp = json.load(open(a.icp))
    ICP.update(icp)
    ids = json.load(open(a.ids))
    st = state.load(a.ids)
    out_dir = os.path.join(os.path.dirname(os.path.abspath(a.ids)), "segments")
    os.makedirs(out_dir, exist_ok=True)
    p = icp["prefix"]
    try:
        ws = str(((clay("workspaces", "current") or {}).get("workspace") or {}).get("id") or "")
        if ws != str(a.workspace) or (st["workspace"] and ws != st["workspace"]):
            print(f"WRONG WORKSPACE: current {ws}, expected {a.workspace}.")
            sys.exit(4)
        if a.phase == "1":
            fields = {}
            for entity in ("companies", "people"):
                for f in clay("audiences", "fields", "list", "--entity-type", entity).get("data") or []:
                    fields[f["id"]] = f["name"]
            spec = json.load(open(os.path.join(ROOT, "references", "templates", "fields.json")))
            for entity in ("companies", "people"):
                for f in spec[entity]:
                    fid = ids.get("field:" + f["name"])
                    line(bool(fid) and fid in fields and state.owns(st, fid), f"field {ids.get('name:' + f['name'], f['name'])}: exists and recorded")
            check_segments("crm", icp, ids, st, out_dir)
            built = [n for n, _d, _f in b.crm_segments(icp, ids)]
            skip = [f"CRM {x}" for x in ("Referral", "Champion moved", "Revisit window", "Lost proposal", "Stalled deal", "Engaged") if f"CRM {x}" not in built]
            check_workflow(f"{p} CRM history to warmth", "warmth.json", st, ids, skip)
        elif a.phase == "2":
            check_segments("lanes", icp, ids, st, out_dir)
            check_workflow(f"{p} Scoring", "scoring.json", st, ids)
        elif a.phase == "4":
            from check_batch import check_draft
            seq = ids.get("seg:Sequence " + a.play)
            recs = clay("audiences", "records", "get", "--entity-type", "companies", "--ids", a.accounts).get("data") or []
            ready = marked_n = 0
            for r in recs:
                f = r.get("fields") or {}
                g = lambda k: f.get(ids.get("field:" + k))  # noqa: E731
                name = f.get(ids.get("field:Company name", "org_name")) or r.get("recordId")
                status, probs = check_draft({"brief": g("Play Brief"), "p1": g("Email P1"), "p2": g("Email P2"), "p3": g("Email P3"),
                                             "e2p1": g("Email 2 P1"), "e2p2": g("Email 2 P2"), "status": g("Play Status"), "contact": g("Best Contact")})
                line(bool(g("Play Status")), f"{name}: draft written ({g('Play Status') or 'none'})")
                line(not [x for x in probs if "words" in x], f"{name}: word counts in range")
                if status != "Ready for sequence":
                    continue
                ready += 1
                dom = f.get(ids.get("field:Domain", "domain"))
                marked = {"type": "GroupOp", "combinationMode": "And", "items": [
                    b.leaf("people", ids["field:Chosen For Play"], "Equal", a.play), b.leaf("companies", ids.get("field:Domain", "domain"), "Equal", dom)]}
                p = os.path.join(out_dir, "_selfcheck.json")
                json.dump(marked, open(p, "w"))
                n = clay("audiences", "records", "search-count", "--entity-type", "people", "--filter", p).get("count")
                line(bool(n), f"{name}: chosen contact marked for {a.play}")
                marked_n += bool(n)
                if seq:
                    json.dump({"type": "GroupOp", "combinationMode": "And", "items": [b.leaf("companies", ids.get("field:Domain", "domain"), "Equal", dom)]}, open(p, "w"))
                    # --audience-id and --filter cannot be combined: fetch both id sets and intersect them here.
                    at_co = set(clay("audiences", "records", "search-ids", "--entity-type", "people", "--filter", p, "--limit", "1000").get("data") or [])
                    in_seq = set(clay("audiences", "records", "search-ids", "--entity-type", "people", "--audience-id", seq, "--limit", "10000").get("data") or [])
                    line(bool(at_co & in_seq), f"{name}: in the sequence audience (needs an email on the contact)")
            if not ready or not marked_n:
                WARNS.append(1)
                print(f"WARN  {ready} of {len(recs)} Ready, {marked_n} contacts marked, audience "
                      f"{'empty' if not marked_n else 'has members'}: nothing would reach the sequence. Read the Check first lines.")
        else:
            check_segments("campaigns", icp, ids, st, out_dir)
            for play in icp.get("plays") or []:
                check_workflow(f"{p} P2 · {PLAY_LABELS.get(play, play)}", "play.json", st, ids)
                sid = ids.get("sequence:" + play)
                if not sid:
                    line(False, f"sequence {play}: not built")
                    continue
                seq = clay("sequences", "get", sid)
                steps = len(((seq.get("variants") or [{}])[0]).get("sequence") or [])
                line(state.owns(st, sid) and seq.get("status") == "draft" and steps == 2,
                     f"sequence {seq.get('name')}: draft, {steps} steps, recorded")
    except CliError as e:
        line(False, "Clay error: " + str(e))
    print(f"\n{('SELF-CHECK CLEAN' + (f' ({len(WARNS)} warning(s))' if WARNS else '')) if not FAILS else str(len(FAILS)) + ' problem(s): fix before reporting this phase as done'}")
    if not FAILS:
        state.mark_phase(a.ids, a.phase)
    sys.exit(2 if FAILS else 0)


if __name__ == "__main__":
    main()
