#!/usr/bin/env python3
"""Local scenario tests for the scoring code. Must pass 100% before anything is built in Clay.

Usage:
  python3 scripts/test_scoring.py                      # example ICP (fixed base, includes the 13 gold scenarios)
  python3 scripts/test_scoring.py --icp my-icp.json    # also smoke-test the user's own ICP

Runs score.py, fit_rules.py and pick_warmest.py exactly as Clay runs them: handler(context) with
context.get_input(key). Standard library only, no network.
"""
import argparse
import importlib.util
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CODE = os.path.join(ROOT, "references", "templates", "code")
sys.path.insert(0, HERE)
from render import render  # noqa: E402


class Ctx:
    def __init__(self, d):
        self.d = d

    def get_input(self, k):
        return self.d.get(k)


def load(name, icp):
    text = render(open(os.path.join(CODE, name)).read(), icp, {})
    fd, path = tempfile.mkstemp(suffix=".py")
    with os.fdopen(fd, "w") as f:
        f.write(text)
    spec = importlib.util.spec_from_file_location(name[:-3] + "_t", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    os.unlink(path)
    return mod


def ago(days):
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def ahead(days, fmt="%Y-%m-%d"):
    return (datetime.now(timezone.utc) + timedelta(days=days)).strftime(fmt)


FAILS = []
PASSES = 0


def check(name, got, want):
    global PASSES
    bad = {k: (got.get(k), v) for k, v in want.items() if got.get(k) != v}
    if bad:
        FAILS.append(name)
        print(f"FAIL  {name}: " + "; ".join(f"{k} got {g!r} want {w!r}" for k, (g, w) in bad.items()))
    else:
        PASSES += 1
        print(f"ok    {name}")


def score_tests(icp):
    # The 13 gold scenarios run with every play allowed, as in the original build.
    m = load("score.py", dict(icp, plays=[]))
    base = dict(hq_region="US", revenue_band="above_floor", employee_band="core", segment="b2b_saas", competitor=False,
                consumer_business=False, pre_revenue_or_solo=False, fit_evidence="", last_signal="", last_signal_at="",
                crm_warmth="", cooldown_until="", customer=False, account_id=101)

    def run(over):
        return m.handler(Ctx({**base, **over}))

    # Gold table (gold-standard-templates.md 3.6). Lane names: Out -> P5, Review hold -> P4.
    gold = [
        ("G1 competitor agency", dict(competitor=True), dict(tier="Out", fit_score=100, warmth="cold", intent_score=0, priority="P5", play="")),
        ("G2 generic SaaS, nothing", dict(), dict(tier="A", fit_score=100, warmth="cold", intent_score=0, priority="Hold", play="")),
        ("G3 SaaS, new head 10d ago", dict(last_signal="new_head", last_signal_at=ago(10)), dict(tier="A", fit_score=100, warmth="cold", intent_score=53, priority="P2", play="new_head")),
        ("G4 SaaS, new head 40d ago", dict(last_signal="new_head", last_signal_at=ago(40)), dict(tier="A", fit_score=100, warmth="cold", intent_score=0, priority="Hold", play="")),
        ("G5 lost proposal, no signal", dict(crm_warmth="lost_proposal"), dict(tier="A", fit_score=100, warmth="lost_proposal", intent_score=0, priority="P3", play="")),
        ("G6 lost proposal + funding 5d", dict(crm_warmth="lost_proposal", last_signal="funding", last_signal_at=ago(5)), dict(tier="A", fit_score=100, warmth="lost_proposal", intent_score=50, priority="P1", play="lost_proposal")),
        ("G7 lost proposal + funding, revenue unknown", dict(crm_warmth="lost_proposal", last_signal="funding", last_signal_at=ago(5), revenue_band="unknown"), dict(tier="A", fit_score=100, warmth="lost_proposal", intent_score=50, priority="P2", play="lost_proposal")),
        ("G8 referral, PE firm, Western Europe", dict(segment="established_b2b_or_pe", hq_region="Western Europe", crm_warmth="referral"), dict(tier="B", fit_score=76, warmth="referral", intent_score=0, priority="P1", play="referral")),
        ("G9 agency segment page today", dict(segment="creative_or_staffing_agency", last_signal="site_segment_page:agencies", last_signal_at=ago(0)), dict(tier="A", fit_score=95, warmth="site_segment_page", intent_score=60, priority="P2", play="site_segment_page")),
        ("G10 HQ unknown", dict(hq_region="Unknown"), dict(tier="Review", fit_score=80, warmth="cold", intent_score=0, priority="P4", play="")),
        ("G11 B2C", dict(consumer_business=True), dict(tier="Out", fit_score=100, warmth="cold", intent_score=0, priority="P5", play="")),
        ("G12 in cooldown, champion moved", dict(crm_warmth="champion_moved", cooldown_until=ahead(20)), dict(tier="A", fit_score=100, warmth="champion_moved", intent_score=0, priority="Hold", play="")),
        ("G13 over 500, stalled deal", dict(employee_band="large", crm_warmth="stalled_deal"), dict(tier="A", fit_score=85, warmth="stalled_deal", intent_score=0, priority="P2", play="stalled_deal")),
    ]
    for name, over, want in gold:
        check(name, run(over), want)

    # Extra gold scenarios (3.6, second table). Base: tier A agency, US, core size, revenue above the floor.
    ag = dict(segment="creative_or_staffing_agency")
    extra = [
        ("X1 pre-hire 6 days ago, cold", dict(ag, last_signal="pre_hire", last_signal_at=ago(6)), dict(tier="A", priority="P2", play="pre_hire", intent_score=56)),
        ("X2 lost proposal + new head 6 days ago", dict(ag, crm_warmth="lost_proposal", last_signal="new_head", last_signal_at=ago(6)), dict(tier="A", priority="P1", play="lost_proposal", intent_score=64)),
        ("X3 stalled, no signal", dict(ag, crm_warmth="stalled_deal"), dict(tier="A", priority="P2", play="stalled_deal")),
        ("X4 customer + referral", dict(ag, crm_warmth="referral", customer=True), dict(tier="A", priority="Customer", play="")),
        ("X5 cold, nothing (SaaS)", dict(), dict(tier="A", priority="Hold")),
        ("X6 lost_revisit, no signal", dict(ag, crm_warmth="lost_revisit"), dict(tier="A", priority="P2", play="lost_proposal")),
        ("X7 B (W. Europe PE), lost_revisit", dict(segment="established_b2b_or_pe", hq_region="Western Europe", crm_warmth="lost_revisit"), dict(tier="B", priority="P2", play="lost_proposal")),
        ("X8 lost_revisit + fresh new head", dict(ag, crm_warmth="lost_revisit", last_signal="new_head", last_signal_at=ago(3)), dict(tier="A", priority="P1", play="lost_proposal")),
        ("X9 plain lost, no signal", dict(ag, crm_warmth="lost_proposal"), dict(tier="A", priority="P3", play="")),
        ("X10 lost_revisit, customer", dict(ag, crm_warmth="lost_revisit", customer=True), dict(tier="A", priority="Customer", play="")),
        ("X11 B2C, lost_revisit", dict(ag, crm_warmth="lost_revisit", consumer_business=True), dict(tier="Out", priority="P5", play="")),
        ("X12 stalled (regression)", dict(crm_warmth="stalled_deal"), dict(tier="A", priority="P2", play="stalled_deal")),
    ]
    for name, over, want in extra:
        r = run(over)
        check(name, r, want)
    r = run(dict(ag, crm_warmth="lost_revisit"))
    check("X6b revisit rationale", {"ok": "Revisit window open" in r["rationale"] and r["rationale"].startswith("Tier A (Agency and staffing owners, fit 95). Warmth lost_revisit, intent 0. P2 · lost_proposal.")}, {"ok": True})

    # Edge cases added for the public skill.
    edge = [
        ("E1 small, revenue unknown -> gate", dict(employee_band="small", revenue_band="unknown"), dict(tier="Out", priority="P5")),
        ("E2 small, revenue above floor -> fits (tier B)", dict(employee_band="small", crm_warmth="stalled_deal"), dict(tier="B", fit_score=80, priority="P3")),
        ("E3 revenue below floor", dict(revenue_band="below_floor", crm_warmth="referral"), dict(tier="Out", priority="P5", play="")),
        ("E4 outside regions", dict(hq_region="Other"), dict(tier="Out", priority="P5")),
        ("E5 no ICP line -> review", dict(segment="other"), dict(tier="Review", fit_score=0, priority="P4")),
        ("E6 pre-revenue", dict(pre_revenue_or_solo=True), dict(tier="Out", priority="P5")),
        ("E7 tier B warm only -> P3", dict(segment="established_b2b_or_pe", hq_region="Western Europe", crm_warmth="stalled_deal"), dict(tier="B", fit_score=76, priority="P3", play="")),
        ("E8 tier B warm + fresh -> P2", dict(segment="established_b2b_or_pe", hq_region="Western Europe", crm_warmth="stalled_deal", last_signal="funding", last_signal_at=ago(1)), dict(tier="B", priority="P2", play="stalled_deal")),
        ("E9 tier C cold -> P5", dict(segment="established_b2b_or_pe", hq_region="Western Europe", employee_band="large"), dict(tier="C", fit_score=64, priority="P5")),
        ("E10 tier C warm only -> Hold", dict(segment="established_b2b_or_pe", hq_region="Western Europe", employee_band="large", crm_warmth="engaged"), dict(tier="C", priority="Hold")),
        ("E11 tier C revisit stays out of P2", dict(segment="established_b2b_or_pe", hq_region="Western Europe", employee_band="large", crm_warmth="lost_revisit"), dict(tier="C", priority="Hold", play="")),
        ("E12 referral on tier C is P1", dict(segment="established_b2b_or_pe", hq_region="Western Europe", employee_band="large", crm_warmth="referral"), dict(tier="C", priority="P1", play="referral")),
        ("E13 cooldown in the past is ignored", dict(crm_warmth="stalled_deal", cooldown_until=ago(2)), dict(priority="P2", play="stalled_deal")),
        ("E14 cooldown as full ISO timestamp", dict(crm_warmth="stalled_deal", cooldown_until=ahead(5, "%Y-%m-%dT%H:%M:%SZ")), dict(priority="Hold", play="")),
        ("E15 naive date without time", dict(last_signal="new_head", last_signal_at=ago(0)[:10]), dict(priority="P2", play="new_head")),
        ("E16 bad date string", dict(last_signal="new_head", last_signal_at="not a date"), dict(intent_score=0, priority="Hold")),
        ("E17 unknown warmth value treated as cold", dict(crm_warmth="hot"), dict(warmth="cold", priority="Hold")),
        ("E18 engaged A -> P2 engaged", dict(crm_warmth="engaged"), dict(priority="P2", play="engaged")),
        ("E19 champion moved A -> P2", dict(crm_warmth="champion_moved"), dict(priority="P2", play="champion_moved")),
        ("E20 site visit counted once", dict(last_signal="site_late_stage", last_signal_at=ago(0)), dict(warmth="site_late_stage", priority="P1", play="site_late_stage")),
        ("E21 inputs all empty", dict(hq_region="", revenue_band="", employee_band="", segment=""), dict(tier="Review", priority="P4")),
        ("E22 booleans as text", dict(competitor="true"), dict(tier="Out")),
        ("E23 account id passes through", dict(), dict(account_id=101, rescore=False)),
    ]
    for name, over, want in edge:
        check(name, run(over), want)

    # M4 cooldown: a draft in flight keeps its lane and play; referrals never wait.
    cd = ahead(10)
    check("M4a P2 in cooldown keeps P2 and its play (stays in its sequence)",
          run(dict(crm_warmth="stalled_deal", cooldown_until=cd, current_priority="P2", current_play="stalled_deal")), dict(priority="P2", play="stalled_deal"))
    check("M4b warmth and intent still update in cooldown",
          run(dict(crm_warmth="lost_revisit", last_signal="new_head", last_signal_at=ago(1), cooldown_until=cd, current_priority="P2", current_play="lost_proposal")),
          dict(priority="P2", play="lost_proposal", warmth="lost_revisit", intent_score=77))
    check("M4c referral in cooldown is still P1", run(dict(crm_warmth="referral", cooldown_until=cd, current_priority="P2", current_play="engaged")), dict(priority="P1", play="referral"))
    check("M4d new P2 inside a hold (no current play) waits", run(dict(crm_warmth="stalled_deal", cooldown_until=cd)), dict(priority="Hold", play=""))
    # Only picked plays get a P2 lane; an unpicked play falls to nurture. P1 routes still alert.
    m2 = load("score.py", dict(icp, plays=["lost_proposal", "stalled_deal"]))
    r = m2.handler(Ctx({**base, "crm_warmth": "engaged"}))
    check("P1 unpicked play -> P3", r, dict(priority="P3", play=""))
    r = m2.handler(Ctx({**base, "crm_warmth": "lost_revisit"}))
    check("P2 picked play stays P2", r, dict(priority="P2", play="lost_proposal"))
    r = m2.handler(Ctx({**base, "crm_warmth": "referral"}))
    check("P3 referral still P1 when not picked", r, dict(priority="P1", play="referral"))

    # Every result is in exactly one lane, and never carries an em or en dash.
    lanes = {"P1", "P2", "P3", "P4", "P5", "Hold", "Customer"}
    ok = True
    for name, over, _ in gold + extra + edge:
        r = run(over)
        if r["priority"] not in lanes or ("\u2014" in r["rationale"] or "\u2013" in r["rationale"]):
            ok = False
        if (r["play"] != "") != (r["priority"] in ("P1", "P2")):
            ok = False
    check("Q1 one lane per account, play only on P1/P2, no dashes", {"ok": ok}, {"ok": True})


def fit_tests(icp):
    m = load("fit_rules.py", icp)
    run = lambda d: m.handler(Ctx(d))  # noqa: E731
    check("F1 Falconwell-like SaaS, US, 40 people, $3M",
          run(dict(industry="Computer Software", country="United States", employees=40, revenue=3000000)),
          dict(segment="b2b_saas", hq_region="US", employee_band="core", revenue_band="above_floor", needs_research=False, competitor=False, consumer_business=False))
    check("F2 revenue as text $2.5M, batch path", run(dict(industry="STAFFING_AND_RECRUITING", country="uk", employees="120", revenue_batch="$2.5M")),
          dict(segment="creative_or_staffing_agency", hq_region="Western Europe", revenue_band="above_floor"))
    check("F3 B2C industry", run(dict(industry="RETAIL", country="US", employees=50, revenue=5e6)), dict(consumer_business=True))
    check("F4 competitor words in a marketing agency", run(dict(industry="Marketing & Advertising", country="US", employees=20, revenue=2e6, description="We run cold email and appointment setting.")), dict(competitor=True))
    check("F5 competitor words outside the competitor industries", run(dict(industry="Computer Software", country="US", employees=20, revenue=2e6, description="Our cold email tool")), dict(competitor=False))
    check("F6 no country -> research", run(dict(industry="Computer Software", employees=20, revenue=2e6)), dict(hq_region="Unknown", needs_research=True))
    check("F7 no size and no revenue -> research", run(dict(industry="Computer Software", country="US")), dict(needs_research=True, employee_band="unknown", revenue_band="unknown"))
    check("F8 band edges 9/10/500/501", {
        "a": run(dict(employees=9))["employee_band"], "b": run(dict(employees=10))["employee_band"],
        "c": run(dict(employees=500))["employee_band"], "d": run(dict(employees=501))["employee_band"]},
        dict(a="small", b="core", c="core", d="large"))
    check("F9 revenue 0 is pre-revenue", run(dict(revenue=0)), dict(pre_revenue_or_solo=True, revenue_band="below_floor"))
    check("F10 customer lifecycle", run(dict(lifecycle="Customer")), dict(customer=True))
    check("F11 other country", run(dict(country="Brazil")), dict(hq_region="Other"))
    check("F14 revenue as a range text (Audiences 'Annual revenue range')", run(dict(revenue="10M-25M")), dict(revenue_band="above_floor"))
    check("F15 revenue range under the floor", run(dict(revenue="500K-900K")), dict(revenue_band="below_floor"))
    rv = [("1,000,000-5,000,000", (1e6, 5e6)), ("1-10M", (1e6, 1e7)), ("$1M-$5M", (1e6, 5e6)), ("1M to 5M", (1e6, 5e6)),
          ("Over 10M", (1e7, float("inf"))), ("10M+", (1e7, float("inf"))), ("2.5M", (2.5e6, 2.5e6)), ("890000", (8.9e5, 8.9e5)),
          (4720000, (4.72e6, 4.72e6)), ("1.5B", (1.5e9, 1.5e9)), ("$500K - $900K", (5e5, 9e5)), ("junk", None), ("", None),
          (None, None), ("N/A", None), ("1-2-3M", None)]
    bad = [(v, m.parse_revenue(v), want) for v, want in rv if m.parse_revenue(v) != want]
    check("F16 revenue parser: ranges, commas, units on one side, over, single, junk", {"bad": bad}, {"bad": []})
    under = m.parse_revenue("Under 1M")
    check("F17 'Under 1M' is below a $1M floor", {"band": run(dict(revenue="Under 1M"))["revenue_band"], "lo": under[0]}, {"band": "below_floor", "lo": 0.0})
    check("F18 never $1: '1,000,000-5,000,000' passes the floor and keeps its text",
          {"band": run(dict(revenue="1,000,000-5,000,000"))["revenue_band"], "text": "revenue $1M to $5M," in run(dict(revenue="1,000,000-5,000,000"))["fit_evidence"]},
          {"band": "above_floor", "text": True})
    m2 = load("fit_rules.py", dict(icp, revenue_floor=2000000))
    check("F19 a $1M-5M range passes a $2M floor (upper bound)", m2.handler(Ctx(dict(revenue="$1M-$5M"))), dict(revenue_band="above_floor"))
    check("F20 a $500K-1.5M range fails a $2M floor", m2.handler(Ctx(dict(revenue="500K-1.5M"))), dict(revenue_band="below_floor"))
    check("F21 junk revenue is unknown, not $1, and says so", run(dict(revenue="call us")), dict(revenue_band="unknown"))
    check("F21b m16: a single value shows as $6M, no raw quotes", {"ok": "revenue $6M," in run(dict(revenue="6000000"))["fit_evidence"]}, {"ok": True})
    s = load("score.py", icp)
    f = run(dict(industry="Computer Software", country="United States", employees=40, revenue="1-10M"))
    r = s.handler(Ctx({**f, "crm_warmth": "lost_revisit"}))
    check("F22 '1-10M' end to end: tier A, P2, rationale shows $1M to $10M", {"tier": r["tier"], "priority": r["priority"], "text": "revenue $1M to $10M" in r["rationale"] and "'" not in r["rationale"]},
          {"tier": "A", "priority": "P2", "text": True})
    import audit
    check("F23 audit uses the same parser as the code node", {"bands": [audit.revenue_band(v) for v in ("1-10M", "junk", "Under 1M", "Over 300M")]},
          {"bands": ["$1M-$10M", "unknown", "under $1M", "$250M+"]})
    check("F12 unknown industry -> other", run(dict(industry="Farming", country="US", employees=20, revenue=2e6)), dict(segment="other", needs_research=False))

    # End to end: fit rules feed score, as the scoring workflow wires them.
    s = load("score.py", icp)
    f = run(dict(industry="Computer Software", country="United States", employees=40, revenue=3000000))
    r = s.handler(Ctx({**f, "crm_warmth": "lost_revisit", "account_id": 7}))
    check("F13 fit rules -> score (revisit SaaS)", r, dict(tier="A", priority="P2", play="lost_proposal"))


def warmth_tests():
    m = load("pick_warmest.py", {})
    run = lambda d: m.handler(Ctx(dict(account_id=5, **d)))  # noqa: E731
    check("W1 lost on a cold account", run(dict(from_lost=5)), dict(crm_warmth="lost_proposal", warmer=True))
    check("W2 engaged never downgrades lost_proposal", run(dict(from_engaged=5, current_warmth="lost_proposal")), dict(crm_warmth="lost_proposal", warmer=False))
    check("W3 revisit beats lost", run(dict(from_revisit=5, current_warmth="lost_proposal")), dict(crm_warmth="lost_revisit", warmer=True))
    check("W4 lost never downgrades revisit", run(dict(from_lost=5, current_warmth="lost_revisit")), dict(crm_warmth="lost_revisit", warmer=False))
    check("W5 referral stays above revisit", run(dict(from_revisit=5, current_warmth="referral")), dict(crm_warmth="referral", warmer=False))
    check("W6 nothing fired", run(dict()), dict(warmer=False))


def smoke(icp_path):
    icp = json.load(open(icp_path))
    s = load("score.py", icp)
    f = load("fit_rules.py", icp)
    seg = icp["segments"][0]["key"]
    reg = icp["regions"][0]["name"]
    r = s.handler(Ctx(dict(hq_region=reg, revenue_band="above_floor", employee_band="core", segment=seg, crm_warmth="lost_revisit")))
    check(f"S1 {icp_path}: first line, first region, revisit -> P2 lost_proposal", r,
          dict(tier="A" if r["fit_score"] >= icp.get("tiers", {"A": 85})["A"] else r["tier"], priority="P2" if r["tier"] in ("A", "B") else r["priority"]))
    out = f.handler(Ctx(dict(industry=(icp["segments"][0].get("industries") or ["X"])[0], country=icp["regions"][0]["countries"][0],
                             employees=icp["employees"]["min"], revenue=icp["revenue_floor"])))
    check(f"S2 {icp_path}: fit rules read the user's ICP", out, dict(segment=seg, hq_region=reg, employee_band="core", revenue_band="above_floor"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--icp", help="also smoke-test this icp.json")
    a = ap.parse_args()
    example = json.load(open(os.path.join(ROOT, "references", "templates", "icp.example.json")))
    score_tests(example)
    fit_tests(example)
    warmth_tests()
    if a.icp:
        smoke(a.icp)
    total = PASSES + len(FAILS)
    print(f"\n{PASSES}/{total} passed")
    if FAILS:
        print("FAILED: " + ", ".join(FAILS))
        sys.exit(1)


if __name__ == "__main__":
    main()
