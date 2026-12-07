import json
import re

# Find the company's Salesforce Account id in its Clay sync status, and build the read-only SOQL queries the play
# runs with it (free). Input sync_status is wired from the trigger's $.fields['Sync status']. Its Salesforce shape
# is not documented, so this takes the first Salesforce Account id (starts with 001, then 12 or 15 letters and
# digits) found anywhere under the SALESFORCE key. No id: has_salesforce_id is false, nothing is read from
# Salesforce and the play writes from the company's record in Audiences alone.
ACCOUNT_ID = re.compile(r"^001[A-Za-z0-9]{12}(?:[A-Za-z0-9]{3})?$")
QUERIES = {
    "q_tasks": "SELECT Subject, Description, ActivityDate, CreatedDate FROM Task WHERE AccountId = '{id}' "
               "ORDER BY CreatedDate DESC LIMIT 30",
    "q_events": "SELECT Subject, Description, ActivityDate, CreatedDate FROM Event WHERE AccountId = '{id}' "
                "ORDER BY CreatedDate DESC LIMIT 15",
    "q_opps": "SELECT Id, Name, StageName, CloseDate, IsClosed, IsWon, NextStep, Description FROM Opportunity "
              "WHERE AccountId = '{id}' ORDER BY CloseDate DESC LIMIT 10",
    "q_roles": "SELECT OpportunityId, Role, IsPrimary, Contact.Name, Contact.Title, Contact.Email "
               "FROM OpportunityContactRole WHERE Opportunity.AccountId = '{id}' LIMIT 50",
    "q_people": "SELECT Name, Title, Email FROM Contact WHERE AccountId = '{id}' LIMIT 100",
}


def _strings(x):
    if isinstance(x, dict):
        for k, v in x.items():
            yield str(k)
            yield from _strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v)
    elif x is not None:
        yield str(x)


def handler(context):
    try:
        raw = context.get_input("sync_status")
    except Exception:
        raw = None
    raw = raw or "{}"
    try:
        status = json.loads(raw) if isinstance(raw, str) else (raw or {})
    except Exception:
        status = {}
    found = ""
    if isinstance(status, dict):
        for key, value in status.items():
            if str(key).upper().startswith("SALESFORCE"):
                found = next((s.strip() for s in _strings(value) if ACCOUNT_ID.match(s.strip())), "")
                if found:
                    break
    out = {k: (q.format(id=found) if found else "") for k, q in QUERIES.items()}  # the id only ever holds letters and digits
    out.update({"salesforce_account_id": found, "has_salesforce_id": bool(found)})
    return out
