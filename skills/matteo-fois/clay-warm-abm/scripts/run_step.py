#!/usr/bin/env python3
"""Run warmth, then scoring, on chosen accounts. Refuses scoring before warmth. Never publishes.

  python3 scripts/run_step.py --ids abm/ids.json --icp abm/icp.json --workspace <id> --step warmth --accounts 1,2 --plan
  ... --step warmth --accounts 1,2 --request     # one batch of Clay approval requests
  ... --approve                                  # ONLY after the person's yes (or --deny)
  ... --wait                                     # statuses and real spend
  ... --step scoring --accounts 1,2 --plan | --request   (then --approve, --wait)
Scoring refuses any account that is in a CRM-history segment but has no CRM Warmth yet: scored first, it would be
scored cold and parked in the wrong lane.
"""
import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_workflow import clay, CliError, CLAY  # noqa: E402
import state  # noqa: E402

CRM = ["CRM Referral", "CRM Champion moved", "CRM Revisit window", "CRM Lost proposal", "CRM Stalled deal", "CRM Engaged"]


def members(seg):
    return set(clay("audiences", "records", "search-ids", "--entity-type", "companies", "--audience-id", seg, "--limit", "10000").get("data") or [])


def needs_warmth_first(accounts, in_crm, warmth):
    return sorted(a for a in accounts if a in in_crm and not str(warmth.get(a) or "").strip())


def plan(step, ids, prefix, accounts):
    crm = [(n, ids["seg:" + n]) for n in CRM if ids.get("seg:" + n)]
    if step == "warmth":
        groups, left = [], set(accounts)
        for name, seg in crm:  # warmest segment first; the code keeps the warmest anyway
            hit = sorted(left & members(seg))
            if hit:
                groups.append((name, seg, hit))
                left -= set(hit)
        if left:
            print(f"No CRM history (cold, score directly): {sorted(left)}")
        return ids.get(f"wf:{prefix} CRM history to warmth"), groups
    in_crm = set().union(*[members(seg) for _, seg in crm]) if crm else set()
    recs = clay("audiences", "records", "get", "--entity-type", "companies", "--ids", ",".join(map(str, accounts))).get("data") or []
    warmth = {r.get("recordId"): (r.get("fields") or {}).get(ids.get("field:CRM Warmth")) for r in recs}
    blocked = needs_warmth_first(accounts, in_crm, warmth)
    if blocked:
        print(f"REFUSED: run warmth first for these accounts (CRM history, no CRM Warmth yet): {blocked}")
        sys.exit(2)
    q = ids["seg:Scoring queue"]
    hit = sorted(set(accounts) & members(q))
    if set(accounts) - set(hit):
        print(f"Not in the Scoring queue (already scored): {sorted(set(accounts) - set(hit))}")
    return ids.get(f"wf:{prefix} Scoring"), ([("Scoring queue", q, hit)] if hit else [])


def main():
    ap = argparse.ArgumentParser()
    for k in ("--ids", "--icp", "--workspace"):
        ap.add_argument(k, required=True)
    ap.add_argument("--step", choices=["warmth", "scoring"])
    ap.add_argument("--accounts")
    m = ap.add_mutually_exclusive_group(required=True)
    for k in ("plan", "request", "approve", "deny", "wait"):
        m.add_argument("--" + k, action="store_true")
    a = ap.parse_args()
    ids, icp, st = json.load(open(a.ids)), json.load(open(a.icp)), state.load(a.ids)
    try:
        if str((clay("workspaces", "current").get("workspace") or {}).get("id")) != str(a.workspace):
            sys.exit("WRONG WORKSPACE. Nothing done.")
        if a.plan or a.request:
            accounts = [int(x) for x in (a.accounts or "").split(",") if x.strip()]
            wf, groups = plan(a.step, ids, icp["prefix"], accounts)
            if not wf or not groups:
                sys.exit("Nothing to run (or the workflow is not built yet).")
            n = sum(len(g[2]) for g in groups)
            est = clay("workflows", "estimate-credits", wf).get("estimatedCredits")
            for name, _seg, hit in groups:
                print(f"  {a.step} via '{name}': {hit}")
            worst = "" if a.step == "warmth" else " (worst case: only accounts the research agent runs on cost credits, usually few)"
            top = 2.5 if (est or {}).get("isEstimate") else 1.0  # agent cost varies run to run
            print("Estimate: unknown, do not quote a number." if est is None else
                  f"Estimate: up to {round(est['data'] * n * top, 2)} data credits and {(est.get('action') or 0) * n} actions for {n} account(s){worst}.")
            if a.plan:
                return
            pending = []
            for name, seg, hit in groups:
                r = subprocess.run([CLAY, "workflows", "runs", "test", wf, "--audience-segment", seg, "--record-ids", ",".join(map(str, hit))],
                                   capture_output=True, text=True)
                err = (json.loads(r.stderr or r.stdout or "{}") or {}).get("error") or {}
                aid = (err.get("details") or {}).get("actionApprovalRequestId")
                if not aid:
                    sys.exit(f"STOPPED at {name}: {err.get('code')}: {err.get('message')}")
                pending.append({"id": aid, "workflow": wf, "accounts": hit})
            st["pending_runs"] = pending
            state.save(a.ids, st)
            print(f"{len(pending)} request(s) waiting. Ask the person once, with the estimate; --approve only after their yes.")
        elif a.approve or a.deny:
            pending = st.get("pending_runs") or []
            since = state.now()  # before approving, so runs that start during the approvals are counted
            for p in pending:
                clay("approvals", "approve" if a.approve else "deny", p["id"])
            st["pending_runs"], st["active_runs"] = [], ([dict(p, since=since) for p in pending] if a.approve else [])
            state.save(a.ids, st)
            print(f"{'Approved' if a.approve else 'Denied'} {len(pending)}." + (" Now --wait." if a.approve else ""))
        elif a.wait:
            active = st.get("active_runs") or []
            want = sum(len(p["accounts"]) for p in active)
            for _ in range(90):
                seen = {}
                for wf, since in {p["workflow"]: p["since"] for p in active}.items():  # each workflow once
                    for r in clay("workflows", "runs", "list", wf, "--created-after", since, "--limit", "100").get("data") or []:
                        seen[r["runId"]] = r  # dedupe by run id
                runs = list(seen.values())
                if len(runs) >= want and not [r for r in runs if r.get("status") in ("pending", "running", "waiting")]:
                    break
                time.sleep(10)
            spent = [clay("workflows", "runs", "get", r["runId"]) for r in runs]
            failed = sum(1 for r in runs if r.get("status") == "failed")
            print(f"Runs {len(runs)} of {want}, failed {failed}. Real spend: {round(sum(float(g.get('dataCreditsUsed') or 0) for g in spent), 2)} "
                  f"data credits, {round(sum(float(g.get('actionCreditsUsed') or 0) for g in spent), 2)} actions.")
            sys.exit(2 if failed else 0)
    except CliError as e:
        sys.exit("STOPPED: " + str(e))


if __name__ == "__main__":
    main()
