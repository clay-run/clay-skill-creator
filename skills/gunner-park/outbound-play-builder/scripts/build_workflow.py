#!/usr/bin/env python3
"""Build a Clay workflow from a blueprint (see export_blueprint.py) through the Clay CLI.

  python3 build_workflow.py <blueprint.json> --segment-id <audseg_...> [--budget-id <id>]
        [--entity-type ACCOUNT] [--name "My play"] [--plan]

--plan checks the blueprint and prints what would be created, without touching Clay.

Steps: check every @ref resolves -> resolve each {{field:entity:Name}} to a field id
(creating missing fields as text) -> create the workflow -> create the audience_segment
trigger (which creates the trigger node) -> create the remaining nodes in blueprint order,
rewriting @refs to the new node ids -> validate and auto-layout the graph.
Nothing runs: test runs are a separate, approved step (references/build.md).
"""
import argparse
import json
import re
import subprocess
import sys

REF = re.compile(r"^@([a-z0-9_]+)$")
FIELD = re.compile(r"\{\{field:(people|companies):([^}]+)\}\}")
FUNC = re.compile(r"\{\{function:([^}]+)\}\}")  # a Clay-managed function, resolved by name per workspace


def clay(*args, payload=None, soft=False):
    cmd = ["clay", *args]
    if payload is not None:
        cmd += ["--input", json.dumps(payload)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    out = {}
    for stream in (res.stdout, res.stderr):  # the CLI prints errors on stderr when piped
        try:
            out = json.loads(stream, strict=False) if stream.strip() else out
        except json.JSONDecodeError:
            continue
        if out:
            break
    if res.returncode != 0 or "error" in out:
        detail = out.get("error") or res.stderr.strip() or res.stdout.strip()
        if soft:
            return {"error": detail}
        sys.exit(f"clay {' '.join(args[:3])} failed: {json.dumps(detail)[:800]}")
    return out


def walk(o, fn):
    if isinstance(o, dict):
        return {walk(k, fn): walk(v, fn) for k, v in o.items()}
    if isinstance(o, list):
        return [walk(x, fn) for x in o]
    return fn(o) if isinstance(o, str) else o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("blueprint")
    ap.add_argument("--budget-id")
    ap.add_argument("--segment-id")
    ap.add_argument("--entity-type", default="ACCOUNT", choices=["ACCOUNT", "CONTACT"])
    ap.add_argument("--name")
    ap.add_argument("--plan", action="store_true")
    a = ap.parse_args()

    bp = json.load(open(a.blueprint))
    nodes = bp["nodes"]
    keys = {n["key"] for n in nodes}
    triggers = [n for n in nodes if n["nodeType"] == "trigger"]
    if len(triggers) != 1:
        sys.exit(f"blueprint needs exactly one trigger node, found {len(triggers)}")

    # 1. every @ref must point at a node that is still in the blueprint
    missing = set()
    walk(nodes, lambda s: (missing.add(s) if REF.match(s) and REF.match(s)[1] not in keys else None) or s)
    if missing:
        sys.exit(f"these references point at nodes not in the blueprint: {sorted(missing)}. "
                 "Remove or repoint the inputs and edges that use them.")
    blob = json.dumps(nodes, ensure_ascii=False)
    wanted = sorted(set(FIELD.findall(blob)))
    wanted_funcs = sorted(set(FUNC.findall(blob)))

    print(f"{len(nodes)} nodes, {len(wanted)} Audiences fields, {len(wanted_funcs)} managed functions")
    if a.plan:
        for n in nodes:
            parents = [e.get("sourceNode", "")[1:] for e in n.get("incomingEdges") or []]
            print(f"  {n['nodeType']:<11} {n['key']:<42} <- {', '.join(parents) or '(start)'}")
        for ent, name in wanted:
            print(f"  field {ent}: {name}")
        for name in wanted_funcs:
            print(f"  managed function: {name}")
        return
    if not a.segment_id:
        sys.exit("--segment-id is required (clay audiences list)")

    # Resolve each {{function:Name}} to the installer's own Clay-managed function id.
    # These are workspace-scoped ids for Clay-catalog functions (same name, different id per
    # workspace), so they must be looked up here rather than carried in the blueprint.
    func_id = {}
    if wanted_funcs:
        catalog, cursor = {}, None
        while True:
            got = clay("functions", "list", "--limit", "100", "--filter", "source=managed",
                       *(["--cursor", cursor] if cursor else []))
            for f in got.get("data", []):
                catalog.setdefault(f.get("name"), f.get("id"))
            cursor = got.get("cursor")
            if not cursor:
                break
        for name in wanted_funcs:
            if name not in catalog:
                sys.exit(f"this workspace has no Clay-managed function named {name!r}. "
                         "Install it from Clay's function catalog (or edit the blueprint to a function you have), "
                         f"then re-run. Available managed functions: {sorted(catalog)}")
            func_id[name] = catalog[name]
            print(f"  managed function {name!r} -> {func_id[name]}")

    # 2. fields: reuse by name, create the rest
    field_id = {}
    for ent in ("people", "companies"):
        have = {f["name"]: f["id"] for f in clay("audiences", "fields", "list", "--entity-type", ent, "--include-system")["data"]}
        for e, name in wanted:
            if e != ent:
                continue
            if name not in have:
                made = clay("audiences", "fields", "create", "--entity-type", ent, "--name", name)
                have[name] = made.get("id") or made.get("data", {}).get("id")
                print(f"  created field {ent}: {name}")
            field_id[(ent, name)] = have[name]

    # 3. workflow + trigger (the trigger call creates the trigger node)
    # --budget-id only when the workspace has budgets (clay budgets list); otherwise omit it.
    wf = clay("workflows", "create", "--name", a.name or bp["name"], *(["--budget-id", a.budget_id] if a.budget_id else []))
    wf_id = wf.get("id") or wf.get("workflowId")
    print(f"workflow {wf_id}")
    trig = clay("workflows", "triggers", "create", wf_id, payload={
        "triggerType": "audience_segment", "segmentId": a.segment_id, "entityType": a.entity_type,
        "createTriggerNode": True})
    new_id = {triggers[0]["key"]: trig.get("workflowNodeId")}
    if not new_id[triggers[0]["key"]]:
        sys.exit(f"trigger created but no trigger node id returned: {json.dumps(trig)[:400]}")
    clay("workflows", "nodes", "update", wf_id, new_id[triggers[0]["key"]],
         payload={k: triggers[0][k] for k in ("name", "description") if triggers[0].get(k)}, soft=True)

    def rewrite(s):
        m = REF.match(s)
        if m:
            return new_id[m[1]]
        s = FIELD.sub(lambda f: field_id[(f[1], f[2])], s)
        s = FUNC.sub(lambda f: func_id[f[1]], s)
        return s

    # 4. remaining nodes, in order (the blueprint is already topologically sorted)
    for n in nodes:
        if n["nodeType"] == "trigger":
            continue
        spec = walk({k: v for k, v in n.items() if k != "key"}, rewrite)
        if spec.get("nodeType") == "agent":
            # Claygent names are unique per workspace: name each agent after this play, numbered if taken.
            base = spec.get("name", n["key"]).split(" · ")[-1] + " (" + (a.name or bp["name"]) + ")"
            for attempt in range(1, 10):
                spec["agentName"] = base if attempt == 1 else f"{base} {attempt}"
                made = clay("workflows", "nodes", "create", wf_id, payload=spec, soft=True)
                if "already exists" not in json.dumps(made.get("error", "")):
                    break
            if "error" in made:
                sys.exit(f"node {n['key']} failed: {json.dumps(made['error'])[:800]}")
        else:
            made = clay("workflows", "nodes", "create", wf_id, payload=spec)
        new_id[n["key"]] = made.get("nodeId") or made.get("id")
        print(f"  + {n['key']} -> {new_id[n['key']]}")

    check = clay("workflows", "graph", "format", wf_id)
    print("valid:", check.get("valid"), "errors:", check.get("errors"), "warnings:", len(check.get("warnings") or []))
    json.dump({"workflowId": wf_id, "nodes": new_id, "fields": {f"{e}:{n}": i for (e, n), i in field_id.items()}},
              open(a.blueprint.replace(".json", ".built.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
