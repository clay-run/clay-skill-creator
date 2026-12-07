#!/usr/bin/env python3
"""Build or update one Clay workflow from a template, through the Clay CLI. Draft only.

Usage:
  python3 scripts/build_workflow.py references/templates/workflows/<name>.json --icp icp.json --ids ids.json \
      --workspace <expected workspace id> [--set PLAY=lost_proposal] [--dry-run]

What it does, in order:
  1. Checks `clay workspaces current` equals --workspace. Stops if not.
  2. Keeps the CRM head for icp.json's "crm" (hubspot, salesforce or other) when the template has "heads", then
     renders it (render.py): {{icp:...}}, {{field:...}}, {{seg:...}}, {{name:...}}, {{app:...}}.
  3. Finds the workflow by its exact name. Creates it only if missing (so a re-run never duplicates it).
  4. Creates each trigger that is not there yet (matched by segment id), and each node that is not there yet
     (matched by name). Nodes that exist are updated in place. {{node:Name}} resolves to the node's real id.
  5. Code nodes get their code from references/templates/code/<file>, rendered. Agent nodes become Account Agents,
     then get their output schema and prompt in two separate updates (Clay needs that order).
  6. Runs `clay workflows graph validate` and prints the result. Writes the name -> id map to
     <ids dir>/<workflow name>.nodes.json.

It never runs, tests, publishes, backfills, deletes or approves anything. Those need a person's yes.
Exit codes: 0 valid graph, 1 a CLI call failed (the message is printed), 3 graph invalid, 4 wrong workspace.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from render import render, leftovers, crm_of  # noqa: E402
import state  # noqa: E402

CLAY = os.environ.get("CLAY_BIN") or "clay"
NODE_REF = re.compile(r"\{\{\s*node:([^{}]+?)\s*\}\}")
DRY = False
PLAY_LABELS = {"lost_proposal": "Lost proposal", "stalled_deal": "Stalled deal", "champion_moved": "Champion moved",
               "engaged": "Engaged, no deal", "new_head": "New sales leader", "pre_hire": "Pre-hire"}


class CliError(Exception):
    pass


def select_head(raw, icp):
    """A template with "heads" (one per CRM) keeps only the head for icp.json's crm, in front of the shared nodes."""
    tmpl = json.loads(raw)
    heads = tmpl.pop("heads", None)
    if heads is None:
        return raw
    crm = crm_of(icp)
    if crm not in heads:
        raise SystemExit(f"This template has no part for the CRM '{crm}'.")
    tmpl["nodes"] = heads[crm] + tmpl["nodes"]
    return json.dumps(tmpl, ensure_ascii=False)


def salesforce_connections(pkg):
    """The Salesforce connections Clay offers on its Salesforce actions, as (id, name). The action catalog is where
    they show; `clay app-accounts list` needs a type filter whose Salesforce value is not documented."""
    found = []

    def scan(o):
        if isinstance(o, dict):
            if (o.get("packageId") or o.get("package_id")) == pkg:
                for acc in o.get("availableAppAccounts") or []:
                    if isinstance(acc, dict) and acc.get("id") and acc["id"] not in [f[0] for f in found]:
                        found.append((acc["id"], acc.get("name") or ""))
            for v in o.values():
                scan(v)
        elif isinstance(o, list):
            for v in o:
                scan(v)
    scan(clay("workflows", "actions", "list"))
    return found


def clay(*args, payload=None):
    """Run one clay command. Errors print JSON on stderr, so both streams are read."""
    cmd = [CLAY] + list(args)
    path = None
    if payload is not None:
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w") as f:
            json.dump(payload, f)
        cmd += ["--input", path]
    if DRY and args[0] not in ("workspaces",) and args[-1] not in ("list",) and "get" not in args:
        print("DRY", " ".join(cmd[1:]), json.dumps(payload)[:300] if payload is not None else "")
        if path:
            os.unlink(path)
        return {"id": "DRY_" + str(abs(hash(json.dumps(payload or args))))[:8], "nodeId": "wfn_DRY" + str(abs(hash(json.dumps(payload or args))))[:6],
                "resourceId": "trg_DRY", "workflowNodeId": "wfn_DRYT" + str(abs(hash(json.dumps(payload or args))))[:6], "valid": True}
    r = subprocess.run(cmd, capture_output=True, text=True)
    if path:
        os.unlink(path)
    out = (r.stdout or "").strip()
    err = (r.stderr or "").strip()
    data = None
    for text in (out, err):
        if text:
            try:
                data = json.loads(text)
                break
            except ValueError:
                continue
    if r.returncode != 0 or (isinstance(data, dict) and "error" in data and data.get("error")):
        e = (data or {}).get("error") if isinstance(data, dict) else None
        msg = (e or {}).get("message") if isinstance(e, dict) else (err or out)
        code = (e or {}).get("code") if isinstance(e, dict) else "cli_error"
        raise CliError(f"{' '.join(args[:3])}: {code}: {msg}")
    return data if data is not None else {}


def resolve_nodes(obj, ids):
    text = json.dumps(obj)

    def sub(m):
        name = m.group(1).strip()
        if name not in ids:
            raise SystemExit(f"Template refers to node '{name}' before it exists. Check the node order.")
        return ids[name]

    return json.loads(NODE_REF.sub(sub, text))


def _direct(x, refs):
    """True when x itself points at a removed node (an edge, an input binding, a coalesce candidate)."""
    if isinstance(x, dict):
        if x.get("sourceNodeId") in refs or x.get("sourceNode") in refs:
            return True
        if "sourceBindings" in x and not x["sourceBindings"]:
            return True  # every binding of this candidate pointed at a removed node
    return False


def _drop(obj, refs):
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if _direct(v, refs):
                continue
            v2 = _drop(v, refs)
            if _direct(v2, refs):
                continue
            out[k] = v2
        return out
    if isinstance(obj, list):
        out = []
        for v in obj:
            if _direct(v, refs):
                continue
            v2 = _drop(v, refs)
            if not _direct(v2, refs):
                out.append(v2)
        return out
    return obj


def prune_optional(spec):
    """Leave out optional triggers whose segment the user did not build, and everything wired to them."""
    skipped = [t["name"] for t in spec.get("triggers", []) if t.get("optional") and leftovers(json.dumps(t["spec"]))]
    if not skipped:
        return spec, []
    spec = dict(spec)
    spec["triggers"] = [t for t in spec["triggers"] if t["name"] not in skipped]
    nodes = []
    gone = {}
    for n in spec.get("nodes", []):
        n = _drop(n, {"{{node:%s}}" % x for x in skipped})
        cfg = n.get("mergeInputMappingConfig")
        if cfg is not None:
            for k in list(cfg):
                if not (cfg[k].get("candidates") or []):
                    del cfg[k]
            props = n.get("inputSchema", {}).get("properties", {})
            removed = [k for k in props if k not in cfg]
            for k in removed:
                del props[k]
            gone[n["name"]] = removed
        nodes.append(n)
    for n in nodes:
        props = (n.get("inputSchema") or {}).get("properties") or {}
        for k in list(props):
            src = str(props[k].get("sourceNodeId", ""))
            for mname, keys in gone.items():
                if src == "{{node:%s}}" % mname and props[k].get("sourcePath") in ["$." + x for x in keys]:
                    del props[k]
    spec["nodes"] = nodes
    return spec, skipped


def list_all_pages(*args):
    """Every row of a cursor-paginated clay list command (audiences list pages at 50, sequences list too)."""
    out, cursor = [], None
    for _ in range(200):
        data = clay(*(list(args) + (["--cursor", cursor] if cursor else [])))
        out += data.get("data") or []
        cursor = data.get("cursor")
        if not cursor:
            break
    return out


def list_all_workflows():
    """Every workflow in the workspace, paging with the cursor (no 100 cap)."""
    out, cursor = [], None
    for _ in range(100):
        args = ["workflows", "list", "--limit", "200"] + (["--cursor", cursor] if cursor else [])
        data = clay(*args)
        out += data.get("data") or []
        cursor = data.get("cursor")
        if not cursor:
            break
    return out


def graph(wf):
    g = clay("workflows", "graph", "get", wf)
    s = g.get("summary") or g
    return s.get("nodes") or [], s.get("edges") or []


def main():
    global DRY
    ap = argparse.ArgumentParser()
    ap.add_argument("template")
    ap.add_argument("--icp", required=True)
    ap.add_argument("--ids", required=True)
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    DRY = a.dry_run

    icp = json.load(open(a.icp))
    values = json.load(open(a.ids))
    for kv in a.set:
        k, _, v = kv.partition("=")
        values[k] = v

    # 1. Workspace guard.
    if not DRY:
        ws = str(((clay("workspaces", "current") or {}).get("workspace") or {}).get("id") or "")
        if ws != str(a.workspace):
            print(f"WRONG WORKSPACE: current is {ws}, expected {a.workspace}. Nothing was changed.")
            sys.exit(4)

    # 2. Render.
    raw = select_head(open(a.template).read(), icp)
    values.setdefault("AUDIENCES_PKG", "b1ab3d5d-b0db-4b30-9251-3f32d8b103c1")
    values.setdefault("HUBSPOT_PKG", "a2584689-b965-4a25-847d-17b7abcddca3")
    values.setdefault("SALESFORCE_PKG", "d0c0a70d-7c1e-40de-b214-9d8d82672770")
    values.setdefault("SLACK_PKG", "ad402586-6ea0-418c-8f42-3eae964728e9")
    if "PLAY" in values and "PLAY_LABEL" not in values:
        values["PLAY_LABEL"] = PLAY_LABELS.get(values["PLAY"], values["PLAY"])
    for app in ("hubspot", "salesforce", "slack"):
        if "{{app:" + app + "}}" in raw and "app:" + app not in values and not DRY:
            if app == "salesforce":
                accts = [{"id": i, "name": n} for i, n in salesforce_connections(values["SALESFORCE_PKG"])]
                where = "the list above (from `clay workflows actions list`, the Salesforce actions' availableAppAccounts)"
            else:
                accts = clay("app-accounts", "list", "--filter", "type=" + app).get("data") or []
                where = f"`clay app-accounts list --filter type={app}`"
            if len(accts) == 1:
                values["app:" + app] = accts[0]["id"]
                print(f"Using the only {app} connection: {accts[0].get('name')} ({accts[0]['id']})")
            elif not accts:
                print(f"No {app} connection found. Connect it in Clay (Settings, Connections); the CLI cannot create "
                      f"connections. If it is connected, add \"app:{app}\": \"<id>\" to ids.json.")
                sys.exit(1)
            else:
                print("\n".join(f"  {x['id']}  {x.get('name') or ''}" for x in accts))
                print(f"{len(accts)} {app} connections found. Pick one from {where} "
                      f"and add \"app:{app}\": \"<id>\" to ids.json.")
                sys.exit(1)
    spec = json.loads(render(raw, icp, values, json_mode=True))
    spec, skipped = prune_optional(spec)
    if skipped:
        print("Left out (segment not built): " + ", ".join(skipped))
    left = [x for x in leftovers(json.dumps(spec)) if not x.startswith("{{node:")]
    if left:
        print("Unfilled placeholders (add them to ids.json): " + ", ".join(left))
        sys.exit(1)
    name = spec["name"]
    if not name.startswith(icp["prefix"]):
        print(f"Workflow name '{name}' does not start with the prefix '{icp['prefix']}'. Refusing.")
        sys.exit(1)

    st = state.load(a.ids) if DRY else state.bind(a.ids, a.workspace, icp)
    try:
        # 3. Find or create the workflow.
        wf = None
        if not DRY:
            for w in list_all_workflows():
                if w.get("name") == name:
                    wf = w.get("id")
                    break
        created = False
        if wf and not DRY and not state.owns(st, wf):
            print(f"STOPPED: a workflow named '{name}' exists but was not created by this run, so it was left alone. "
                  "Pick another prefix, or continue the run that made it.")
            sys.exit(1)
        if not wf:
            wf = clay("workflows", "create", "--name", name)["id"]
            created = True
            if not DRY:
                state.record(a.ids, "workflow", wf, name)
        print(("Created" if created else "Found") + f" workflow {name}: {wf}")

        node_ids = {}
        existing_by_name = {}
        trigger_segments = {}
        if not created and not DRY:
            nodes, _ = graph(wf)
            for n in nodes:
                existing_by_name.setdefault(n.get("name"), n.get("id"))
            trig = clay("workflows", "triggers", "list", "--workflow-id", wf)
            for t in trig.get("data") or []:
                seg = (t.get("settings") or {}).get("segmentId")
                if seg and t.get("id"):
                    got = clay("workflows", "triggers", "get", t["id"])
                    trigger_segments[seg] = got.get("workflowNodeId") or got.get("nodeId")

        # 4a. Triggers.
        for t in spec.get("triggers", []):
            tname, tspec = t["name"], t["spec"]
            seg = tspec.get("segmentId")
            if seg and seg in trigger_segments and trigger_segments[seg]:
                node_ids[tname] = trigger_segments[seg]
                print(f"  trigger '{tname}' exists: {node_ids[tname]}")
                continue
            if tname in existing_by_name:
                node_ids[tname] = existing_by_name[tname]
                print(f"  trigger '{tname}' exists: {node_ids[tname]}")
                continue
            res = clay("workflows", "triggers", "create", wf, payload=tspec)
            nid = res.get("workflowNodeId")
            if not nid and not DRY:
                got = clay("workflows", "triggers", "get", res["resourceId"])
                nid = got.get("workflowNodeId") or got.get("nodeId")
            node_ids[tname] = nid
            if nid and not DRY:
                try:
                    clay("workflows", "nodes", "update", wf, nid, payload={"name": tname})
                except CliError as e:
                    print(f"  (could not rename trigger node: {e})")
            print(f"  trigger '{tname}' created: {nid}")

        # 4b. Nodes, in order.
        for n in spec.get("nodes", []):
            n = dict(n)
            nname = n["name"]
            code_file = n.pop("code_file", None)
            agent = n.pop("agent", None)
            if code_file:
                code = render(open(os.path.join(ROOT, "references", "templates", "code", code_file)).read(), icp, values)
                bad = [x for x in leftovers(code)]
                if bad:
                    raise SystemExit(f"Code {code_file} has unfilled placeholders: {bad}")
                n["code"] = code
            body = resolve_nodes(n, node_ids)
            if nname in existing_by_name:
                nid = existing_by_name[nname]
                upd = {k: v for k, v in body.items() if k not in ("nodeType",)}
                clay("workflows", "nodes", "update", wf, nid, payload=upd)
                print(f"  node '{nname}' updated: {nid}")
            else:
                if agent and agent.get("plain") and not DRY:
                    aname = agent.get("agent_name") or nname
                    for c in clay("claygents", "list", "--search", aname).get("data") or []:
                        if c.get("name") == aname and not state.owns(st, c.get("id")):
                            print(f"STOPPED: an agent named '{aname}' exists but was not created by this run; Clay would "
                                  "link to it. It was left alone. Pick another prefix, or continue the run that made it.")
                            sys.exit(1)
                if agent and agent.get("plain"):
                    # A plain agent sees only its declared inputs (a hard allowlist). Name, prompt and schema go in the
                    # same create call, so Clay makes a regular Claygent, not one with account context.
                    pschema = json.loads(render(open(os.path.join(ROOT, "references", "templates", "agents", agent["schema_file"])).read(), icp, values, json_mode=True))
                    pprompt = render(open(os.path.join(ROOT, "references", "templates", "agents", agent["prompt_file"])).read(), icp, values)
                    plain = dict(body, agentName=agent.get("agent_name") or nname, agentPrompt=pprompt, outputSchema=pschema)
                    nid = clay("workflows", "nodes", "create", wf, payload=plain)["nodeId"]
                elif agent:
                    # Create bare, then make it an Account Agent, then schema, then prompt.
                    bare = {k: body[k] for k in ("nodeType", "name", "incomingEdges") if k in body}
                    nid = clay("workflows", "nodes", "create", wf, payload=bare)["nodeId"]
                    clay("workflows", "nodes", "create-account-agent", wf, nid, "--name", agent.get("agent_name") or nname)
                    rest = {k: v for k, v in body.items() if k not in ("nodeType", "name", "incomingEdges")}
                    if rest:
                        clay("workflows", "nodes", "update", wf, nid, payload=rest)
                else:
                    nid = clay("workflows", "nodes", "create", wf, payload=body)["nodeId"]
                print(f"  node '{nname}' created: {nid}")
                if agent and not DRY:
                    cid = (clay("workflows", "nodes", "get", wf, nid).get("node") or {}).get("agentClaygentId")
                    if cid:
                        state.record(a.ids, "claygent", cid, agent.get("agent_name") or nname)
            node_ids[nname] = nid
            if agent and agent.get("plain") and nname not in existing_by_name:
                pass  # prompt and schema were set at create
            elif agent:
                schema = json.loads(render(open(os.path.join(ROOT, "references", "templates", "agents", agent["schema_file"])).read(), icp, values, json_mode=True))
                prompt = render(open(os.path.join(ROOT, "references", "templates", "agents", agent["prompt_file"])).read(), icp, values)
                bad = leftovers(prompt) + leftovers(json.dumps(schema))
                if bad:
                    raise SystemExit(f"Agent template has unfilled placeholders: {bad}")
                clay("workflows", "nodes", "update", wf, nid, payload={"outputSchema": schema})
                clay("workflows", "nodes", "update", wf, nid, payload={"agentPrompt": prompt})

        # 5. Validate.
        v = clay("workflows", "graph", "validate", wf)
        out_dir = os.path.dirname(os.path.abspath(a.ids))
        safe = re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-")
        if not DRY:
            json.dump({"workflow": wf, "name": name, "nodes": node_ids}, open(os.path.join(out_dir, safe + ".nodes.json"), "w"), indent=1)
            saved = json.load(open(a.ids))
            saved["wf:" + name] = wf
            json.dump(saved, open(a.ids, "w"), indent=1, sort_keys=True)
        print(json.dumps({"workflow": wf, "valid": v.get("valid"), "errors": v.get("errors"), "warnings": v.get("warnings")}, indent=1))
        sys.exit(0 if v.get("valid") else 3)
    except CliError as e:
        print("STOPPED: " + str(e))
        print("Nothing was run or published. See references/troubleshooting.md for this error.")
        sys.exit(1)


if __name__ == "__main__":
    main()
