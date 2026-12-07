#!/usr/bin/env python3
"""Local copy check: the same rules as references/templates/code/copy_check.py, run before anything goes to Clay.

Usage:
  python3 scripts/check_copy.py                          # self-test: gold emails pass, known-bad emails fail
  python3 scripts/check_copy.py --icp icp.json --play lost_proposal --draft draft.json
      draft.json holds the writer agent's fields: subject, para_1..3, email2_p1, email2_p2,
      best_contact_name, best_contact_id, risk_flags, ...  Prints word counts, status and every finding.
"""
import argparse
import importlib.util
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from render import render  # noqa: E402


class Ctx:
    def __init__(self, d):
        self.d = d

    def get_input(self, k):
        return self.d.get(k)


def load(icp, play):
    text = render(open(os.path.join(ROOT, "references", "templates", "code", "copy_check.py")).read(), icp, {"PLAY": play})
    fd, path = tempfile.mkstemp(suffix=".py")
    with os.fdopen(fd, "w") as f:
        f.write(text)
    spec = importlib.util.spec_from_file_location("copy_check_t", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    os.unlink(path)
    return mod


# Gold standard: Falconwell, Lost proposal play (made-up demo company). Email 1 is 61 words, email 2 is 42.
FALCONWELL = {
    "account_id": 1, "play": "lost_proposal", "company": "Falconwell",
    "best_contact_name": "Amelia Osborne", "best_contact_title": "CEO", "best_contact_id": "3328135906",
    "best_contact_email": "amelia@falconwell.example", "channel": "email",
    "contact_reason": "The closed lost note names Amelia Osborne as the decision maker who set the June revisit.",
    "why_now": "The closed lost note (2025-12-08) said ask again after June; it is now past June 2026.",
    "subject": "abm program",
    "para_1": "Back in December, Falconwell put the ABM program on hold while the board focused on getting profitable. That made sense, and we left it there.",
    "para_2": "We're past the June you mentioned. Assuming client concentration still worries you, I'd show what the plan looks like now, built so pipeline doesn't lean on a few clients.",
    "para_3": "Is profitability where the board wanted it?",
    "email2_p1": "You liked that the setup took three weeks and that we would work inside Salesforce. That can start small: one channel, working the accounts already in your CRM, on the tools you already run.",
    "email2_p2": "Would 15 minutes, no commitment, fit this quarter?",
    "linkedin_note": "Back in December, the ABM program went on hold while the board focused on profitability. We're past the June you mentioned. Worth a fresh look?",
    "risk_flags": "none",
    "account_people": "Amelia Osborne|amelia@falconwell.example\nRavi Patel|ravi@falconwell.example",
    "chosen_id": "3328174229", "chosen_name": "Amelia Osborne", "people_source": "crm",
    "crm_notes": "Closed lost debrief . ABM program . Amelia Osborne (CEO). Why we lost: the board wants profitability first.",
}


def bad(**over):
    return dict(FALCONWELL, **over)


CASES = [
    # (name, play, draft, expected status, finding that must appear or None)
    ("gold Falconwell lost proposal", "lost_proposal", FALCONWELL, "Ready for sequence", None),
    ("gold Falconwell with proof in email 2", "lost_proposal",
     bad(email2_p1="You liked the three-week setup inside Salesforce. That can start with one channel on the accounts already in your CRM. We've built 180+ GTM systems that have generated $18M+ in client revenue."),
     "Ready for sequence", None),
    ("by default a quoted result is an unverified number", "lost_proposal",
     bad(email2_p1="You liked the three-week setup inside Salesforce. That can start with one channel on the accounts already in your CRM. We've built 180+ GTM systems that have generated $18M+ in client revenue."),
     "Needs review", "unverified number"),
    ("B1 deal has Mia linked, draft goes to Andre (not in notes)", "stalled_deal",
     bad(best_contact_name="Andre Wilson", best_contact_id="3328174099", deal_contact_names="Mia Castellano",
         deal_contact_emails="mia@lanternwick.example", crm_notes="Demo rescheduled twice.",
         best_contact_email="andre@lanternwick.example",
         account_people="Mia Castellano|mia@lanternwick.example\nAndre Wilson|andre@lanternwick.example"),
     "Needs review", "linked to the deal"),
    ("B1 deal contact chosen: Ready", "stalled_deal",
     bad(best_contact_name="Mia Castellano", chosen_name="Mia Castellano", best_contact_id="3328174012", best_contact_email="mia@lanternwick.example",
         deal_contact_names="Mia Castellano", deal_contact_emails="mia@lanternwick.example", crm_notes="Demo rescheduled twice.",
         account_people="Mia Castellano|mia@lanternwick.example"), "Ready for sequence", None),
    ("B1 notes name someone else than the deal: notes win", "lost_proposal",
     bad(deal_contact_names="Ravi Patel", deal_contact_emails="ravi@falconwell.example",
         crm_notes="Closed lost debrief . ABM program . Amelia Osborne (CEO)"), "Ready for sequence", None),
    ("fix 2: a contact whose email is not on the account", "lost_proposal",
     bad(account_people="Someone Else|x@y.example"), "Needs review", "not one of this account's people"),
    ("B3: HubSpot has no emails, Clay person found by email with the same name: Ready", "lost_proposal",
     bad(account_people="Amelia Osborne|\nRavi Patel|"), "Ready for sequence", None),
    ("B3: the email belongs to a different Clay person (forged email)", "lost_proposal",
     bad(chosen_name="Paul Dekker"), "Needs review", "does not match the Clay person with that email"),
    ("B3: no Clay person has that email", "lost_proposal", bad(chosen_id="", chosen_name=""), "Needs review", "no Clay person has that email"),
    ("B3: another company's person (name not on this account)", "lost_proposal",
     bad(best_contact_name="Paul Dekker", chosen_name="Paul Dekker", account_people="Amelia Osborne|\nRavi Patel|"), "Needs review", "not one of this account's people"),
    ("fix 2: no people found for the account is never skipped", "lost_proposal", bad(account_people=""), "Needs review", "no people found"),
    ("fix 2: notes name an account person, draft goes to another", "lost_proposal",
     bad(best_contact_name="Ravi Patel", best_contact_email="ravi@falconwell.example"), "Needs review", "the notes name Amelia"),
    ("addendum: champion moved ignores a deal person", "champion_moved",
     bad(deal_contact_names="Ravi Patel", deal_contact_emails="ravi@falconwell.example"), "Ready for sequence", None),
    ("M9 Sundial: notes name Olivia by first name, draft to James", "lost_proposal",
     bad(best_contact_name="James Whitmore", best_contact_email="james@sundial.example", deal_contact_names="James Whitmore|Olivia Hartley",
         deal_contact_emails="james@sundial.example|olivia@sundial.example", crm_notes="Olivia is bought in. Waiting on the board to approve budget.",
         account_people="James Whitmore|james@sundial.example\nOlivia Hartley|olivia@sundial.example"), "Needs review", "the notes name Olivia"),
    ("M9 Sundial: draft to Olivia is Ready", "lost_proposal",
     bad(best_contact_name="Olivia Hartley", chosen_name="Olivia Hartley", best_contact_email="olivia@sundial.example", deal_contact_names="James Whitmore|Olivia Hartley",
         deal_contact_emails="james@sundial.example|olivia@sundial.example", crm_notes="Olivia is bought in. Waiting on the board to approve budget.",
         account_people="James Whitmore|james@sundial.example\nOlivia Hartley|olivia@sundial.example"), "Ready for sequence", None),
    ("M9 Fernhollow: Dana named, draft to Dana is Ready", "lost_proposal",
     bad(best_contact_name="Dana Reyes", chosen_name="Dana Reyes", best_contact_email="dana@fernhollow.example", crm_notes="Dana loved the case studies. Budget frozen until Q4.",
         account_people="Dana Reyes|dana@fernhollow.example\nJordan Lee|jordan@fernhollow.example"), "Ready for sequence", None),
    ("M9 Fernhollow: Dana named, draft to Jordan", "lost_proposal",
     bad(best_contact_name="Jordan Lee", best_contact_email="jordan@fernhollow.example", crm_notes="Dana loved the case studies. Budget frozen until Q4.",
         account_people="Dana Reyes|dana@fernhollow.example\nJordan Lee|jordan@fernhollow.example"), "Needs review", "the notes name Dana"),
    ("named: 'will' in the notes is not Will Grant", "lost_proposal",
     bad(crm_notes="We will revisit in the spring. The board wants profitability first.",
         account_people="Amelia Osborne|amelia@falconwell.example\nWill Grant|will@falconwell.example"),
     "Ready for sequence", None),
    ("other CRM: no CRM people, Clay confirms the writer's pick (its id is the Clay id for that email): Ready", "lost_proposal",
     bad(account_people="", people_source="clay", best_contact_id="3328174229", deal_contact_names="", deal_contact_emails="",
         crm_notes="No notes were read for this company. Use its record: its deals, contacts and fields."), "Ready for sequence", None),
    ("other CRM: the writer's id is not the Clay id for that email", "lost_proposal",
     bad(account_people="", people_source="clay", best_contact_id="3328135906"), "Needs review", "could not confirm the contact"),
    ("other CRM: no Clay person has that email", "lost_proposal",
     bad(account_people="", people_source="clay", best_contact_id="3328174229", chosen_id="", chosen_name=""), "Needs review", "no Clay person has that email"),
    ("other CRM: the Clay person's name differs", "lost_proposal",
     bad(account_people="", people_source="clay", best_contact_id="3328174229", chosen_name="Paul Dekker"), "Needs review", "does not match the Clay person"),
    ("Salesforce read, no contacts on the account: still Needs review", "lost_proposal",
     bad(account_people="", people_source="crm"), "Needs review", "no people found"),
    ("Salesforce: the draft names where the facts came from", "lost_proposal",
     bad(para_1="Your Salesforce record shows Falconwell put the ABM program on hold in December while the board focused on getting profitable."), "Needs review", "salesforce record"),
    ("fix 1: no deal is normal (empty deal contacts)", "engaged", bad(deal_contact_names="", deal_contact_emails=""), "Ready for sequence", None),
    ("Ledgerwick: risk flag cites another build's cooldown", "engaged",
     bad(risk_flags="KIN Cooldown Until is set to 2026-12-01, so the account is on hold."), "Needs review", "risk flag cites a scoring"),
    ("m15 stock line: took the slot", "stalled_deal", bad(para_2="Something else probably took the slot after the board focused on getting profitable, and the June date you set has now passed."), "Needs review", "took the slot"),
    ("m18 'tracking' as a CRM fact is fine", "lost_proposal",
     bad(para_2="We're past the June you mentioned. Assuming client tracking still sits in spreadsheets, I'd show what the plan looks like now, built so pipeline doesn't lean on a few clients."),
     "Ready for sequence", None),
    ("m18 'we tracked' is still banned", "lost_proposal", bad(para_3="We tracked your visits, is profitability there?"), "Needs review", "we tracked"),
    ("M11 Copperleaf R4: email 2 repeats email 1", "engaged",
     bad(subject="q1 outbound copperleaf",
         para_1="Your reply to our newsletter saying you need this for Q1.",
         para_2="At Copperleaf, one person runs new business through RFPs while client tracking sits in spreadsheets across an 18-person studio. That usually means the pipeline lives in one head. We build and run the outbound system that replaces it.",
         para_3="Is getting Q1 outbound sorted live for you now?",
         email2_p1="Your reply to our newsletter saying Copperleaf needs this for Q1 matters because one person runs new business through RFPs while client tracking sits in spreadsheets across an 18-person studio. That leaves little room for building pipeline outside RFP cycles.",
         email2_p2="How does your team handle outbound today?"), "Needs review", "repeats email 1"),
    ("M11 Falconwell R4 pair stays Ready", "lost_proposal",
     bad(para_1="Falconwell put the ABM program on hold in December, when the board asked for profitability before any new vendor spend, and the proposal itself was not the problem.",
         para_2="It is now past the June you asked me to come back by. If revenue still sits mostly with three clients, as it did when we spoke, I can show what the plan would look like now.",
         para_3="Is the profitability target the board set now met?",
         email2_p1="When we spoke, the three-week setup and working inside Salesforce were the parts that made sense to you. The smallest start is that same quick setup on Salesforce and HubSpot sequences, one channel first.",
         email2_p2="Fifteen minutes for a look whenever your board timing suits?"), "Ready for sequence", None),
    ("m20 subject must be all lowercase", "lost_proposal", bad(subject="ABM program"), "Needs review", "subject not all lowercase"),
    ("banned: deal stage talk", "stalled_deal", bad(para_2="Your deal stage still shows the demo as the last open step, and the board focused on getting profitable since then, so that slot moved."), "Needs review", "deal stage"),
    ("leaked instruction and guarantee (Fernhollow v1)", "lost_proposal",
     bad(para_2="No re-pitch: the short version is still the same system, with money back if you don't like the build in the first three weeks."),
     "Needs review", "banned phrase"),
    ("invented discount (Quorvale v1)", "stalled_deal", bad(para_2="We can offer a reduced rate if you restart this quarter, so the start date can move around your planning."), "Needs review", "reduced rate"),
    ("em dash", "lost_proposal", bad(para_1="Back in December, Falconwell put the ABM program on hold \u2014 the board focused on getting profitable. That made sense, and we left it there."), "Needs review", "dash"),
    ("starts with their name", "lost_proposal", bad(para_1="Amelia, back in December Falconwell put the ABM program on hold while the board focused on getting profitable. That made sense, and we left it there."), "Needs review", "starts with their name"),
    ("unverified number", "lost_proposal", bad(email2_p1="Teams like yours grew pipeline 37% once the setup took three weeks inside Salesforce. That can start small: one channel, working the accounts already in your CRM."), "Needs review", "unverified number"),
    ("proof rephrased", "lost_proposal", bad(email2_p1="You liked the three-week setup inside Salesforce. Since June, our systems have driven $18M+ in client revenue from 180+ GTM systems built, starting with one channel."), "Needs review", "proof not word for word"),
    ("proof in lost proposal email 1", "lost_proposal", bad(para_2="We're past the June you mentioned. We've built 180+ GTM systems that have generated $18M+ in client revenue. I'd show what the plan looks like now for Falconwell."), "Needs review", "proof point not allowed"),
    ("names the notes", "champion_moved", bad(para_1="The notes say Falconwell put the ABM program on hold in December while the board focused on getting profitable, and we left it there for now."), "Needs review", "the notes"),
    ("says the record shows", "engaged", bad(email2_p1="The record shows you liked the three-week setup inside Salesforce. That can start small: one channel, working the accounts already in your CRM, on the tools you already run."), "Needs review", "the record shows"),
    ("mentions a website visit", "site_segment_page", bad(para_1="You visited our pricing page last week, so Falconwell might be looking at the ABM program again now that the board is focused on growth."), "Needs review", "visited our"),
    ("email 1 too short", "lost_proposal", bad(para_1="ABM program on hold since December.", para_2="We're past June."), "Needs review", "under 55"),
    ("email 1 too long", "lost_proposal", bad(para_2=FALCONWELL["para_2"] + " " + FALCONWELL["para_2"] + " " + FALCONWELL["para_2"]), "Needs review", "over 90"),
    ("email 2 too short", "lost_proposal", bad(email2_p1="Start small with one channel."), "Needs review", "under 30"),
    ("email 2 refers to email 1", "lost_proposal", bad(email2_p2="As mentioned in my last email, would 15 minutes fit?"), "Needs review", "last email"),
    ("email 2 greeting", "lost_proposal", bad(email2_p1="Hi Amelia, you liked that the setup took three weeks and that we would work inside Salesforce. That can start small: one channel, working the accounts already in your CRM."), "Needs review", "greeting"),
    ("link", "lost_proposal", bad(para_3="Is profitability there yet? See https://example.com"), "Needs review", "link"),
    ("exclamation", "lost_proposal", bad(para_3="Is profitability where the board wanted it now!"), "Needs review", "exclamation"),
    ("two paragraphs only", "lost_proposal", bad(para_3=""), "Needs review", "3 paragraphs"),
    ("risk flag set", "lost_proposal", bad(risk_flags="A different person blocks the deal."), "Needs review", "different person"),
    ("no email for the contact", "lost_proposal", bad(best_contact_email=""), "Needs review", "no email for the contact"),
    ("long subject", "lost_proposal", bad(subject="about the abm program we discussed"), "Needs review", "subject over 5"),
    ("opens with I", "lost_proposal", bad(para_1="I know Falconwell put the ABM program on hold in December while the board focused on getting profitable, and we left it there."), "Needs review", "opens with I"),
    ("why now cites another build's scoring note", "lost_proposal", bad(why_now="The KIN scoring note says Falconwell is tier A and warm."), "Needs review", "why now cites a scoring"),
    ("email mentions a score", "lost_proposal", bad(para_3="Is your fit score where the board wanted it?"), "Needs review", "mentions scoring"),
    ("mentions Clay", "lost_proposal", bad(email2_p1="You liked the three-week setup inside Salesforce. In Clay we could start small: one channel, working the accounts already in your CRM, on the tools you already run."), "Needs review", "in clay"),
]


def self_test(icp):
    fails = 0
    for name, play, draft, want, finding in CASES:
        m = load(dict(icp, use_proof=True) if "proof" in name else icp, play)
        r = m.handler(Ctx(draft))
        ok = r["play_status"] == want and (finding is None or finding.lower() in r["check_result"].lower())
        fails += not ok
        print(f"{'ok  ' if ok else 'FAIL'}  {name}: {r['play_status']} ({r['word_count']}/{r['word_count_email2']} words)"
              + ("" if ok else f" -> {r['check_result']}"))
    m = load(icp, "lost_proposal")
    r = m.handler(Ctx(FALCONWELL))
    gold_counts = (r["word_count"], r["word_count_email2"]) == (61, 42)
    fails += not gold_counts
    print(f"{'ok  ' if gold_counts else 'FAIL'}  Falconwell word counts 61 and 42: got {r['word_count']} and {r['word_count_email2']}")
    total = len(CASES) + 1
    print(f"\n{total - fails}/{total} passed")
    return fails == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--icp", default=os.path.join(ROOT, "references", "templates", "icp.example.json"))
    ap.add_argument("--play")
    ap.add_argument("--draft")
    a = ap.parse_args()
    icp = json.load(open(a.icp))
    if not a.draft:
        sys.exit(0 if self_test(icp) else 1)
    m = load(icp, a.play or "lost_proposal")
    r = m.handler(Ctx(json.load(open(a.draft))))
    print(json.dumps({k: r[k] for k in ("play_status", "check_result", "word_count", "word_count_email2", "email_subject")}, indent=1))
    print("\n" + r["email_draft"] + "\n\n---\n\n" + r["email_followup"])
    sys.exit(0 if r["play_status"] == "Ready for sequence" else 1)


if __name__ == "__main__":
    main()
