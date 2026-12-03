#!/usr/bin/env python3
"""Phase 0 preflight: read-only checks, printed as a go / no-go table with the exact fix for each fail.

Usage:
  python3 scripts/preflight.py --workspace <id> --prefix "ABM ·" --field-prefix ABM [--ids ids.json]

Checks (all reads, 0 credits):
  0  Clay CLI is 1.23.0 or newer
  1  Signed in, workspace matches --workspace
  2  Credit balance (data credits and actions)
  3  Companies, people and deals in Audiences
  4  Deal fields: stage, close date, is closed, is won, amount, closed lost reason
  5  People linked to companies
  6  CRM is HubSpot (records synced from HubSpot, and a HubSpot connection in Clay)
  7  A HubSpot record id on a lost-deal company (needed to read its notes)
  8  Prefix free: no objects with this prefix unless this run made them (ids.json)
Exit 0 when every required check passes, 2 when any fails.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_workflow import clay, CliError, list_all_workflows, list_all_pages  # noqa: E402

ROWS = []
MIN_CLI = (1, 23, 0)  # tested with Clay CLI 1.23.0; older versions use different commands (campaigns, not sequences)


def cli_version():
    import re
    import subprocess
    from build_workflow import CLAY
    try:
        out = subprocess.run([CLAY, "--version"], capture_output=True, text=True).stdout.strip()
    except OSError:
        return None, ""
    m = re.match(r"(\d+)\.(\d+)\.(\d+)", out)
    return (tuple(int(x) for x in m.groups()) if m else None), out


def row(name, ok, value, fix=""):
    ROWS.append((name, "PASS" if ok is True else "FAIL" if ok is False else "INFO", value, "" if ok is True else fix))


def count(query):
    return clay("audiences", "records", "search-count", "--query", query).get("count")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--field-prefix", required=True)
    ap.add_argument("--ids")
    a = ap.parse_args()
    ids = json.load(open(a.ids)) if a.ids and os.path.exists(a.ids) else {}
    ver, raw = cli_version()
    ok = bool(ver) and ver >= MIN_CLI
    row("0 Clay CLI version", ok, raw or "not found",
        "Update with `clay update` (or rerun the Clay plugin's cli-setup skill), then check `clay --version` shows "
        "1.23.0 or newer. Older versions use other commands and this skill will not work with them.")
    if not ok:
        sys.exit(print_table(2))
    try:
        who = clay("whoami")
    except CliError as e:
        print("FAIL  Signed in: " + str(e) + "\nFix: run `clay login` (or `clay login --device` in a remote session).")
        sys.exit(2)
    try:
        ws = (clay("workspaces", "current").get("workspace") or {})
        row("1 Workspace", str(ws.get("id")) == str(a.workspace), f"{ws.get('name')} ({ws.get('id')})",
            f"Switch with `clay workspaces switch {a.workspace}` or confirm the right workspace with the person.")
        if str(ws.get("id")) != str(a.workspace):
            raise SystemExit(print_table(2))
        cr = clay("credits", "balance")
        row("2 Credits", None, f"{cr.get('balance')} data credits, {cr.get('actionExecutionBalance')} actions")

        comp = clay("audiences", "records", "search-count", "--entity-type", "companies").get("count") or 0
        ppl = clay("audiences", "records", "search-count", "--entity-type", "people").get("count") or 0
        deals = count("count from opportunities") or 0
        row("3 Companies", comp > 0, comp, "Import HubSpot Companies into Audiences (Audiences, Add data, Add source, HubSpot).")
        row("3 People", ppl > 0, ppl, "Import HubSpot Contacts into Audiences, with the company association.")
        row("3 Deals", deals > 0, deals, "Import HubSpot Deals into Audiences (turn Import on for Deals). Deals only reach Audiences this way.")

        dfields = {str(f.get("id")): f.get("name") for f in clay("audiences", "fields", "list", "--entity-type", "deals").get("data") or []}
        names = {str(n).lower() for n in dfields.values()}
        need = {"stage": "Stage", "close_date": "Close date", "is_closed": "Is closed", "is_won": "Is won", "amount": "Amount"}
        miss = [label for fid, label in need.items() if fid not in dfields]
        lost = next((n for n in dfields.values() if "lost reason" in str(n).lower()), None)
        if not lost:
            miss.append("Closed Lost Reason")
        row("4 Deal fields", not miss, "all present" if not miss else "missing: " + ", ".join(miss),
            "Add these HubSpot deal properties to the Deals import in Audiences, then re-import.")
        nxt = "next step" in names
        row("4 Next step (deals)", None, "present" if nxt else "missing (the referral segment and stalled copy are weaker)")

        lost_n = count("count from opportunities where is_closed = true and is_won = false") or 0
        open_n = count("count from opportunities where is_closed = false") or 0
        row("4 Lost / open deals", None, f"{lost_n} lost, {open_n} open")

        linked = count("count from companies where people.exists(title is_not_null)") or 0
        row("5 Companies with a linked person who has a title", linked > 0, f"{linked} companies",
            "In the HubSpot People import, add the company association, then re-import.")

        hs = count('count from companies where origin_source_type = "HUBSPOT"') or 0
        conns = clay("app-accounts", "list", "--filter", "type=hubspot").get("data") or []
        row("6 CRM is HubSpot", hs > 0, f"{hs} companies synced from HubSpot",
            "This skill supports HubSpot only for now. Other CRMs are not supported yet.")
        row("6 HubSpot connection", len(conns) > 0, ", ".join(f"{c.get('name')} ({c.get('id')})" for c in conns) or "none",
            "Connect HubSpot in Clay (Settings, Connections). The CLI cannot create connections.")

        sample = clay("audiences", "records", "search-ids", "--query",
                      "select from companies where opportunities.exists(is_closed = true and is_won = false)", "--limit", "1").get("data") or []
        hs_id = ""
        if sample:
            rec = (clay("audiences", "records", "get", "--entity-type", "companies", "--ids", str(sample[0])).get("data") or [{}])[0]
            raw = (rec.get("fields") or {}).get("external_source_sync_status_v3") or "{}"
            try:
                st = json.loads(raw) if isinstance(raw, str) else raw
                for _p, recs in (st.get("HUBSPOT") or {}).items():
                    hs_id = next(iter(recs or {}), "")
                    break
            except (ValueError, AttributeError):
                pass
        row("7 HubSpot id on a lost-deal company", bool(hs_id), f"record {sample[0] if sample else '-'} -> HubSpot company {hs_id or 'none'}",
            "The company must be synced from HubSpot so its notes can be read. Re-import Companies from HubSpot.")

        mine = set(v for k, v in ids.items() if k.startswith(("seg:", "wf:", "field:", "sequence:")))
        if a.ids:
            import state
            mine |= {o["id"] for o in state.load(a.ids)["objects"]}  # everything this run created, agents included
        clash = []
        for w in list_all_workflows():
            if str(w.get("name", "")).startswith(a.prefix) and w.get("id") not in mine:
                clash.append(w.get("name"))
        for entity in ("companies", "people"):
            for s in list_all_pages("audiences", "list", "--entity-type", entity):
                if str(s.get("name", "")).startswith(a.prefix) and s.get("id") not in mine:
                    clash.append(s.get("name"))
            for f in clay("audiences", "fields", "list", "--entity-type", entity).get("data") or []:
                if str(f.get("name", "")).startswith(a.field_prefix + " ") and f.get("id") not in mine:
                    clash.append(f.get("name"))
        for s in list_all_pages("sequences", "list"):
            if str(s.get("name", "")).startswith(a.prefix) and s.get("id") not in mine:
                clash.append(s.get("name"))
        for c in clay("claygents", "list", "--search", a.prefix).get("data") or []:
            if str(c.get("name", "")).startswith(a.prefix) and c.get("id") not in mine:
                clash.append(c.get("name"))
        row("8 Prefix free", not clash, "free" if not clash else f"{len(clash)} objects already use it, e.g. {', '.join(clash[:3])}",
            "Pick another prefix, or, if these are from your own earlier run, point --ids at that run's ids.json to continue it.")
    except CliError as e:
        row("Error", False, str(e), "See references/troubleshooting.md.")
    sys.exit(print_table(0))


def print_table(_):
    print(f"{'Check':40} {'Result':6}  Value")
    for name, res, val, fix in ROWS:
        print(f"{name:40} {res:6}  {val}")
        if fix and res == "FAIL":
            print(f"{'':40} {'':6}  Fix: {fix}")
    fails = [r for r in ROWS if r[1] == "FAIL"]
    print("\nGO" if not fails else f"\nNO-GO: {len(fails)} check(s) failed")
    return 2 if fails else 0


if __name__ == "__main__":
    main()
