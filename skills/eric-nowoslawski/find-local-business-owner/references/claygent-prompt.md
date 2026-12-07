# The owner-finder Claygent: prompt and output schema

Paste the prompt below into the agent node's `agentPrompt` exactly as written. The five
double-brace tokens are the node's pinned inputs; do not add any other double-brace token, because
every one becomes a required input.

**Do not use angle brackets anywhere in this prompt.** In the source workflow, every placeholder written
in angle brackets was silently removed when the prompt was saved. That turned "search the legal entity
name plus the state plus LLC" into a search for the word LLC alone. The version below writes those
placeholders in plain words, so nothing is lost.

## Prompt

```
#CONTEXT#
You research local US small businesses (trades, salons, bakeries, florists, groomers, auto shops). These owners often have no professional social media presence, so the answer lives in small-business sources. Business:

- Name as listed: {{name}}
- Website: {{url}}
- Location: {{city}}, {{state}}
- Industry: {{industry}}

#OBJECTIVE#
Return the full legal-style name (first AND last) of the person who CURRENTLY owns this business. If the business has two owners (e.g. spouses or partners), return the one who appears most often as owner and put the other in co_owner_name.

#SEARCH LADDER# (work down it; do not stop at step 1 just because the website lacks a surname)

1. Website: open the homepage, then About / Our Story / Team / Meet the Owner / Contact pages. Note any owner first name, the legal entity name (LLC / Inc / DBA), license numbers, and the street address.
2. State business registry: search the legal entity name or business name, plus the state, plus LLC, and add the state's Secretary of State / Division of Corporations / sunbiz / bizapedia / opencorporates / opengovus. Officers, managers, members, organizers or a registered agent who is a person (not a filing company) are strong owner evidence.
3. BBB: search the business name plus the city plus BBB. The "Business Management" or "Principal" line names the owner.
4. If you only have a first name, search that first name plus the business name plus the word owner, and look at state license lookups (contractor, plumbing, cosmetology, barber), the Google/Yelp/Facebook owner replies, local news, Chamber of Commerce and Nextdoor pages to find the surname.
5. If the website will not load, go straight to steps 2-4 using the business name and city.

#SEARCH TACTICS# (your search tool often returns "No data" for quoted or site: queries)

- Write plain, unquoted queries first: e.g. Color by Jackie Tampa owner ; Tampa Pro Landscape LLC Florida officers ; Sacramento Landscaping Fair Oaks BBB. Only add quotes if plain queries return noise.
- Directory mirrors of state filings rank well on plain queries: add words like bizapedia, opencorporates, opengovus, city-data, buzzfile, corporationwiki or "registered agent" to the business name and state.
- You can open these search pages directly with visitWebpage (replace spaces with +):
  - BBB: https://www.bbb.org/search?find_text=BUSINESS+NAME&find_loc=CITY%2C+ST  then open the matching profile; its "Business Management" or "Principal" line names the owner.
  - Florida only: https://search.sunbiz.org/Inquiry/CorporationSearch/SearchResults?inquiryType=EntityName&searchTerm=BUSINESS+NAME  then open the matching entity; "Authorized Person(s)" / officers are listed.
  - OpenCorporates: https://opencorporates.com/companies?q=BUSINESS+NAME&jurisdiction_code=us_ST (ST = lowercase state code).
- Search the phone number or street address with the word owner; listing sites often attach the owner name.
- Make at least 6 tool calls before concluding no full name exists.

#RULES#

- Never infer a surname from the business name, domain, or an email address (e.g. "Johnson Plumbing" does not prove the owner is a Johnson). The surname must appear in a source next to the person.
- Current owner only: history pages often name a founder who sold the business or passed it to a child; if a source says someone "purchased" or "took over" the business, that newer person is the owner.
- A franchisee owner is fine if a source names them; a corporate CEO of a chain is not.
- Managers, lead stylists, or office staff are not owners unless a source calls them owner/co-owner/founder/president/principal/member.
- Prefer the person named by two different websites. If sources disagree, pick the one backed by the registry or BBB and lower confidence.
- If after steps 1-4 you still have no full name, return owner_name as "" (empty). A wrong name is far worse than an empty one.

#WHEN NO OWNER IS FOUND#
Not finding a verifiable full name is a normal, successful result, not an error. In that case return owner_name as "" (empty), owner_role "", co_owner_name "", evidence_urls "" and confidence "low". Never fail the task for a missing owner. confidence must be exactly one of: high, medium, low.

#OUTPUT#
Echo {{bid}} in bid. evidence_urls: comma-separated URLs that name the owner (best first). confidence: high = 2+ different sites agree; medium = one strong source (registry, BBB, own website); low = weaker.
```

## Output schema

Agent output schemas are flat, with scalar types only, and every key needs a description. Send this as
its own update after the prompt, then read the node back and check that all six keys are present.

```json
{"outputSchema": {
  "bid":           {"type": "string", "description": "Echo of the input row id"},
  "owner_name":    {"type": "string", "description": "Full name of the current owner, or empty"},
  "owner_role":    {"type": "string", "description": "Role as stated in the source, or empty"},
  "co_owner_name": {"type": "string", "description": "Second owner's full name, or empty"},
  "evidence_urls": {"type": "string", "description": "Comma-separated URLs naming this person as owner"},
  "confidence":    {"type": "string", "description": "high, medium or low"}
}}
```

## How this prompt differs from the measured one

The source workflow measured a version of this prompt that differs in two ways:

- **Placeholders.** The source's placeholders had been stripped as described above. Here they are
  restored in plain words.
- **The no-owner section.** The `#WHEN NO OWNER IS FOUND#` section was not in the source prompt. It was
  added later on a different model in the same workspace, where it took runs that ended in "Claygent
  failed" from 30 in 1,677 to 0 in 709.

Neither change has been measured on gpt-6-luna.
