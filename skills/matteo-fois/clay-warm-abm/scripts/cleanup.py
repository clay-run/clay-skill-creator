#!/usr/bin/env python3
"""Undo: remove only what this skill created, after one yes from the person. Uses the state file.

Usage, in this order (each is a separate command):
  python3 scripts/cleanup.py --ids abm/ids.json --workspace <id> --list      # read only: what would go, what stays
  python3 scripts/cleanup.py --ids abm/ids.json --workspace <id> --request   # asks Clay for every delete (approval requests)
      -> show the person the list and ask ONE question: "Delete these <n> objects? This cannot be undone."
  python3 scripts/cleanup.py --ids abm/ids.json --workspace <id> --approve   # ONLY after their explicit yes
  python3 scripts/cleanup.py --ids abm/ids.json --workspace <id> --verify    # checks nothing created by the run remains
  python3 scripts/cleanup.py --ids abm/ids.json --workspace <id> --deny      # if they say no: withdraws the requests

Rules:
- Deletes only objects recorded in the state file that still exist and still carry the run's prefix.
- Anything with the prefix that is not in the state file is listed as "not created by this skill, left alone".
- Order: workflows first (so nothing can fire), then their agents (Claygents outlive workflows), then segments, then fields (deleting a field also strips it from
  segment filters, so segments go before fields).
- Sequences cannot be deleted from the CLI: the person deletes them in Clay (links printed).
- --approve approves only the request ids that --request saved in the state file, each checked against its target.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_workflow import clay, CliError, CLAY, list_all_workflows, list_all_pages  # noqa: E402
import state  # noqa: E402

ORDER = {"workflow": 0, "claygent": 1, "segment": 2, "field": 3, "sequence": 4}


def live_objects(st):
    """Everything in the workspace carrying the run's prefix, by kind."""
    prefix, fprefix = st["prefix"], st["field_prefix"]
    found = []
    for w in list_all_workflows():
        if str(w.get("name", "")).startswith(prefix):
            found.append({"kind": "workflow", "id": w["id"], "name": w["name"], "entity": ""})
    for entity in ("companies", "people"):
        for s in list_all_pages("audiences", "list", "--entity-type", entity):
            if str(s.get("name", "")).startswith(prefix):
                found.append({"kind": "segment", "id": s["id"], "name": s["name"], "entity": entity})
        for f in clay("audiences", "fields", "list", "--entity-type", entity).get("data") or []:
            if str(f.get("name", "")).startswith(fprefix + " "):
                found.append({"kind": "field", "id": f["id"], "name": f["name"], "entity": entity})
    for c in clay("claygents", "list", "--search", prefix).get("data") or []:
        if str(c.get("name", "")).startswith(prefix):
            found.append({"kind": "claygent", "id": c["id"], "name": c["name"], "entity": ""})
    for s in list_all_pages("sequences", "list"):
        if str(s.get("name", "")).startswith(prefix):
            found.append({"kind": "sequence", "id": s["id"], "name": s["name"], "entity": "", "url": s.get("url")})
    return found


def split(st):
    live = live_objects(st)
    mine = {o["id"] for o in st["objects"]}
    ours = sorted([o for o in live if o["id"] in mine], key=lambda o: (ORDER[o["kind"]], o["name"]))
    left = [o for o in live if o["id"] not in mine]
    gone = [o for o in st["objects"] if o["id"] not in {x["id"] for x in live}]
    return ours, left, gone


def delete_cmd(o):
    if o["kind"] == "workflow":
        return ["workflows", "delete", o["id"]]
    if o["kind"] == "claygent":
        return ["claygents", "delete", o["id"]]
    if o["kind"] == "segment":
        return ["audiences", "archive", o["id"]]
    if o["kind"] == "field":
        return ["audiences", "fields", "delete", o["id"], "--entity-type", o["entity"]]
    return None


def show(ours, left, gone):
    print(f"Created by this run and still there ({len(ours)}):")
    for o in ours:
        print(f"  {o['kind']:9} {o['name']}  {o['id']}")
    if left:
        print(f"\nNot created by this skill, left alone ({len(left)}):")
        for o in left:
            print(f"  {o['kind']:9} {o['name']}  {o['id']}")
    if gone:
        print(f"\nIn the state file but already gone ({len(gone)}): " + ", ".join(o["name"] for o in gone))
    seqs = [o for o in ours if o["kind"] == "sequence"]
    if seqs:
        print("\nSequences: delete these in Clay yourself (the CLI cannot):")
        for o in seqs:
            print(f"  {o['name']}: {o.get('url') or o['id']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", required=True)
    ap.add_argument("--workspace", required=True)
    mode = ap.add_mutually_exclusive_group(required=True)
    for m in ("list", "request", "approve", "verify", "deny"):
        mode.add_argument("--" + m, action="store_true")
    a = ap.parse_args()
    st = state.load(a.ids)
    if not st["prefix"] or not st["field_prefix"]:
        print("No state file with a prefix here, so there is nothing this skill knows it created. Nothing to do.")
        sys.exit(1)
    try:
        ws = str(((clay("workspaces", "current") or {}).get("workspace") or {}).get("id") or "")
        if ws != str(a.workspace) or ws != str(st["workspace"]):
            print(f"WRONG WORKSPACE: current {ws}, asked {a.workspace}, state file {st['workspace']}. Nothing done.")
            sys.exit(4)
        ours, left, gone = split(st)

        if a.list:
            show(ours, left, gone)
            return

        if a.request:
            show(ours, left, gone)
            pending = []
            for o in ours:
                cmd = delete_cmd(o)
                if not cmd:
                    continue
                r = subprocess.run([CLAY] + cmd, capture_output=True, text=True)
                try:
                    err = json.loads(r.stderr or r.stdout or "{}").get("error") or {}
                except ValueError:
                    err = {}
                aid = (err.get("details") or {}).get("actionApprovalRequestId")
                if r.returncode == 0:
                    print(f"  deleted without approval: {o['name']}")
                    state.forget(a.ids, o["id"])
                elif err.get("code") == "approval_required" and aid:
                    pending.append({"id": aid, "kind": o["kind"], "target": o["id"], "name": o["name"], "requested_at": state.now()})
                else:
                    print(f"STOPPED at {o['name']}: {err.get('code')}: {err.get('message')}")
                    break
            st = state.load(a.ids)
            st["pending_approvals"] = pending
            state.save(a.ids, st)
            print(f"\n{len(pending)} delete requests are waiting for approval. Ask the person once: "
                  f"\"Delete these {len(pending)} objects created by this skill? This cannot be undone.\" "
                  "Run --approve only after their explicit yes, or --deny on a no.")
            return

        if a.approve or a.deny:
            pending = st.get("pending_approvals") or []
            if not pending:
                print("No pending requests in the state file. Run --request first.")
                sys.exit(1)
            mine = {o["id"] for o in st["objects"]}
            done, failed = 0, []
            for p in sorted(pending, key=lambda p: ORDER.get(p["kind"], 9)):
                if p["target"] not in mine:
                    failed.append(f"{p['name']}: not in the state file, skipped")
                    continue
                if a.approve:
                    info = clay("approvals", "get", p["id"])
                    if str(p["target"]) not in json.dumps(info.get("input") or info):
                        failed.append(f"{p['name']}: request does not match its target, skipped")
                        continue
                try:
                    clay("approvals", "approve" if a.approve else "deny", p["id"])
                    done += 1
                    if a.approve:
                        state.forget(a.ids, p["target"])
                except CliError as e:
                    failed.append(f"{p['name']}: {e}")
            st = state.load(a.ids)
            st["pending_approvals"] = []
            state.save(a.ids, st)
            print(f"{'Approved' if a.approve else 'Denied'} {done} of {len(pending)}.")
            for f in failed:
                print("  " + f)
            if a.approve:
                print("Now run --verify.")
            return

        if a.verify:
            leftover = [o for o in ours if o["kind"] != "sequence"]
            seqs = [o for o in ours if o["kind"] == "sequence"]
            if leftover:
                print(f"NOT CLEAN: {len(leftover)} objects created by this run are still there:")
                for o in leftover:
                    print(f"  {o['kind']:9} {o['name']}  {o['id']}")
                sys.exit(2)
            print("CLEAN: no workflow, agent, segment or field created by this run remains.")
            if seqs:
                print(f"{len(seqs)} sequence(s) remain for the person to delete in Clay: " + ", ".join(o["name"] for o in seqs))
            if left:
                print(f"{len(left)} object(s) with the prefix were not created by this skill and were left alone.")
    except CliError as e:
        print("STOPPED: " + str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
