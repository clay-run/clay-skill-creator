#!/usr/bin/env python3
"""Phase 0 preflight: read-only checks, printed as a go / no-go table with the exact fix for each fail.

Usage:
  python3 scripts/preflight.py --workspace <id> --prefix "ABM ·" --field-prefix ABM [--ids ids.json] [--crm <crm>]

Checks (all reads, 0 credits):
  0  Clay CLI is 1.23.0 or newer
  1  Signed in, workspace matches --workspace
  2  Credit balance (data credits and actions)
  3  Companies, people and deals in Audiences
  4  Deal fields: stage, close date, is closed, is won, amount, closed lost reason
  5  People linked to companies
  6  Which CRM the companies came from: hubspot, salesforce or other (any other CRM synced into Audiences),
     and, for HubSpot or Salesforce, a connection in Clay so the plays can read the notes. --crm overrides it.
  7  A CRM record id on a lost-deal company: required for HubSpot (notes are read with it); for Salesforce,
     without one the plays write from the Audiences record alone; other CRMs: no notes are read
  8  Prefix free: no objects with this prefix unless this run made them (ids.json)
Exit 0 when every required check passes, 2 when any fails. The line "CRM:" gives the value for icp.json "crm".
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_workflow import clay, CliError, list_all_workflows, list_all_pages, salesforce_connections  # noqa: E402

SALESFORCE_PKG = "d0c0a70d-7c1e-40de-b214-9d8d82672770"
SF_ACCOUNT = __import__("re").compile(r"^001[A-Za-z0-9]{12}(?:[A-Za-z0-9]{3})?$")


def crm_record_id(status, crm):
    """The company's record id in its CRM, from Audiences' sync status (the same rule as the play's find step)."""
    if crm == "hubspot":
        for _p, recs in (status.get("HUBSPOT") or {}).items():
            return str(next(iter(recs or {}), ""))
        return ""

    def strings(x):
        if isinstance(x, dict):
            for k, v in x.items():
                yield str(k)
                yield from strings(v)
        elif isinstance(x, list):
            for v in x:
                yield from strings(v)
        elif x is not None:
            yield str(x)
    for k, v in status.items():
        if str(k).upper().startswith("SALESFORCE"):
            hit = next((x.strip() for x in strings(v) if SF_ACCOUNT.match(x.strip())), "")
            if hit:
                return hit
    return ""


def origin_count(crm):
    try:
        return count(f'count from companies where origin_source_type = "{crm.upper()}"') or 0
    except CliError:
        return 0


ROWS = []
AFTER = []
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
    ap.add_argument("--crm", choices=["hubspot", "salesforce", "other"], help="skip detection and use this CRM")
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
        row("3 Companies", comp > 0, comp, "Import your CRM's companies (Accounts in Salesforce) into Audiences (Audiences, Add data, Add source).")
        row("3 People", ppl > 0, ppl, "Import your CRM's contacts into Audiences, with the link to their company.")
        row("3 Deals", deals > 0, deals, "Import your CRM's deals (Opportunities in Salesforce) into Audiences (turn Import on for them). "
            "Deals only reach Audiences this way.")

        # Which CRM: where the companies came from (origin), else the sync status of a lost-deal company.
        sample = clay("audiences", "records", "search-ids", "--query",
                      "select from companies where opportunities.exists(is_closed = true and is_won = false)", "--limit", "1").get("data") or []
        status = {}
        if sample:
            rec = (clay("audiences", "records", "get", "--entity-type", "companies", "--ids", str(sample[0])).get("data") or [{}])[0]
            raw = (rec.get("fields") or {}).get("external_source_sync_status_v3") or "{}"
            try:
                status = json.loads(raw) if isinstance(raw, str) else (raw or {})
            except ValueError:
                status = {}
            status = status if isinstance(status, dict) else {}
        origin = {c: origin_count(c) for c in ("hubspot", "salesforce")}
        keys = [str(k).upper() for k in status]
        crm = a.crm or ("hubspot" if origin["hubspot"] >= max(origin["salesforce"], 1) else "salesforce" if origin["salesforce"] > 0
                        else "hubspot" if "HUBSPOT" in keys else "salesforce" if any(k.startswith("SALESFORCE") for k in keys) else "other")

        dfields = {str(f.get("id")): f.get("name") for f in clay("audiences", "fields", "list", "--entity-type", "deals").get("data") or []}
        names = {str(n).lower() for n in dfields.values()}
        need = {"stage": "Stage", "close_date": "Close date", "is_closed": "Is closed", "is_won": "Is won", "amount": "Amount"}
        miss = [label for fid, label in need.items() if fid not in dfields]
        lost = next((n for n in dfields.values() if any(w in str(n).lower() for w in ("lost reason", "loss reason", "reason lost"))), None)
        if not lost and crm == "hubspot":
            miss.append("Closed Lost Reason")
        row("4 Deal fields", not miss, "all present" if not miss else "missing: " + ", ".join(miss),
            "Add these deal fields to the Deals import in Audiences, then re-import.")
        if not lost and crm != "hubspot":
            row("4 Lost reason (deals)", None, "none found: the revisit window will use close dates only (revisit.date_only), "
                "unless a field holds it; Phase 1 asks")
        nxt = "next step" in names
        row("4 Next step (deals)", None, "present" if nxt else "missing (the referral segment and stalled copy are weaker)")

        lost_n = count("count from opportunities where is_closed = true and is_won = false") or 0
        open_n = count("count from opportunities where is_closed = false") or 0
        row("4 Lost / open deals", None, f"{lost_n} lost, {open_n} open")

        linked = count("count from companies where people.exists(title is_not_null)") or 0
        row("5 Companies with a linked person who has a title", linked > 0, f"{linked} companies",
            "In your CRM's People import, add the link to their company, then re-import.")

        label = {"hubspot": "HubSpot", "salesforce": "Salesforce", "other": "another CRM (records only, no notes)"}[crm]
        row("6 CRM", None, f"{label}" + ("" if a.crm else f" (companies from HubSpot: {origin['hubspot']}, from Salesforce: "
                                         f"{origin['salesforce']}; sync status keys: {', '.join(keys) or 'none'})"))
        if crm == "hubspot":
            conns = [(c.get("id"), c.get("name")) for c in clay("app-accounts", "list", "--filter", "type=hubspot").get("data") or []]
        elif crm == "salesforce":
            conns = salesforce_connections(SALESFORCE_PKG)
        if crm != "other":
            row(f"6 {label} connection", len(conns) > 0, ", ".join(f"{n} ({i})" for i, n in conns) or "none",
                f"Connect {label} in Clay (Settings, Connections); the CLI cannot create connections. Or run with --crm other "
                "to write from the Audiences records alone, without notes.")

        cid = crm_record_id(status, crm) if crm != "other" else ""
        where = f"record {sample[0] if sample else '-'} -> {label} id {cid or 'none'}"
        if crm == "hubspot":
            row("7 HubSpot id on a lost-deal company", bool(cid), where,
                "The company must be synced from HubSpot so its notes can be read. Re-import Companies from HubSpot.")
        elif crm == "salesforce":
            row("7 Salesforce id on a lost-deal company", True if cid else None,
                where if cid else where + ": the plays will write from the deal fields in Audiences, without Salesforce notes")
        else:
            row("7 Notes", None, "not read for this CRM: the plays write from the deal fields and contacts in Audiences")
        AFTER.append(f"CRM: {crm}   (put \"crm\": \"{crm}\" in icp.json)")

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
    for line in AFTER:
        print(line)
    return 2 if fails else 0


if __name__ == "__main__":
    main()
