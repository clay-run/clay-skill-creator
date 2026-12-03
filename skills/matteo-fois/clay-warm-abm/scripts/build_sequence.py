#!/usr/bin/env python3
"""Create or fill one play's Sequencer sequence as a DRAFT. It never launches, and the CLI cannot launch.

Usage:
  python3 scripts/build_sequence.py --play lost_proposal --icp icp.json --ids ids.json --workspace <id>

1. Workspace guard.
2. Finds the sequence '<prefix> P2 · <play label>' by name, or creates it (blank, no audience).
3. If its first variant has no steps yet, adds email 1 (new thread, day 0) and email 2 (reply, day 3) from
   references/templates/sequences/steps.json. Steps that are already there are left alone.
4. Sets the lead list to the people segment 'Sequence <play label>' while the sequence is a draft.
Prints the sequence url and status. Sending needs a mailbox and a launch, both done by a person in Clay.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from build_workflow import clay, CliError, PLAY_LABELS, list_all_pages  # noqa: E402
from render import render, leftovers  # noqa: E402
import state  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--play", required=True)
    ap.add_argument("--icp", required=True)
    ap.add_argument("--ids", required=True)
    ap.add_argument("--workspace", required=True)
    a = ap.parse_args()
    icp = json.load(open(a.icp))
    ids = json.load(open(a.ids))
    name = f"{icp['prefix']} P2 · {PLAY_LABELS.get(a.play, a.play)}"
    seg = ids.get("seg:Sequence " + a.play)
    if not seg:
        print(f"ids.json has no seg:Sequence {a.play}. Run build_segments.py --group campaigns --apply first.")
        sys.exit(1)
    try:
        ws = str(((clay("workspaces", "current") or {}).get("workspace") or {}).get("id") or "")
        if ws != str(a.workspace):
            print(f"WRONG WORKSPACE: current is {ws}, expected {a.workspace}. Nothing was changed.")
            sys.exit(4)
        st = state.bind(a.ids, a.workspace, icp)
        found = None
        for s in list_all_pages("sequences", "list"):
            if s.get("name") == name:
                found = s.get("id")
                break
        if found and not state.owns(st, found):
            print(f"STOPPED: a sequence named '{name}' exists but was not created by this run, so it was left alone.")
            sys.exit(1)
        sid = found or clay("sequences", "create", "--name", name)["id"]
        if not found:
            state.record(a.ids, "sequence", sid, name)
        print(("Found" if found else "Created") + f" sequence {name}: {sid}")
        seq = clay("sequences", "get", sid)
        if seq.get("status") not in (None, "draft", "DRAFT"):
            print(f"Sequence status is {seq.get('status')}: it is not a draft, so nothing else is changed.")
            sys.exit(0)
        variant = (seq.get("variants") or [{}])[0]
        if not variant.get("sequence"):
            vals = dict(ids, VARIANT=variant["id"])
            ops = json.loads(render(open(os.path.join(ROOT, "references", "templates", "sequences", "steps.json")).read(), icp, vals, json_mode=True))
            ops.pop("_about", None)
            left = leftovers(json.dumps(ops))
            if left:
                print("Unfilled placeholders: " + ", ".join(left))
                sys.exit(1)
            clay("sequences", "steps", "edit", sid, payload=ops)
            print("  added email 1 (day 0) and email 2 (reply, day 3)")
        else:
            print(f"  steps already there ({len(variant['sequence'])}), left alone")
        base = ((seq.get("audience") or {}).get("baseSegment") or {}).get("id")
        if base != seg:
            clay("sequences", "update", sid, payload={"leadBaseSegmentId": seg})
            print("  lead list set to the play's people segment")
        seq = clay("sequences", "get", sid)
        ids["sequence:" + a.play] = sid
        json.dump(ids, open(a.ids, "w"), indent=1, sort_keys=True)
        print(json.dumps({"sequence": sid, "status": seq.get("status"), "url": seq.get("url"),
                          "steps": len(((seq.get("variants") or [{}])[0]).get("sequence") or [])}, indent=1))
    except CliError as e:
        print("STOPPED: " + str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
