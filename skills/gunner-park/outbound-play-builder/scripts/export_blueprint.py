#!/usr/bin/env python3
"""Export a Clay workflow as a portable blueprint.

Reads the workflow graph through the Clay CLI and writes every node in build order,
with workspace-specific ids replaced by placeholders:
  @<key>                           another node in the blueprint
  {{field:<entity>:<Field name>}}  an Audiences field, resolved by name at build time

Usage: python3 export_blueprint.py <workflowId> <out.json> [--name "Play name"]
"""
import json
import re
import subprocess
import sys

DROP = ("toolId", "recentOutputPaths", "outgoingEdges", "agentClaygentId", "agentVersion")
NODE_ONLY = ("id",)  # the node's own id; nested ids such as rule ids must stay


def clay(*args):
    out = subprocess.run(["clay", *args], capture_output=True, text=True, check=True).stdout
    return json.loads(out, strict=False)


def slug(name):
    name = re.sub(r"^[A-Z]\d+[a-z]?\s*·\s*", "", name)
    name = re.sub(r"^Touch \d+:\s*", "", name)
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:40]


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    wf, path = sys.argv[1], sys.argv[2]
    name = sys.argv[sys.argv.index("--name") + 1] if "--name" in sys.argv else None

    graph = clay("workflows", "graph", "get", wf, "--mode", "full")
    fields = {}
    for entity in ("companies", "people"):
        for f in clay("audiences", "fields", "list", "--entity-type", entity, "--include-system").get("data", []):
            fields[f["id"]] = (entity, f["name"])

    nodes = {n["id"]: n for n in graph["nodes"]}
    key = {}
    for i, n in nodes.items():
        k = slug(n["name"])
        while k in key.values():
            k += "_2"
        key[i] = k

    order, seen = [], set()

    def visit(i):
        if i in seen:
            return
        seen.add(i)
        for e in nodes[i].get("incomingEdges") or []:
            visit(e["sourceNode"])
        order.append(i)

    for i in nodes:
        visit(i)

    def scrub(o, top=False):
        if isinstance(o, dict):
            o = {scrub(k): scrub(v) for k, v in o.items()  # field ids also appear in keys
                 if k not in DROP and not (top and k in NODE_ONLY)}
            for ref in ("sourceNodeId", "sourceNode"):
                if ref in o and o[ref] in key:
                    o[ref] = "@" + key[o[ref]]
            return o
        if isinstance(o, list):
            return [scrub(x) for x in o]
        if isinstance(o, str):
            return re.sub(r"audf_[A-Za-z0-9]+",
                          lambda m: "{{field:%s:%s}}" % fields[m.group(0)] if m.group(0) in fields else m.group(0), o)
        return o

    def portable(n):
        """Workspace-specific connections and functions become name placeholders."""
        if n.get("authAccountId"):
            n["authAccountId"] = "{{auth:%s}}" % ("anthropic" if str(n.get("agentModel", "")).startswith("claude") else "openai")
        for t in n.get("tools") or []:
            if t.get("toolType") == "clay_function" and t.get("tableId"):
                t["tableId"] = "{{function:%s}}" % t["name"]
        return n

    blueprint = {
        "name": name or graph.get("summary", {}).get("name") or wf,
        "placeholders": {
            "@<key>": "Another node in this file, resolved to its new node id at build time.",
            "{{field:<entity>:<Field name>}}": "An Audiences field in the target workspace, resolved by name. Written fields are created if missing; read fields must exist.",
            "{{function:<Name>}}": "A Clay managed function, resolved by name in the target workspace.",
            "{{auth:<type>}}": "The target workspace's AI connection of that type, Clay-managed first.",
        },
        "trigger_note": "build_workflow.py recreates the trigger as an audience_segment trigger on the --segment-id you pass (references/build.md).",
        "nodes": [portable({"key": key[i], **scrub(nodes[i], top=True)}) for i in order],
    }
    left = sorted(set(re.findall(r"audf_\w+|wfn_\w+|audseg_\w+|aa_\w+|\bt_\w+", json.dumps(blueprint))))
    if left:
        print("warning: unresolved ids:", left[:10], file=sys.stderr)
    with open(path, "w") as fh:
        json.dump(blueprint, fh, indent=1, ensure_ascii=False)
    print(f"wrote {len(order)} nodes to {path}")


if __name__ == "__main__":
    main()
