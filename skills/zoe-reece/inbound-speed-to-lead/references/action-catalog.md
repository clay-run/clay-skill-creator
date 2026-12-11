# Action catalogue — what the source wired, as read on 2026-12-10

Read from one workspace's live catalogue on **2026-12-10** with the skill kit's read-only fetcher
(`workflows actions list` and `workflows actions schema`; nothing executed, nothing spent). Every
pair below resolved on that day. **This is a dated measurement, not a roster: where this file and
the live catalogue disagree at build time, the catalogue is right**, and a pair that no longer
resolves is replaced by another managed action doing the same job, never skipped silently.

Identify every action by the pair `(packageId, actionKey)`; keys collide across packages.

## Clay-native actions (no credit price listed)

| Job | Pair | Payment | Input contract |
|---|---|---|---|
| look up a person in Audiences by email | `b1ab3d5d-b0db-4b30-9251-3f32d8b103c1/lookup-in-audiences` | none listed | `entityType` required; `fields`, `limit`, `dataToInclude`, `signalDaysLookback` optional |
| create or update an Audiences person or account | `b1ab3d5d-b0db-4b30-9251-3f32d8b103c1/upsert-audiences-record` | none listed | `entityType` required; `lookupFields`, `recordFields`, `associations` |
| SHA-256 hash of the email | `4299091f-3cd3-4d68-b198-0143575f471d/hash-values` | none listed | `values` required, up to 10 values |

## Enrichment calls that run on every lead

| Job | Pair | Payment | Credits (2026-12-10) | Input contract |
|---|---|---|---|---|
| enrich the person | `e251a70e-46d7-4f3a-b3ef-a211ad3d8bd2/cpj-enrich-person` | Clay Credits | 1 | at least one of `person_identifier` (a professional profile URL) or `email` |
| enrich the company | `e251a70e-46d7-4f3a-b3ef-a211ad3d8bd2/cpj-enrich-company-v2` | Clay Credits | 1 | `company_identifier` required (profile URL, domain or Clay company id; type inferred) |

## Profile arms — the waterfall in node 5

The source's waterfall listed eight arms **in this order**. Each arm runs only if the one before it
returned nothing, so a lead pays for the arms it reaches; a miss may still bill on some arms.

| Order in source | Pair | Credits | Accepts |
|---|---|---|---|
| 1 | `78593846-c4d6-481c-94bf-76b7912cf94d/enrich-person-v2` | 5 | email, phone, profile URL, or name + company/location/school |
| 2 | `caf1e6c2-b261-4b53-a640-31a11e7ca882/contactout-social-url-from-email` | 4 | **personal email only** |
| 3 | `e251a70e-46d7-4f3a-b3ef-a211ad3d8bd2/cpj-enrich-person` | 1 | profile URL or email |
| 4 | `a168199b-51d8-4629-b955-ad06c7c4d4ef/reverse-contact-find-personal-linkedin-profile-v2` | 2 | any of email, full name, company name, company domain |
| 5 | `18a86c3b-3de1-4811-9ca7-96453847dbf2/champify-find-linkedin-profile` | 2 | email, or full name + company name, or full name + company domain |
| 6 | `4c9547f5-3349-4491-982e-7e751150099b/aviato-find-personal-linkedin` | 7 | email required |
| 7 | `edb58209-a62d-42be-992a-e41b87eeacc2/leadmagic-find-linkedin-profile` | 10 | work email or personal email |
| 8 | `c053ba64-0d13-4ab0-9a41-85506a23e353/bytemine-enrich-person` | 5 | email, profile URL, Facebook URL, or full name |

Two things an installer should decide with eyes open, both **proposed here and not inherited**:

- **The source's order is not cost order** (5, 4, 1, 2, 2, 7, 10, 5). Cheapest-first on the arms
  that accept what this node actually receives would be 3 → 4 → 5 → 1 → 8 → 6 → 7. Same coverage,
  lower spend on a hit. The installer picks; the skill records which order was built.
- **Arm 2 only earns its place now that the email is passed.** It requires a personal email; in
  the source the waterfall received only the work email, so this arm could never match. The skill's
  node 5 passes the lead's email whatever its type, which is the author's confirmed correction.

The per-lead ceiling if every arm ran and missed is the column sum, 36 credits at these prices, on
top of the 2 for the two enrichment calls. The floor on a first-arm hit is that arm's price plus 2.
The two AI nodes are not in this catalogue and are not priced here.

## Rep approval

| Job | Pair | Payment |
|---|---|---|
| post a message with Approve / Deny buttons and pause until a click | `ad402586-6ea0-418c-8f42-3eae964728e9/slack-send-for-approval-to-channel` | Bring Your Own Account — no Clay credits; runs on the installer's connected Slack account |

Required inputs: `targetSlackChannel`, `message`. Optional: `botName`, `emoji`.
