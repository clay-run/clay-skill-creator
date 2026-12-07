#!/usr/bin/env python3
"""Fill a template with the user's answers and real Clay ids. Fails if any placeholder is left.

Usage:
  python3 scripts/render.py <template> --icp icp.json [--ids ids.json] [--set KEY=VALUE ...] [--out file]

Placeholder kinds (everything else in double braces, such as {{account_id}}, {{crm_notes}} or
{{lead:...}}, is a Clay or Sequencer runtime variable and is left alone):
  __ICP_JSON__         the whole icp.json, embedded in code templates
  __PLAY__             set with --set PLAY=lost_proposal
  {{icp:path}}         a value from icp.json: {{icp:prefix}}, {{icp:sender.name}}, {{icp:proof.0}}
  {{set:NAME}}         a value given with --set NAME=value
  {{field:Name}}       an Audiences field id (audf_... or a default id such as domain), from ids.json
  {{seg:Name}}         a saved segment id (audseg_...), from ids.json
  {{name:Industry}}    the display name of a CRM field as Audiences shows it (trigger paths use display names)
  {{wf:Name}} {{node:Name}} {{app:hubspot}} {{app:salesforce}} {{app:slack}} {{signal:Name}} {{sequence:Name}}   from ids.json
ids.json maps the whole token body to the id, for example {"field:Priority": "audf_123", "seg:P2 Lost proposal": "audseg_9"}.
"""
import argparse
import json
import os
import re
import sys

KINDS = ("icp", "set", "field", "name", "seg", "wf", "node", "app", "signal", "sequence", "variant", "step")
TOKEN = re.compile(r"\{\{\s*(" + "|".join(KINDS) + r"):([^{}]+?)\s*\}\}")
LEFTOVER = re.compile(r"\{\{\s*(?:" + "|".join(KINDS) + r"|empty):[^{}]*\}\}|__[A-Z][A-Z_]*__")


def dotted(data, key):
    cur = data
    for part in key.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return None
    return cur


def _banned():
    """The copy check's BANNED list, read from references/templates/code/copy_check.py, so prompts and the check never drift."""
    import ast
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "references", "templates", "code", "copy_check.py")).read()
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "BANNED":
            return ast.literal_eval(node.value)
    return []


CRMS = {"hubspot": "HubSpot", "salesforce": "Salesforce", "other": "the CRM"}


def crm_of(icp):
    """The CRM this run reads: hubspot (default, for icp.json files made before the crm key), salesforce or other."""
    crm = str(icp.get("crm") or "hubspot").strip().lower()
    if crm not in CRMS:
        raise SystemExit(f'icp.json "crm" is "{crm}". Use one of: ' + ", ".join(CRMS) + " (other = any CRM synced into Audiences, written from its records, no notes).")
    return crm


def derive(icp):
    """Plain-language lines built from icp.json, for prompts: {{icp:_segment_lines}} and friends."""
    d = dict(icp)
    d["_crm_label"] = CRMS[crm_of(icp)]
    segs = icp.get("segments") or []
    regs = icp.get("regions") or []
    d["_segment_keys"] = ", ".join(s["key"] for s in segs) + (", or other" if segs else "other")
    d["_segment_lines"] = "\n".join(f'  - "{s["key"]}": {s.get("description") or s.get("label")}' for s in segs)
    d["_region_names"] = ", ".join(f'"{r["name"]}"' for r in regs)
    d["_region_lines"] = "\n".join(f'  - "{r["name"]}": ' + ", ".join(c.title() for c in r["countries"]) for r in regs)
    emp = icp.get("employees") or {}
    d["_employee_lines"] = (f'"small" (under {emp.get("min")}), "core" ({emp.get("min")} to {emp.get("max")}), '
                            f'"large" (over {emp.get("max")}) or "unknown"') if emp else ""
    d["_banned_list"] = ", ".join(f'"{b}"' for b in _banned() + [str(x).lower() for x in (icp.get("banned_extra") or [])])
    d["_proof_first"] = (icp.get("proof") or [""])[0] if icp.get("use_proof") else ""
    proof = d["_proof_first"]
    d["_proof_rule_email2"] = (
        "In email 2 only, you may use this verified proof, as its own sentence and exactly as written, with nothing "
        "added before or after it in that sentence: " + proof + " Use no other number."
        if proof else "Use no proof points, client names or numbers.")
    d["_proof_rule_email1"] = (
        "Use exactly one proof point, this sentence, word for word, as its own sentence: " + proof +
        " Never change its numbers and never name a client."
        if proof else "Use no proof points, client names or numbers.")
    return d


def as_text(v):
    if isinstance(v, list):
        return ", ".join(str(x) for x in v)
    if isinstance(v, dict):
        return json.dumps(v)
    return str(v)


def render(text, icp, values, json_mode=False):
    icp = derive(icp)
    if "__ICP_JSON__" in text:
        blob = json.dumps({k: v for k, v in icp.items() if not k.startswith("_")}, ensure_ascii=False)
        if "'''" in blob or "\\" in blob:
            raise SystemExit("icp.json contains ''' or a backslash, which cannot be embedded safely")
        text = text.replace("__ICP_JSON__", blob)
    for k, v in values.items():
        if re.fullmatch(r"[A-Z][A-Z_]*", k):
            text = text.replace("__" + k + "__", as_text(v))

    def sub(m):
        kind, key = m.group(1), m.group(2).strip()
        if kind == "icp":
            found = dotted(icp, key)
            if found is None:
                return m.group(0)
            out = as_text(found)
        elif kind == "set":
            if key not in values:
                return m.group(0)
            out = as_text(values[key])
        else:
            full = kind + ":" + key
            if full not in values:
                return m.group(0)
            out = as_text(values[full])
        if not out.strip():
            return "{{empty:" + kind + ":" + key + "}}"  # an empty answer is an error, never a blank in a prompt
        if json_mode:
            out = json.dumps(out)[1:-1]  # safe inside a JSON string
        return out

    return TOKEN.sub(sub, text)


def leftovers(text):
    return sorted({m.group(0) for m in LEFTOVER.finditer(text)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("template")
    ap.add_argument("--icp", required=True)
    ap.add_argument("--ids")
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--out")
    a = ap.parse_args()
    icp = json.load(open(a.icp))
    values = json.load(open(a.ids)) if a.ids else {}
    for kv in a.set:
        k, _, v = kv.partition("=")
        values[k] = v
    is_json = a.template.endswith(".json")
    text = render(open(a.template).read(), icp, values, json_mode=is_json)
    left = leftovers(text)
    if left:
        print("Unfilled placeholders: " + ", ".join(left), file=sys.stderr)
        sys.exit(2)
    if is_json:
        json.loads(text)  # must stay valid JSON
    if a.out:
        open(a.out, "w").write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
