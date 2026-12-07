#!/usr/bin/env python3
"""Map the CRM fields and create the engine's fields in Audiences. Writes ids.json.

Usage:
  python3 scripts/setup_fields.py --ids ids.json --workspace <id> --map-crm                    # read only
  python3 scripts/setup_fields.py --icp icp.json --ids ids.json --workspace <id> --create      # creates missing fields

--map-crm   lists the companies, people and deals fields and records, for each CRM field the engine reads,
            its id (field:<key>) and display name (name:<key>). Prints any it could not find.
--create    creates each engine field from references/templates/fields.json that does not exist yet, named
            '<field_prefix> <name>'. Existing fields with that exact name are reused, so a re-run creates none.
Field creation needs no Clay approval and spends no credits.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from build_workflow import clay, CliError  # noqa: E402
import state  # noqa: E402

TYPE_MAP = {"text": "text", "number": "number", "date": "date", "boolean": "boolean"}


def fields(entity):
    data = clay("audiences", "fields", "list", "--entity-type", entity)
    return data.get("data") or []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--icp", help="needed for --create (field prefix)")
    ap.add_argument("--ids", required=True)
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--map-crm", action="store_true")
    ap.add_argument("--create", action="store_true")
    a = ap.parse_args()
    icp = json.load(open(a.icp)) if a.icp else {}
    if a.create and not icp:
        print("--create needs --icp (for the field prefix).")
        sys.exit(1)
    spec = json.load(open(os.path.join(ROOT, "references", "templates", "fields.json")))
    ids = json.load(open(a.ids)) if os.path.exists(a.ids) else {}

    try:
        ws = str(((clay("workspaces", "current") or {}).get("workspace") or {}).get("id") or "")
        if ws != str(a.workspace):
            print(f"WRONG WORKSPACE: current is {ws}, expected {a.workspace}. Nothing was changed.")
            sys.exit(4)

        if a.map_crm:
            missing = []
            for entity, wanted in spec["crm_fields"].items():
                if entity.startswith("_"):
                    continue
                have = fields(entity)
                by_name = {}
                for f in have:
                    by_name.setdefault(str(f.get("name", "")).strip().lower(), f)
                for key, candidates in wanted.items():
                    hit = next((by_name[c.lower()] for c in candidates if c.lower() in by_name), None)
                    if hit:
                        ids["field:" + key] = hit["id"]
                        ids["name:" + key] = hit["name"]
                        print(f"  {entity:9} {key:28} -> {hit['name']} ({hit['id']}, {hit.get('dataType')})")
                    elif key == "Sync status":
                        ids["name:" + key] = "Sync status"  # Clay system field: in trigger payloads, not in fields list
                        print(f"  {entity:9} {key:28} -> Sync status (system field)")
                    else:
                        missing.append(f"{entity}: {key} (looked for {', '.join(candidates)})")
            if missing:
                print("NOT FOUND (map these by hand in ids.json, or add them to your CRM's import in Audiences):")
                for m in missing:
                    print("  " + m)

        if a.create:
            st = state.bind(a.ids, a.workspace, icp)
            prefix = icp.get("field_prefix") or icp["prefix"].replace("·", "").strip()
            made = reused = 0
            foreign = []
            for entity in ("companies", "people"):
                have = {str(f.get("name")): f for f in fields(entity)}
                for f in spec[entity]:
                    full = f"{prefix} {f['name']}"
                    if full in have and not state.owns(st, have[full]["id"]):
                        foreign.append(full)
                        continue
                    if full in have:
                        hit = have[full]
                        reused += 1
                    else:
                        hit = clay("audiences", "fields", "create", "--entity-type", entity, "--name", full,
                                   "--data-type", TYPE_MAP[f["type"]])
                        made += 1
                        state.record(a.ids, "field", hit["id"], hit.get("name") or full, entity)
                        if hit.get("name") != full:
                            print(f"  NOTE: Clay named it '{hit.get('name')}' because '{full}' was taken.")
                    ids["field:" + f["name"]] = hit["id"]
                    ids["name:" + f["name"]] = hit.get("name") or full
            print(f"Engine fields: {made} created, {reused} already there (made by this run).")
            if foreign:
                print("STOPPED: these fields already exist but were not created by this run, so they were left alone: "
                      + ", ".join(foreign) + ". Pick another field prefix, or continue the run that made them.")
                json.dump(ids, open(a.ids, "w"), indent=1, sort_keys=True)
                sys.exit(1)
    except CliError as e:
        print("STOPPED: " + str(e))
        json.dump(ids, open(a.ids, "w"), indent=1, sort_keys=True)
        sys.exit(1)

    json.dump(ids, open(a.ids, "w"), indent=1, sort_keys=True)
    print("Saved " + a.ids)


if __name__ == "__main__":
    main()
