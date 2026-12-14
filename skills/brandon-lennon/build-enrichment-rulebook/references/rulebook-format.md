# Rulebook format

The rulebook is kept in two files that say the same thing: a **card** people read and sign, and a
**structured file** the build reads. The build's code steps are generated from the structured file, so
a rule change is a change to data, not a hand edit to code. When the two disagree, the card the
customer signed wins, and the structured file is regenerated from it.

This two-file layout is the author's proposal, not a measured result.

## The card

One card per build, in this order. Nothing on it is a field-level rule until identity and the policy
rules are on it.

```
# Rulebook: <build name>, <entity: accounts | contacts>
Population: <count> records in scope, measured <date>, from <segment or record types>
Exclusions: <placeholder records, record types left out, with counts>
Review capacity: <who reviews>, <records per week>, budget <share of population>
Provisional tolerance: <share of population>
Signed by: <role on the customer side>, <date>          Version: <n>

## Identity (field zero)
| Rule | In plain words | Source | Status | Records affected |

## Policy rules
| Rule | In plain words | Source | Status | Records affected |
  Validated
  Acquired, absorbed or closed company   (accounts)
  Employment verdicts                    (contacts)
  No evidence found
  Same entity

## Fields
One block per field:
  Values and format     picklist / text with length limit / number / decimal percentage / country name
  Rule                  what the value means, in the customer's words
  Tie-breakers          which source wins when two disagree
  Source priority       the order sources are tried in
  Evidence and age      what has to be shown, and how old it may be
  Blank means           what an empty value tells a reader
  Write rule            shadow field only / fill blanks only / replace at a stated confidence
  Source and status     who said it; signed or provisional; records affected

## Conflicts
| Between | What each said | Which wins | Decided by, date |

## Change log
| Version | Rule changed | Known answers re-keyed | Last run re-scored |
```

**Source** is one of: *customer said* (name the call or the document), *builder proposed*, or
*carried over* from another build. **Status** is *signed* or *provisional*. A carried-over rule stays
provisional until this customer signs it.

## The structured file

The same content, keyed so code can read it. Placeholder values only:

```json
{
  "rulebook_version": 3,
  "entity": "accounts",
  "population": {"count": 56000, "measured": "2026-01-15"},
  "review": {"capacity_per_week": 400, "budget_share": 0.05},
  "provisional_tolerance": 0.02,
  "identity": {
    "rule": "own entity on name, country and domain; a website alone never makes a match",
    "source": "customer: kickoff call", "status": "signed"
  },
  "policy": {
    "validated": {"rule": "identity alone", "source": "customer: review call", "status": "signed"},
    "closed_company": {"rule": "no Clay id when closed", "source": "builder proposed",
                       "status": "provisional", "records_affected_share": 0.02}
  },
  "fields": {
    "country": {
      "format": {"type": "picklist", "values_from": "CRM field type", "codes_allowed": false},
      "source_priority": ["registry", "company profile"],
      "evidence_max_age_days": 365,
      "blank_means": "no source named a country",
      "write_rule": "shadow_only",
      "source": "CRM field type", "status": "signed"
    }
  },
  "never": ["write a stranger's data", "overwrite an email", "write a placeholder",
            "blank a populated value", "emit an id no lookup returned"]
}
```

The never list starts with the five items above and the installer may add to it. Nothing may be
removed from it without the change appearing in the change log.

## The known-answer file

One row per record, locked at Step 3. Expected values are written before any paid run.

```json
{
  "rulebook_version": 3,
  "records": [
    {"record": "<the installer's own record id>", "set": "practice",
     "hard_case": "brand sold through a reseller",
     "expected": {"identity": "own entity", "country": "Germany"},
     "tier": "gold", "answer_source": "customer's worked example"},
    {"record": "<the installer's own record id>", "set": "held_out",
     "hard_case": "should be refused",
     "expected": {"identity": "no match"},
     "tier": "adjudicated", "answer_source": "registry filing, URL confirmed by a person"}
  ]
}
```

Record ids are the installer's data. Both files stay on the installer's machine, beside the skill,
and are never submitted or published.
