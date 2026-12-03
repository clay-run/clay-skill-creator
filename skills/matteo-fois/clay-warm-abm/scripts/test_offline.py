#!/usr/bin/env python3
"""Offline tests for the logic around the CRM: discovery analysis, segment filters, rendering, pruning, notes,
batch checks. No Clay calls. Three synthetic CRMs:

  A  custom stage ids     deal stages are numbers such as "1234567"; lost reasons are a dropdown
  B  no lost reasons      the Closed Lost Reason field is missing, or every value is empty
  C  no notes             HubSpot returns no notes; lost reasons are free text

Usage: python3 scripts/test_offline.py    (must pass 100%)
"""
import importlib.util
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import audit  # noqa: E402
import build_segments as b  # noqa: E402
import check_batch  # noqa: E402
from build_workflow import prune_optional  # noqa: E402
from render import render, leftovers  # noqa: E402

PASS, FAIL = [0], []


def check(name, ok, detail=""):
    if ok:
        PASS[0] += 1
        print("ok    " + name)
    else:
        FAIL.append(name)
        print("FAIL  " + name + (": " + str(detail) if detail else ""))


class Ctx:
    def __init__(self, d):
        self.d = d

    def get_input(self, k):
        return self.d.get(k)


def load_code(name, icp, values=None):
    text = render(open(os.path.join(ROOT, "references", "templates", "code", name)).read(), icp, values or {})
    fd, p = tempfile.mkstemp(suffix=".py")
    with os.fdopen(fd, "w") as f:
        f.write(text)
    spec = importlib.util.spec_from_file_location(name[:-3] + "_o", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    os.unlink(p)
    return m


def walk_keys(obj, out):
    if isinstance(obj, dict):
        if "key" in obj:
            out.append(obj["key"])
        for v in obj.values():
            walk_keys(v, out)
    elif isinstance(obj, list):
        for v in obj:
            walk_keys(v, out)
    return out


EXAMPLE = json.load(open(os.path.join(ROOT, "references", "templates", "icp.example.json")))


def base_ids(lost_reason=True):
    f = json.load(open(os.path.join(ROOT, "references", "templates", "fields.json")))
    ids = {}
    for e in ("companies", "people"):
        for x in f[e]:
            ids["field:" + x["name"]] = "audf_" + x["name"].replace(" ", "_")
    ids.update({"field:Lifecycle Stage": "audf_lc", "field:Lifecycle Stage (contact)": "audf_lcc", "field:Next step": "audf_ns",
                "field:Domain": "domain"})
    if lost_reason:
        ids["field:Closed Lost Reason"] = "audf_lr"
    return ids


def crm_a():
    print("\n== CRM A: custom stage ids, dropdown reasons")
    icp = dict(EXAMPLE)
    ids = base_ids()
    segs = b.crm_segments(icp, ids)
    keys = walk_keys([f for _, _, f in segs], [])
    check("A1 no filter uses deal stage values", "stage" not in keys and not any("closedlost" in json.dumps(f) for _, _, f in segs))
    check("A2 lost and stalled use is_closed / is_won / close_date", {"is_closed", "is_won", "close_date"} <= set(keys))
    names = [n for n, _, _ in segs]
    check("A3 all six CRM segments built", names == ["CRM Lost proposal", "CRM Revisit window", "CRM Stalled deal", "CRM Champion moved", "CRM Engaged", "CRM Referral"], names)
    lost = dict((n, f) for n, _, f in segs)["CRM Lost proposal"]
    check("A4 not-a-fit reasons excluded with NotContain", any(i.get("operator") == "NotContain" and i.get("value") == "Not a fit" for i in lost["items"]))
    vals = [("Budget frozen", 38), ("No decision", 33), ("Not a fit: too small", 4), (None, 0)]
    check("A5 dropdown reasons detected", audit.reason_shape(vals)[0] == "dropdown")
    scoped = b.crm_segments(dict(icp, scope_domains=["acme.example"]), ids)
    check("A6 pilot scope adds a domain leaf to every CRM segment", all("acme.example" in json.dumps(f) for _, _, f in scoped))
    sc = b.scope(dict(icp, scope_domains=["rookforge.example", "https://www.Brookforge.example/", "rookforge.example", " "]), ids)
    ops = [i["operator"] for i in sc["items"]]
    vals = [i["value"] for i in sc["items"]]
    check("A6b scope uses exact equality, never contains (rookforge vs brookforge)",
          sc["combinationMode"] == "Or" and set(ops) == {"Equal"} and vals == ["brookforge.example", "rookforge.example"], sc)
    member = lambda dom: any(dom == v for v in vals)  # noqa: E731  (what Equal means)
    check("A6c overlapping domains: rookforge.example does not match brookforge.example only by substring",
          member("rookforge.example") and member("brookforge.example") and not member("ookforge.example"))
    sc1 = b.scope(dict(icp, scope_domains=["rookforge.example"]), ids)
    check("A6d a scope of rookforge only cannot include brookforge", [i["value"] for i in sc1["items"]] == ["rookforge.example"])
    lanes_sc = b.lane_segments(dict(icp, scope_domains=["rookforge.example"]), ids)
    check("A6e the scoring queue is scoped the same way", "rookforge.example" in json.dumps(lanes_sc[0][2]) and "ContainAny" not in json.dumps(lanes_sc[0][2]))
    nomark = dict(icp, crm_markers={})
    check("A7 no markers: champion, engaged, referral left out", [n for n, _, _ in b.crm_segments(nomark, ids)] == ["CRM Lost proposal", "CRM Revisit window", "CRM Stalled deal"])
    lanes = b.lane_segments(dict(icp, plays=["lost_proposal", "stalled_deal"]), ids)
    check("A8 one P2 lane per picked play only", [n for n, _, _ in lanes if n.startswith("P2")] == ["P2 lost_proposal", "P2 stalled_deal"])
    check("A9 lane names shown with labels", b.display("P2 lost_proposal") == "P2 Lost proposal")
    # warmth workflow drops triggers for segments that were not built, and all wiring to them
    wf = json.loads(render(open(os.path.join(ROOT, "references", "templates", "workflows", "warmth.json")).read(), icp,
                           {"seg:CRM Lost proposal": "s1", "seg:CRM Stalled deal": "s2", "field:CRM Warmth": "f1", "field:Rescore": "f2",
                            "name:CRM Warmth": "ABM CRM Warmth", "AUDIENCES_PKG": "p"}, json_mode=True))
    pruned, skipped = prune_optional(wf)
    text = json.dumps(pruned)
    check("A10 warmth prunes missing segments", len(skipped) == 4 and "CRM Referral" not in text and "from_referral" not in text, skipped)
    check("A11 pruned warmth has no unfilled ids left", [x for x in leftovers(text) if not x.startswith("{{node:")] == [])


def crm_b():
    print("\n== CRM B: no lost reasons")
    ids = base_ids(lost_reason=False)
    icp = dict(EXAMPLE)
    names = [n for n, _, _ in b.crm_segments(icp, ids)]
    check("B1 without reasons and without date_only: no revisit segment", "CRM Revisit window" not in names)
    icp2 = dict(EXAMPLE, revisit=dict(EXAMPLE["revisit"], date_only=True, reasons=[]))
    segs = dict((n, f) for n, _, f in b.crm_segments(icp2, ids))
    rv = segs.get("CRM Revisit window")
    check("B2 date_only revisit window built from dates", rv is not None and [i["operator"] for i in rv["items"]] == ["False", "True", "WithinLast", "NotWithinLast"])
    check("B3 lost proposal has no reason clause", all(i.get("key") != "audf_lr" for i in segs["CRM Lost proposal"]["items"]))
    check("B4 empty reasons detected", audit.reason_shape([(None, 120)])[0] == "empty")
    check("B5 free-text reasons detected", audit.reason_shape([(f"reason {i}", 1) for i in range(40)])[0] == "free_text")
    check("B6 tiny CRM warning", any("Small CRM" in w for w in audit.warnings(12, 300)))
    check("B7 huge CRM warning", any("Large CRM" in w for w in audit.warnings(900, 80000)))
    check("B8 no warning for a normal CRM", audit.warnings(500, 5000) == [])
    # score still works for a revisit-window account
    m = load_code("score.py", icp2)
    r = m.handler(Ctx(dict(hq_region="US", revenue_band="above_floor", employee_band="core", segment="b2b_saas", crm_warmth="lost_revisit")))
    check("B9 date-only revisit account scores P2 lost_proposal", (r["priority"], r["play"]) == ("P2", "lost_proposal"), r)


def crm_c():
    print("\n== CRM C: no notes, free-text reasons")
    icp = dict(EXAMPLE)
    on = load_code("order_notes.py", icp)
    r = on.handler(Ctx({"notes": []}))
    check("C1 no notes gives a plain marker and count 0", r == {"hubspot_notes": "No notes in HubSpot for this company.", "note_count": 0}, r)
    r = on.handler(Ctx({"notes": None}))
    check("C2 missing notes input does not crash", r["note_count"] == 0)
    r = on.handler(Ctx({"notes": {"results": [{"properties": {"hs_note_body": "<p>Hi &amp; bye</p>", "hs_timestamp": "2026-01-02T00:00:00Z"}}]}}))
    check("C3 notes object form and HTML cleaned", r["hubspot_notes"] == "2026-01-02\nHi & bye" and r["note_count"] == 1, r)
    fh = load_code("find_hubspot_id.py", icp)
    check("C4 no sync status: empty id, no crash", fh.handler(Ctx({"sync_status": None}))["hubspot_company_id"] == "")
    check("C5 sync status as text", fh.handler(Ctx({"sync_status": json.dumps({"HUBSPOT": {"99": {"12345": "SYNCED_IN"}}})}))["hubspot_company_id"] == "12345")
    prompt = render(open(os.path.join(ROOT, "references", "templates", "agents", "writer-lost_proposal.prompt.md")).read(), icp, {})
    check("C6 writer falls back to the deal record when there are no notes", "If there are no notes, use the deal record" in prompt)
    check("C7 writer flags a future revisit date as a risk", "date or condition is still in the future" in prompt)
    cc = load_code("copy_check.py", icp, {"PLAY": "lost_proposal"})
    sys.path.insert(0, HERE)
    from check_copy import FALCONWELL
    r = cc.handler(Ctx(dict(FALCONWELL, risk_flags="No notes and no lost reason on the deal: nothing specific to write from.")))
    check("C8 thin grounding flagged by the writer means Needs review", r["play_status"] == "Needs review")
    check("C9 thin grounding: low grounded share still builds, with a warning",
          audit.recommend("CRM Lost proposal", 100, 80, 10, True)[1].startswith("build, but expect many Needs review"))
    check("C10 few eligible accounts: skip with reason", audit.recommend("CRM Engaged", 3, 3, None, False) == (False, "only 3 eligible accounts (under 5): not worth a play yet"))
    src = open(os.path.join(HERE, "audit.py")).read()
    check("C12 coverage always uses the whole CRM segment, never the pilot", "b.crm_segments(dict(icp, scope_domains=[]), ids)" in src)
    check("C11 few contactable: skip with reason", audit.recommend("CRM Engaged", 100, 10, None, False)[0] is False)


def batch_and_render():
    print("\n== Batch check and rendering")
    good = {"brief": "Play: Lost proposal\nWhy now: The closed lost note (2025-12-08) said ask again after June.\nCheck first: none",
            "p1": " ".join(["word"] * 25), "p2": " ".join(["word"] * 29), "p3": " ".join(["word"] * 7),
            "e2p1": " ".join(["word"] * 34), "e2p2": " ".join(["word"] * 8), "status": "Ready for sequence", "contact": "Amelia Osborne, CEO"}
    check("R1 good draft passes", check_batch.check_draft(good) == ("Ready for sequence", []))
    vague = dict(good, brief="Why now: they might be ready.\nCheck first: none")
    s, p = check_batch.check_draft(vague)
    check("R2 ungrounded why-now is caught and downgraded", s == "Needs review" and any("why now" in x for x in p))
    stop, _ = check_batch.verdict([check_batch.check_draft(good)] * 3)
    check("R3 batch of good drafts continues", stop is False)
    rv = dict(good, status="Needs review", brief=good["brief"].replace("none", "no email on the contact"))
    stop, msg = check_batch.verdict([check_batch.check_draft(good)] * 2 + [check_batch.check_draft(rv)] * 2)
    check("R4 Needs review over 30% stops", stop and "over the 30% limit" in msg, msg)
    stop, msg = check_batch.verdict([check_batch.check_draft(good)] * 3 + [check_batch.check_draft(vague)])
    check("R5 any ungrounded draft stops", stop and "do not say which note" in msg)
    check("R6 empty batch stops", check_batch.verdict([])[0])
    stop, msg = check_batch.verdict([check_batch.check_draft(good), check_batch.check_draft({})])
    check("R6b a failed run is reported as a failed run, with the runs steps command", stop and "run failed" in msg and "runs steps" in msg and "note" not in msg.split("run failed")[0], msg)
    t = render("x {{icp:offer}} y", dict(EXAMPLE, offer=""), {})
    check("R7 render: an empty answer is an error", leftovers(t) == ["{{empty:icp:offer}}"], t)
    t = render("{{icp:sender.name}} {{icp:proof.0}} {{account_id}} {{lead:first_name|First}}", EXAMPLE, {})
    check("R8 render: dotted and list paths fill, runtime tokens stay", leftovers(t) == [] and "{{account_id}}" in t and "{{lead:" in t, t)
    t = render("{{field:Priority}}", EXAMPLE, {})
    check("R9 render: an unknown id is reported", leftovers(t) == ["{{field:Priority}}"])
    t = render('{"a": "{{icp:offer}}"}', dict(EXAMPLE, offer='He said "hi"'), {}, json_mode=True)
    check("R10 render: quotes stay valid JSON", json.loads(t)["a"] == 'He said "hi"')
    noproof = render(open(os.path.join(ROOT, "references", "templates", "agents", "writer-new_head.prompt.md")).read(), dict(EXAMPLE, proof=[]), {})
    check("R11 no proof given: prompts forbid proof points", "Use no proof points" in noproof and "180+" not in noproof)
    for f in sorted(os.listdir(os.path.join(ROOT, "references", "templates", "agents"))):
        t = render(open(os.path.join(ROOT, "references", "templates", "agents", f)).read(), EXAMPLE, {}, json_mode=f.endswith(".json"))
        if leftovers(t) or "\u2014" in t or "\u2013" in t:
            check(f"R12 {f} renders clean, no dashes", False, leftovers(t))
            break
    else:
        check("R12 every agent template renders clean, no dashes", True)


def leakage():
    print("\n== Cross-build leakage")
    sc = json.load(open(os.path.join(ROOT, "references", "templates", "workflows", "scoring.json")))
    fit = [n for n in sc["nodes"] if n["name"] == "Fit research"][0]
    inputs = sorted(fit["inputSchema"]["properties"])
    check("L1 fit research is a plain agent (not account context)", fit["agent"].get("plain") is True)
    check("L2 fit research inputs are an explicit CRM-only allowlist",
          inputs == ["about", "company_name", "country", "description", "domain", "employees", "industry", "revenue"], inputs)
    check("L3 every fit research input reads a CRM field by display name, none reads a prefixed field",
          all(v["sourcePath"].startswith("$.fields['{{name:") for v in fit["inputSchema"]["properties"].values())
          and not any(x in json.dumps(fit["inputSchema"]) for x in ("Rationale", "Tier", "Priority", "Warmth", "Play")))
    fp = render(open(os.path.join(ROOT, "references", "templates", "agents", "fit-research.prompt.md")).read(), EXAMPLE, {})
    check("L4 fit research prompt forbids other builds' scores", "Do not use or mention any score, tier, lane, play, rationale or other enrichment" in fp)
    for f in sorted(os.listdir(os.path.join(ROOT, "references", "templates", "agents"))):
        if f.startswith("writer-") and f.endswith(".md"):
            t = open(os.path.join(ROOT, "references", "templates", "agents", f)).read()
            if "Ignore every other field on the account" not in t or "never cite them, not even in why_now" not in t:
                check("L5 every writer prompt ignores other builds' fields", False, f)
                break
    else:
        check("L5 every writer prompt ignores other builds' fields", True)
    p1 = render(open(os.path.join(ROOT, "references", "templates", "agents", "p1-brief.prompt.md")).read(), EXAMPLE, {})
    check("L6 P1 brief reads only this build's own prefixed fields", "ABM Play" in p1 and "Ignore every other score" in p1)
    cc = load_code("copy_check.py", EXAMPLE, {"PLAY": "lost_proposal"})
    from check_copy import FALCONWELL
    r = cc.handler(Ctx(dict(FALCONWELL, why_now="The KIN scoring note marks Falconwell tier A.")))
    check("L7 a why-now citing another build's scoring note is Needs review", r["play_status"] == "Needs review" and "why now cites a scoring" in r["check_result"])
    r = cc.handler(Ctx(FALCONWELL))
    check("L8 'ABM program' and 'a priority' in real copy are not leaks", r["play_status"] == "Ready for sequence", r["check_result"])


def run_order():
    print("\n== Run order")
    import run_step
    in_crm = {1, 2, 3}
    check("O1 scoring refused for CRM accounts without warmth", run_step.needs_warmth_first([1, 2, 4], in_crm, {1: "", 2: None}) == [1, 2])
    check("O2 scoring allowed once warmth is written", run_step.needs_warmth_first([1, 2], in_crm, {1: "lost_revisit", 2: "engaged"}) == [])
    src = open(os.path.join(HERE, "run_step.py")).read()
    check("O4 --wait: since is taken before approving, each workflow listed once, runs deduped by id",
          src.index("since = state.now()") < src.index('clay("approvals", "approve"') and "seen[r[\"runId\"]] = r" in src
          and 'p["workflow"]: p["since"] for p in active' in src)
    check("O3 cold accounts (no CRM history) can be scored directly", run_step.needs_warmth_first([7, 8], in_crm, {}) == [])


def deal_people():
    print("\n== Deal contacts (B1)")
    deals = [{"properties": {"hs_object_id": "1", "dealname": "Old won", "closedate": "2025-01-01", "dealstage": "closedwon"}},
             {"properties": {"hs_object_id": "2", "dealname": "Lost one", "closedate": "2025-12-08", "dealstage": "1234567", "hs_is_closed": "true", "hs_is_closed_won": "false"}},
             {"properties": {"hs_object_id": "3", "dealname": "Open one", "closedate": "2026-08-31", "dealstage": "presentationscheduled"}}]
    pick = lambda play: load_code("pick_deal.py", EXAMPLE, {"PLAY": play}).handler(Ctx({"deals": deals}))["deal_id"]  # noqa: E731
    check("D1 lost proposal picks the closed-lost deal (custom stage id)", pick("lost_proposal") == "2")
    check("D2 stalled deal picks the open deal", pick("stalled_deal") == "3")
    check("D3 other plays pick the latest close date", pick("engaged") == "3")
    hd = lambda play: load_code("pick_deal.py", EXAMPLE, {"PLAY": play}).handler(Ctx({"deals": deals}))["has_deal"]  # noqa: E731
    check("D3b only lost_proposal and stalled_deal use the deal's people", (hd("lost_proposal"), hd("stalled_deal"), hd("champion_moved"), hd("engaged")) == (True, True, False, False))
    cm = render(open(os.path.join(ROOT, "references", "templates", "agents", "writer-champion_moved.prompt.md")).read(), EXAMPLE, {})
    check("D3c champion moved prompt has no deal-contact rule", "DEAL CONTACTS" not in cm)
    nd = load_code("pick_deal.py", EXAMPLE, {"PLAY": "engaged"}).handler(Ctx({"deals": None}))
    check("D4 no deals: empty id and has_deal false (never id 0)", nd["deal_id"] == "" and nd["has_deal"] is False, nd)
    pj0 = json.load(open(os.path.join(ROOT, "references", "templates", "workflows", "play.json")))
    dp = [n for n in pj0["nodes"] if n["name"] == "Read the deal's people in HubSpot"][0]
    check("D4b the deal-people lookup only runs on the 'Has a deal?' rule", dp["incomingEdges"] == [{"sourceNode": "{{node:Has a deal?}}", "ruleId": "has_deal"}])
    dc = load_code("deal_contacts.py", EXAMPLE).handler(Ctx({
        "contacts": [{"properties": {"firstname": "Mia", "lastname": "Castellano", "jobtitle": "Founder", "email": "Mia@Lanternwick.example", "hs_buying_role": "CHAMPION"}}],
        "people": [{"properties": {"firstname": "Mia", "lastname": "Castellano", "email": "mia@lanternwick.example"}},
                   {"properties": {"firstname": "Andre", "lastname": "Wilson"}}]}))
    check("D5 deal contacts listed with title, email and buying role", dc["deal_contacts"] == "Mia Castellano, Founder, mia@lanternwick.example, CHAMPION", dc)
    check("D6 account people from HubSpot as name|email", dc["account_people"].splitlines() == ["Mia Castellano|mia@lanternwick.example", "Andre Wilson|"])
    mk = [n for n in pj0["nodes"] if n["name"] == "Mark the chosen contact"][0]
    fc = [n for n in pj0["nodes"] if n["name"] == "Find the chosen person"][0]
    cc = [n for n in pj0["nodes"] if n["name"] == "Prepare and check the copy"][0]
    check("D6b the contact is marked with the Clay id found for the writer's email (checked first), not the agent's id",
          mk["inputSchema"]["properties"]["contact_id"]["sourceNodeId"] == "{{node:Prepare and check the copy}}"
          and fc["incomingEdges"] == [{"sourceNode": "{{node:Has an email?}}", "ruleId": "has_email"}]
          and cc["inputSchema"]["properties"]["chosen_id"]["sourceNodeId"] == "{{node:Chosen person checked}}")
    empty = load_code("deal_contacts.py", EXAMPLE).handler(Ctx({}))
    check("D7 nobody on the deal: plain marker, empty lists", empty["deal_contact_names"] == "" and "No one is linked" in empty["deal_contacts"])
    pj = json.load(open(os.path.join(ROOT, "references", "templates", "workflows", "play.json")))
    w = [n for n in pj["nodes"] if n["name"] == "Write the outreach"][0]
    check("D8 the writer gets deal_contacts as an explicit input", "deal_contacts" in w["inputSchema"]["properties"])
    pr = render(open(os.path.join(ROOT, "references", "templates", "agents", "writer-stalled_deal.prompt.md")).read(), EXAMPLE, {})  # a deal play
    check("D9 writer order: notes-named person, then DEAL CONTACTS, then fallback", "If they name no one, write to a person in DEAL CONTACTS" in pr)


def prompts():
    print("\n== Writer prompts")
    for f in sorted(os.listdir(os.path.join(ROOT, "references", "templates", "agents"))):
        if f.startswith("writer-") and f.endswith(".md"):
            t = render(open(os.path.join(ROOT, "references", "templates", "agents", f)).read(), EXAMPLE, {})
            ok = ('"took the slot"' in t and "An open condition that the email asks about" in t
                  and "Every sentence is complete; never open with a fragment" in t and "all lowercase, names included" in t
                  and "only when a note records a conversation" in t)
            if not ok:
                check("P1 every writer prompt has the banned list, the real-blocker rule and the complete-sentence rule", False, f)
                break
    else:
        check("P1 every writer prompt has the banned list, the real-blocker rule and the complete-sentence rule", True)


def main():
    crm_a()
    prompts()
    deal_people()
    run_order()
    leakage()
    crm_b()
    crm_c()
    batch_and_render()
    total = PASS[0] + len(FAIL)
    print(f"\n{PASS[0]}/{total} passed")
    if FAIL:
        print("FAILED: " + ", ".join(FAIL))
        sys.exit(1)


if __name__ == "__main__":
    main()
