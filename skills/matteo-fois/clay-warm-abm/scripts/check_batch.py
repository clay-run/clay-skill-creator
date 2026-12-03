#!/usr/bin/env python3
"""Check a batch of drafts after a Phase 4 run, before the next, bigger batch. Read only.

Usage:
  python3 scripts/check_batch.py --ids abm/ids.json --workspace <id> --accounts 3328135862,3328135863

For each account it reads the saved draft fields back from Audiences and checks:
  - word counts: email 1 55 to 90, email 2 30 to 60
  - status: Ready for sequence or Needs review (and why, from the brief's "Check first" line)
  - grounding: the brief's "Why now" names a dated note or a record field
  - a contact was chosen
Then the batch: the Needs review rate. Over 30% (or any grounding failure) means STOP: exit 2 with a plain
explanation, and do not suggest a bigger batch until the cause is fixed.
The pure check (check_draft, verdict) is tested offline.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

MAX_REVIEW_RATE = 0.30
WORD = re.compile(r"[A-Za-z0-9$%'’-]+")
GROUNDED = re.compile(r"\b(19|20)\d\d-\d\d-\d\d\b|\bnote\b|\bfield\b|\bdeal\b|\bclose date\b|\blost reason\b|\bsignal\b|\blifecycle\b|\bnext step\b", re.I)


def words(t):
    return len(WORD.findall(t or ""))


def check_draft(f):
    """f: dict with keys brief, p1, p2, p3, e2p1, e2p2, status, contact. Returns (status, problems)."""
    probs = []
    e1 = words(" ".join([f.get("p1") or "", f.get("p2") or "", f.get("p3") or ""]))
    e2 = words(" ".join([f.get("e2p1") or "", f.get("e2p2") or ""]))
    if not (55 <= e1 <= 90):
        probs.append(f"email 1 has {e1} words (55 to 90)")
    if not (30 <= e2 <= 60):
        probs.append(f"email 2 has {e2} words (30 to 60)")
    brief = f.get("brief") or ""
    why = next((ln[len("Why now:"):].strip() for ln in brief.splitlines() if ln.startswith("Why now:")), "")
    if not why or why == "not given" or not GROUNDED.search(why):
        probs.append("why now does not name a dated note or a record field")
    if not f.get("contact") or f.get("contact") == "No contact found":
        probs.append("no contact chosen")
    check = next((ln[len("Check first:"):].strip() for ln in brief.splitlines() if ln.startswith("Check first:")), "")
    status = f.get("status") or "not written"
    if status == "Ready for sequence" and probs:
        probs.append("marked Ready but failed a check above: treat as Needs review")
        status = "Needs review"
    return status, probs + ([f"check first: {check}"] if check and check != "none" else [])


def verdict(results):
    """results: list of (status, problems). Returns (stop: bool, message)."""
    n = len(results)
    failed = sum(1 for s, _ in results if s == "not written")
    if failed:
        return True, (f"{failed} of {n} accounts have no draft: their run failed before saving. Find the failed step with "
                      "`clay workflows runs list <play workflow> --status failed`, then "
                      "`clay workflows runs steps <play workflow> <runId>` (the failed step and its error), and see troubleshooting.md.")
    if n == 0:
        return True, "No drafts found for these accounts. Did the run finish? Check `clay workflows runs list`."
    review = sum(1 for s, _ in results if s != "Ready for sequence")
    ungrounded = sum(1 for _, p in results if any("why now" in x for x in p))
    rate = review / n
    if ungrounded:
        return True, (f"{ungrounded} of {n} drafts do not say which note or field they came from. Stop: read those "
                      "drafts against the account's notes before writing more.")
    if rate > MAX_REVIEW_RATE:
        return True, (f"{review} of {n} drafts ({round(rate * 100)}%) need review, over the 30% limit. Stop: the "
                      "usual causes are missing contacts or emails, notes whose date has not come yet, or emails over "
                      "or under the word limits. Fix the cause, then rerun these accounts.")
    return False, f"{n - review} of {n} drafts are Ready, {review} need review ({round(rate * 100)}%). OK to go to the next batch."


def main():
    from build_workflow import clay, CliError
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", required=True)
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--accounts", required=True)
    a = ap.parse_args()
    ids = json.load(open(a.ids))
    f = {k: ids.get("field:" + v) for k, v in (("brief", "Play Brief"), ("p1", "Email P1"), ("p2", "Email P2"), ("p3", "Email P3"),
                                               ("e2p1", "Email 2 P1"), ("e2p2", "Email 2 P2"), ("status", "Play Status"), ("contact", "Best Contact"))}
    try:
        ws = str(((clay("workspaces", "current") or {}).get("workspace") or {}).get("id") or "")
        if ws != str(a.workspace):
            print(f"WRONG WORKSPACE: current is {ws}, expected {a.workspace}.")
            sys.exit(4)
        recs = clay("audiences", "records", "get", "--entity-type", "companies", "--ids", a.accounts).get("data") or []
    except CliError as e:
        print("STOPPED: " + str(e))
        sys.exit(1)
    results = []
    for r in recs:
        fields = r.get("fields") or {}
        d = {k: fields.get(fid) for k, fid in f.items() if fid}
        status, probs = check_draft(d)
        results.append((status, probs))
        name = fields.get(ids.get("field:Company name", "org_name")) or r.get("recordId")
        brief = d.get("brief") or ""
        line = lambda tag: next((ln[len(tag):].strip() for ln in brief.splitlines() if ln.startswith(tag)), "-")  # noqa: E731
        e1 = words(" ".join([d.get("p1") or "", d.get("p2") or "", d.get("p3") or ""]))
        e2 = words(" ".join([d.get("e2p1") or "", d.get("e2p2") or ""]))
        print(f"{name}: {status} | {d.get('contact') or 'no contact'} | words {e1}/{e2}")
        print(f"   why them: {line('Why them:')}\n   why now:  {line('Why now:')}")
        if probs:
            print("   problems: " + "; ".join(probs))
    stop, msg = verdict(results)
    print("\n" + ("STOP: " if stop else "") + msg)
    sys.exit(2 if stop else 0)


if __name__ == "__main__":
    main()
