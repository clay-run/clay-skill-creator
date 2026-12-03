#!/usr/bin/env python3
"""The run's state file: what this skill created, so re-runs update, an interrupted run resumes, and undo deletes
only what this skill made.

Location: clay-warm-abm.state.json next to ids.json (by default ./abm/clay-warm-abm.state.json).
Shape:
  {"version": 1, "workspace": "<id>", "prefix": "ABM ·", "field_prefix": "ABM",
   "answers_sha": "<sha of icp.json>", "phases_done": ["0", "1"],
   "objects": [{"kind": "field|segment|workflow|sequence", "id": "...", "name": "...", "entity": "...", "created_at": "..."}],
   "pending_approvals": [{"id": "aar_...", "action": "...", "target": "...", "requested_at": "..."}]}
Never holds secrets.

CLI:
  python3 scripts/state.py show  --ids abm/ids.json
  python3 scripts/state.py phase --ids abm/ids.json --done 2
"""
import argparse
import hashlib
import json
import os
from datetime import datetime, timezone

NAME = "clay-warm-abm.state.json"


def path_for(ids_path):
    return os.path.join(os.path.dirname(os.path.abspath(ids_path)), NAME)


def load(ids_path):
    p = path_for(ids_path)
    if os.path.exists(p):
        return json.load(open(p))
    return {"version": 1, "workspace": "", "prefix": "", "field_prefix": "", "answers_sha": "", "phases_done": [],
            "objects": [], "pending_approvals": []}


def save(ids_path, st):
    p = path_for(ids_path)
    tmp = p + ".tmp"
    json.dump(st, open(tmp, "w"), indent=1, ensure_ascii=False)
    os.replace(tmp, p)


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def bind(ids_path, workspace, icp):
    """Attach the run to one workspace and prefix. Refuses to mix runs."""
    st = load(ids_path)
    prefix = icp.get("prefix", "")
    fprefix = icp.get("field_prefix") or prefix.replace("·", "").strip()
    if st["workspace"] and str(st["workspace"]) != str(workspace):
        raise SystemExit(f"This run's state belongs to workspace {st['workspace']}, not {workspace}. "
                         "Use a different working folder for another workspace.")
    if st["prefix"] and prefix and st["prefix"] != prefix:
        raise SystemExit(f"This run's state uses the prefix '{st['prefix']}', not '{prefix}'. "
                         "Keep the prefix, or start a new working folder.")
    st["workspace"] = str(workspace)
    st["prefix"] = prefix or st["prefix"]
    st["field_prefix"] = fprefix or st["field_prefix"]
    if icp:
        st["answers_sha"] = hashlib.sha256(json.dumps(icp, sort_keys=True).encode()).hexdigest()[:16]
    save(ids_path, st)
    return st


def owns(st, obj_id):
    return any(o["id"] == obj_id for o in st["objects"])


def record(ids_path, kind, obj_id, name, entity=""):
    st = load(ids_path)
    if not owns(st, obj_id):
        st["objects"].append({"kind": kind, "id": obj_id, "name": name, "entity": entity, "created_at": now()})
        save(ids_path, st)


def forget(ids_path, obj_id):
    st = load(ids_path)
    st["objects"] = [o for o in st["objects"] if o["id"] != obj_id]
    save(ids_path, st)


def mark_phase(ids_path, phase):
    st = load(ids_path)
    if str(phase) not in st["phases_done"]:
        st["phases_done"].append(str(phase))
    save(ids_path, st)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["show", "phase"])
    ap.add_argument("--ids", required=True)
    ap.add_argument("--done")
    a = ap.parse_args()
    if a.cmd == "phase":
        mark_phase(a.ids, a.done)
    st = load(a.ids)
    kinds = {}
    for o in st["objects"]:
        kinds[o["kind"]] = kinds.get(o["kind"], 0) + 1
    print(json.dumps({"workspace": st["workspace"], "prefix": st["prefix"], "phases_done": st["phases_done"],
                      "objects": kinds, "pending_approvals": len(st["pending_approvals"])}, indent=1))


if __name__ == "__main__":
    main()
