#!/usr/bin/env python3
"""Handover check for one Clay table, from its column setup only.

Input: the JSON that `clay tables columns get <tableId>` prints, saved to a file.
Output: a Markdown report on stdout. Reads nothing else, calls nothing, spends nothing.

Usage: python3 check_setup.py setup.json [--table-name "Accounts"]
"""
import argparse
import json
import re
import sys

REF = re.compile(r"\{\{(f_[A-Za-z0-9_-]+)\}\}")


def load_columns(path):
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except OSError:
        sys.exit(f"Can't open {path}. Pass the file you saved the setup to.")
    except (json.JSONDecodeError, UnicodeDecodeError):
        sys.exit("That file isn't valid JSON. Save the output of `clay tables columns get <tableId>` as it is.")
    data = doc.get("data", doc) if isinstance(doc, dict) else doc
    if isinstance(data, dict):
        data = data.get("columns")
    cols = [c for c in data if isinstance(c, dict) and c.get("id")] if isinstance(data, list) else []
    if not cols:
        sys.exit("No columns found. Pass the output of `clay tables columns get <tableId>`, saved as JSON.")
    return cols


def refs(text):
    return REF.findall(text) if isinstance(text, str) else []


def as_list(x):
    return [i for i in x if isinstance(i, dict)] if isinstance(x, list) else []


def check(cols):
    name = {c["id"]: str(c.get("name") or c["id"]) for c in cols}
    f = {k: [] for k in ("broken_ref", "no_condition", "unguarded_input", "connected_account",
                         "ai_no_cap", "ai_no_model", "rate_rule", "sources", "editable")}
    for c in cols:
        s = c.get("settings") if isinstance(c.get("settings"), dict) else {}
        binds = as_list(s.get("inputsBinding"))
        kind = c.get("type")
        cname = name[c["id"]]
        texts = [("formula", s.get("formulaText")), ("run condition", s.get("conditionalRunFormulaText"))]
        texts += [("input " + str(b.get("name") or "?"), b.get("formulaText")) for b in binds]
        for where, t in texts:
            for r in refs(t):
                if r not in name:
                    f["broken_ref"].append((cname, where))
        if kind == "source":
            for src in as_list(c.get("sources")):
                f["sources"].append((str(src.get("name") or "?"), str(src.get("sourceType") or "unknown")))
        if kind == "basic" and not s.get("formulaText") and not c.get("system"):
            f["editable"].append(cname)
        if kind != "action":
            continue
        cond = str(s.get("conditionalRunFormulaText") or "")
        if not cond.strip():
            f["no_condition"].append(cname)
        else:
            required = [r for b in binds if not b.get("optional") for r in refs(b.get("formulaText"))]
            guarded = set(refs(cond))
            missing = sorted({name[r] for r in required if r in name and r not in guarded})
            if missing:
                f["unguarded_input"].append((cname, missing))
        if s.get("authAccountId"):
            f["connected_account"].append(cname)
        if s.get("customRateLimitRules"):
            f["rate_rule"].append(cname)
        if s.get("actionKey") == "use-ai":
            b = {x.get("name"): x for x in binds}
            if not (b.get("maxCostInCents") or {}).get("formulaText"):
                f["ai_no_cap"].append(cname)
            if not (b.get("model") or {}).get("formulaText"):
                f["ai_no_model"].append(cname)
    return f


def report(cols, f, table_name):
    n_action = sum(c.get("type") == "action" for c in cols)
    breaks = len({c for c, _ in f["broken_ref"]})
    leaks = len(f["no_condition"]) + len(f["unguarded_input"]) + len(f["ai_no_cap"])
    owner = len(f["connected_account"])
    if breaks:
        verdict = "NOT READY: fix the broken references first"
    elif leaks or owner:
        verdict = "READY AFTER FIXES"
    else:
        verdict = "READY TO HAND OVER"
    out = [f"# Handover check: {table_name}", "",
           f"**Verdict: {verdict}.** {len(cols)} column{'' if len(cols) == 1 else 's'}, {n_action} of them actions (the columns that call a tool, which is where credits and rate limits go). "
           f"Breaks {breaks} · credit leaks {leaks} · on a connected account {owner}.", ""]

    out += ["## 1. Breaks (fix before anything else)", ""]
    if f["broken_ref"]:
        grouped = {}
        for c, w in f["broken_ref"]:
            grouped.setdefault(c, []).append(w)
        out += [f"- **{c}**: its {' and its '.join(dict.fromkeys(ws))} point{'s' if len(set(ws)) == 1 else ''} at a column that no longer exists. "
                "It will error or return empty on every row." for c, ws in grouped.items()]
    else:
        out += ["- None: every formula, run condition and input points at a column that exists."]
    out += [""]

    out += ["## 2. Credit leaks", ""]
    for c in f["no_condition"]:
        out.append(f"- **{c}** has no run condition, so nothing but its inputs decides which rows it runs on. A rerun or auto-run can spend on rows you never meant to touch. Add an 'only run if' rule that checks its input is filled and it has no answer yet.")
    for c, miss in f["unguarded_input"]:
        out.append(f"- **{c}**: its run condition doesn't mention its required input ({', '.join(miss)}). Check whether rows with that input empty are skipped, and add the input to the rule if they are not.")
    for c in f["ai_no_cap"]:
        out.append(f"- **{c}** is an AI column with no maximum cost set. One long input can cost far more than you planned. Set a cap.")
    if not (f["no_condition"] or f["unguarded_input"] or f["ai_no_cap"]):
        out.append("- None found by these checks.")
    out += [""]

    out += ["## 3. On a connected account (the handover risk)", ""]
    if f["connected_account"]:
        out.append("These columns run on a connected account. If it is the builder's personal account, they stop when that person leaves or the account is switched off at the provider. "
                   "Check each one in Settings, Connections (the 'Added by' column), and reconnect it with an account that stays with the team:")
        out += [f"- {c}" for c in f["connected_account"]]
    else:
        out.append("- None: no action column uses a connected account.")
    out += [""]

    out += ["## 4. What the team needs to run it", ""]
    if f["sources"]:
        out.append("Where the rows come from:")
        out += [f"- {n} ({t})" for n, t in f["sources"]]
    else:
        out.append("- No source column: rows are added by hand, by import, or by another table.")
    if f["editable"]:
        out.append("")
        out.append("Plain columns with no formula (safe for the team to type into or import to): " + ", ".join(f["editable"][:25])
                   + (" ..." if len(f["editable"]) > 25 else ""))
    if f["ai_no_model"]:
        out.append("")
        out.append("AI columns using the default model (say which model the team should expect): " + ", ".join(f["ai_no_model"]))
    if f["rate_rule"]:
        out.append("")
        out.append("Columns with a custom rate limit (tell the team why it is there): " + ", ".join(f["rate_rule"]))
    out += ["", "## 5. Not checked from setup alone", "",
            "- Whether the table has auto-run turned on, and any scheduled sources or signals (Clay lists these as handover items too).",
            "- Whether a connected account is personal or shared: check 'Added by' in Settings, Connections.",
            "- Whether any column's output is right. This reads the setup, never a row."]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("setup_json")
    ap.add_argument("--table-name", default="this table")
    a = ap.parse_args()
    cols = load_columns(a.setup_json)
    sys.stdout.write(report(cols, check(cols), a.table_name))


if __name__ == "__main__":
    main()
