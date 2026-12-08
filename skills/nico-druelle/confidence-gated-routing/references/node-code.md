# Node code: the decision request, the gate, the owner rule

Code steps in the Workflow. Replace every value in capitals with the installer's answers from
Steps 1 and 2; none of them ships with a value.

## Step 3: the work-email check (one yes-or-no call, only for domains not on the free list)

```json
{"model": "PINNED_MODEL_VERSION",
 "state": {"signup": {"email_domain": "{{domain}}", "company_typed": "{{company}}"}},
 "questions": {"is_work_email": {"type": "noul", "instructions":
   "Is signup.email_domain the domain of a company this person works at? A free or personal mailbox provider, an internet or phone provider mailbox, a school or university address, or a throwaway inbox is not."}}}
```

Only short, safe fields go into a hand-built body like this one. Anything longer goes through the
code step below, which escapes it.

## Step 5: build the one decision request (Clay code step)

```python
import json

VERIFY = {
    "same_company": {"type": "noul", "instructions":
        "Is the company data about the same company the person named on the form? "
        "A different legal suffix is the same company; a different business with a similar name is not."},
    "is_real_lead": {"type": "noul", "instructions":
        "Is lead.title a real job title someone employed at a company would hold? Blank titles, students and test entries are not."},
    "is_in_market": {"type": "noul", "instructions": "INSTALLER_MARKET_QUESTION"},
    "is_buyer": {"type": "noul", "instructions": "INSTALLER_BUYER_QUESTION"},
}
SCORE = {
    "fit": {"type": "score", "criteria": ["INSTALLER_FIT_0", "INSTALLER_FIT_1", "INSTALLER_FIT_2", "INSTALLER_FIT_3"]},
    "priority": {"type": "score", "criteria": ["INSTALLER_LEVEL_0", "INSTALLER_LEVEL_1", "INSTALLER_LEVEL_2", "INSTALLER_LEVEL_3"]},
}
ROUTE = {
    "motion": {"type": "choice", "instructions": "Which go-to-market motion should handle this signup next?",
               "criteria": {"sales": "INSTALLER_SALES", "self_serve": "INSTALLER_SELF_SERVE",
                            "partner": "INSTALLER_PARTNER",
                            "review": "The signup does not add up: the email domain and the company named on the form point to different businesses"}},
}


def first(rows):
    return (rows.get("records") or [{}])[0] if isinstance(rows, dict) and rows.get("records") else {}


def handler(context):
    f = context.get_input("signup", {}) or {}
    c = context.get_input("company", {}) or {}            # the enrichment, empty when it was skipped
    if not (c.get("name") or c.get("employee_count")):     # skipped: the company is already in the TAM
        t = first(context.get_input("tam_company", {}) or {}).get("fields") or {}
        c = {"name": t.get("COMPANY_NAME_FIELD"), "industry": t.get("INDUSTRY_FIELD"),
             "employee_count": t.get("HEADCOUNT_FIELD"), "segment_in_our_tam": t.get("SEGMENT_FIELD")}
    if not c.get("description"):                           # the CRM often has one
        d = ((first(context.get_input("crm_lookup", {}) or {}).get("values") or {}).get("description") or [{}])[0] or {}
        c["description"] = d.get("value") or ""
    state = {
        "lead": {"company_name": f.get("TYPED_COMPANY_FIELD") or "", "domain": f.get("DOMAIN_FIELD") or "",
                 "title": f.get("TITLE_FIELD") or ""},
        # only the facts the questions need: the full enrichment record buys nothing and can exceed the request limit
        "company": {k: c.get(k) for k in ("name", "industry", "employee_count", "segment_in_our_tam")}
                   | {"description": (c.get("description") or "")[:1200]},
    }
    # json.dumps escapes quotes and line breaks in the facts; a hand-built body would break on them
    return {"jev_body": json.dumps({"model": "PINNED_MODEL_VERSION", "state": state,
                                    "questions": {**VERIFY, **SCORE, **ROUTE}})}
```

The `score` type needs `criteria` as an ordered list of level descriptions, lowest first. The `choice`
type needs `criteria` as a map from each option to a sentence.

## Step 5: the gate (a rules step, no code)

```
every gating answer is sure, where sure means:
  same_company  p >= LINE  or  p <= 1 - LINE
  is_real_lead  p >= LINE  or  p <= 1 - LINE
  is_in_market  p >= LINE  or  p <= 1 - LINE
  motion        confidence >= LINE
sure     -> Step 6 owner rule
not sure -> Claygent reads the website
```

`LINE` is the installer's line (0.85 if borrowed; say so in the output). The buyer question and the
two scores do not gate.

## Step 6: the owner rule (first match wins)

```
known account in the CRM   -> its CRM owner
personal email, no company -> INSTALLER_PERSONAL_EMAIL_ROUTE
under the line, unsettled  -> review queue
motion review              -> review queue
motion partner             -> INSTALLER_PARTNER_OWNER
motion self_serve          -> INSTALLER_SELF_SERVE_ROUTE
not in market              -> INSTALLER_NOT_IN_MARKET_ROUTE
INSTALLER_BAND_HIGH+       -> INSTALLER_OWNER_HIGH
INSTALLER_BAND_MID+        -> INSTALLER_OWNER_MID
below INSTALLER_BAND_MID   -> INSTALLER_OWNER_LOW
```

Claygent's yes or no runs through the same rule. Headcount bands are counted in code, never asked of
the model.
