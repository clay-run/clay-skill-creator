#!/usr/bin/env python3
"""Build a Clay workflow from a blueprint (see export_blueprint.py) through the Clay CLI.

  python3 build_workflow.py <blueprint.json> --plan
  python3 build_workflow.py <blueprint.json> --check
  python3 build_workflow.py <blueprint.json> (--segment-id <audseg_...> | --signal-id <sig_...>)
        [--budget-id <id>] [--entity-type ACCOUNT|CONTACT] [--name "My play"]

--plan   checks the blueprint offline and prints what would be created. Touches nothing.
--check  does the --plan checks, then reads (never writes) the workspace and reports which
         Audiences fields, managed functions and AI connections exist or are missing.

Placeholders resolved at build time:
  @<key>                        another node in the blueprint
  {{field:<entity>:<Name>}}     an Audiences field. Fields the workflow WRITES (save nodes) are
                                created as text when missing. Fields it only READS (lookups,
                                filters) must already exist, or the build stops.
  {{function:<Name>}}           a Clay managed function, matched by name in this workspace
  {{auth:<type>}}               the workspace's AI connection of that type (Clay-managed first)

Steps: check the blueprint -> resolve placeholders -> create the workflow -> create the trigger
(segment or signal; this creates the trigger node) -> create the remaining nodes in blueprint
order -> auto-layout and validate. Nothing runs: test runs are a separate, approved step.
"""
import argparse
import json
import re
import subprocess
import sys

REF = re.compile(r"^@([a-z0-9_]+)$")
FIELD = re.compile(r"\{\{field:(people|companies):([^}]+)\}\}")
FUNC = re.compile(r"^\{\{function:([^}]+)\}\}$")
AUTH = re.compile(r"^\{\{auth:([a-z0-9-]+)\}\}$")
PROMPT_VAR = re.compile(r"\{\{\s*([A-Za-z0-9_]+)\s*\}\}")
CODE_GET = re.compile(r"""\.get\(\s*["']([^"']+)["']""")
WRITE_KEYS = ("recordFields",)  # inputMappingConfig keys whose fields the workflow writes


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


def offline_checks(nodes):
    """Return (errors, written_fields, read_fields, code_reads). Exits on nothing; caller decides."""
    errors = []
    keys = {n["key"] for n in nodes}
    triggers = [n for n in nodes if n["nodeType"] == "trigger"]
    if len(triggers) != 1:
        errors.append(f"blueprint needs exactly one trigger node, found {len(triggers)}")

    # 1. every @ref points at a node still in the blueprint
    dangling = set()
    walk(nodes, lambda s: (dangling.add(s) if REF.match(s) and REF.match(s)[1] not in keys else None) or s)
    for d in sorted(dangling):
        errors.append(f"{d} points at a node that is not in the blueprint. Remove or repoint the inputs and edges that use it.")

    # 2. every {{variable}} in an agent prompt is bound to an input
    for n in nodes:
        if n["nodeType"] != "agent":
            continue
        bound = set((n.get("inputSchema") or {}).get("properties", {}))
        for v in sorted(set(PROMPT_VAR.findall(n.get("agentPrompt", ""))) - bound):
            errors.append(f"{n['key']}: prompt uses {{{{{v}}}}} but no input is named {v}. "
                          "Add the input, or remove the variable and every instruction that relies on it.")

    # 3. fields the workflow writes (created if missing) vs reads (must exist)
    written, read = set(), set()
    for n in nodes:
        for t in n.get("tools") or []:
            for k, v in (t.get("inputMappingConfig") or {}).items():
                target = written if k.split("|")[0] in WRITE_KEYS else read
                target.update(FIELD.findall(json.dumps([k, v], ensure_ascii=False)))
    read -= written

    # 4. Audiences field names that code nodes read off the trigger and contact records
    outputs = set()
    for n in nodes:
        os_ = n.get("outputSchema") or {}
        outputs.update((os_.get("properties") or os_).keys())
    code_reads = {}
    for n in nodes:
        if n["nodeType"] == "code":
            names = {m for m in CODE_GET.findall(n.get("code", "")) if (" " in m or m[:1].isupper()) and m not in outputs}
            if names:
                code_reads[n["key"]] = sorted(names)
    return errors, written, read, code_reads


def list_all(*args):
    items, cursor = [], None
    while True:
        page = clay(*args, "--limit", "100", *(["--cursor", cursor] if cursor else []))
        items += page.get("data", [])
        cursor = page.get("cursor")
        if not cursor:
            return items


def workspace_lookups():
    fields = {}
    for ent in ("people", "companies"):
        fields[ent] = {f["name"]: f["id"] for f in clay("audiences", "fields", "list", "--entity-type", ent, "--include-system")["data"]}
    functions = {f["name"]: f["id"] for f in list_all("functions", "list", "--filter", "source=managed")}
    return fields, functions


def auth_account(kind, cache={}):
    if kind not in cache:
        rows = clay("app-accounts", "list", "--filter", f"type={kind}").get("data", [])
        rows.sort(key=lambda r: not r.get("isClayManaged"))
        cache[kind] = rows[0]["id"] if rows else None
    return cache[kind]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("blueprint")
    ap.add_argument("--budget-id")
    ap.add_argument("--segment-id")
    ap.add_argument("--signal-id")
    ap.add_argument("--entity-type", default="ACCOUNT", choices=["ACCOUNT", "CONTACT"])
    ap.add_argument("--name")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    bp = json.load(open(a.blueprint))
    nodes = bp["nodes"]
    errors, written, read, code_reads = offline_checks(nodes)
    funcs = sorted({FUNC.match(t.get("tableId", ""))[1] for n in nodes for t in n.get("tools") or []
                    if FUNC.match(t.get("tableId", ""))})
    auths = sorted({AUTH.match(n.get("authAccountId", ""))[1] for n in nodes if AUTH.match(n.get("authAccountId", ""))})

    print(f"{len(nodes)} nodes, {len(written)} fields written, {len(read)} fields read, {len(funcs)} managed functions")
    if a.plan or a.check:
        for n in nodes:
            parents = [e.get("sourceNode", "")[1:] for e in n.get("incomingEdges") or []]
            print(f"  {n['nodeType']:<11} {n['key']:<42} <- {', '.join(parents) or '(start)'}")
        for ent, name in sorted(read):
            print(f"  reads field   {ent}: {name}   (must exist)")
        for ent, name in sorted(written):
            print(f"  writes field  {ent}: {name}")
        for k, names in code_reads.items():
            print(f"  code {k} reads {len(names)} record fields: {', '.join(names)}")
        print("  A field name the code reads that the workspace lacks becomes 'Not on file': rename it in the code or drop the signal.")
    if a.check:
        fields, functions = workspace_lookups()
        have_any = set(fields["people"]) | set(fields["companies"])
        for ent, name in sorted(read):
            if name not in fields[ent]:
                errors.append(f"field {ent}: {name} is read (lookup or filter) but does not exist. Point it at your own field.")
        new = [f"{e}: {n}" for e, n in sorted(written) if n not in fields[e]]
        print(f"  {len(written) - len(new)} written fields exist, {len(new)} would be created: {', '.join(new) or 'none'}")
        for k, names in code_reads.items():
            missing = [x for x in names if x not in have_any]
            print(f"  code {k}: {len(names) - len(missing)} of {len(names)} record fields found. Missing: {', '.join(missing) or 'none'}")
        for f in funcs:
            if f not in functions:
                errors.append(f"managed function '{f}' is not in this workspace (clay functions list --filter source=managed)")
        for kind in auths:
            if not auth_account(kind):
                errors.append(f"no {kind} AI connection (clay app-accounts list --filter type={kind})")
    if errors:
        print("\nPROBLEMS:")
        for e in errors:
            print("  - " + e)
        sys.exit(1)
    if a.plan or a.check:
        print("\nno problems found" + ("" if a.check else " offline (run --check to compare with the workspace)"))
        return

    if bool(a.segment_id) == bool(a.signal_id):
        sys.exit("pass exactly one of --segment-id (clay audiences list) or --signal-id (clay signals list)")

    # resolve placeholders against this workspace
    fields, functions = workspace_lookups()
    for ent, name in sorted(read):
        if name not in fields[ent]:
            sys.exit(f"field {ent}: {name} is read by the workflow but does not exist. Run --check and fix the blueprint.")
    for ent, name in sorted(written):
        if name not in fields[ent]:
            made = clay("audiences", "fields", "create", "--entity-type", ent, "--name", name)
            fields[ent][name] = made.get("id") or made.get("data", {}).get("id")
            print(f"  created field {ent}: {name}")
    for f in funcs:
        if f not in functions:
            sys.exit(f"managed function '{f}' is not in this workspace")

    def rewrite(s):
        m = REF.match(s)
        if m:
            return new_id[m[1]]
        m = FUNC.match(s)
        if m:
            return functions[m[1]]
        m = AUTH.match(s)
        if m:
            acct = auth_account(m[1])
            if not acct:
                sys.exit(f"no {m[1]} AI connection in this workspace")
            return acct
        return FIELD.sub(lambda f: fields[f[1]][f[2]], s)

    # workflow + trigger (the trigger call creates the trigger node)
    # --budget-id only when the workspace has budgets (clay budgets list); otherwise omit it.
    wf = clay("workflows", "create", "--name", a.name or bp["name"], *(["--budget-id", a.budget_id] if a.budget_id else []))
    wf_id = wf.get("id") or wf.get("workflowId")
    print(f"workflow {wf_id}")
    trigger = [n for n in nodes if n["nodeType"] == "trigger"][0]
    spec = ({"triggerType": "audience_segment", "segmentId": a.segment_id} if a.segment_id
            else {"triggerType": "audience_signal", "signalId": a.signal_id})
    trig = clay("workflows", "triggers", "create", wf_id, payload={**spec, "entityType": a.entity_type, "createTriggerNode": True})
    new_id = {trigger["key"]: trig.get("workflowNodeId")}
    if not new_id[trigger["key"]]:
        sys.exit(f"trigger created but no trigger node id returned: {json.dumps(trig)[:400]}")
    clay("workflows", "nodes", "update", wf_id, new_id[trigger["key"]],
         payload={k: trigger[k] for k in ("name", "description") if trigger.get(k)}, soft=True)

    # remaining nodes, in order (the blueprint is already topologically sorted)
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
    json.dump({"workflowId": wf_id, "nodes": new_id,
               "fields": {f"{e}:{n}": fields[e][n] for e, n in sorted(written | read)}},
              open(a.blueprint.replace(".json", ".built.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
