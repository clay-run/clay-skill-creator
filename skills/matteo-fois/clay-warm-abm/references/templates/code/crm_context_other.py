# The CRM context when the CRM is not HubSpot or Salesforce (free). Nothing is read from the CRM itself: the writer
# works from the company's record in Audiences (its fields, contacts and deals, which the account agent sees), and
# the copy check confirms the contact through Clay (people_source "clay"). Same outputs as every other CRM.


def handler(context):
    return {"crm_notes": "No notes were read for this company. Use its record: its deals, contacts and fields.",
            "deal_contacts": "No deal contacts were read. Use the contacts on this company's record.",
            "deal_contact_names": "", "deal_contact_emails": "", "account_people": "", "people_source": "clay"}
