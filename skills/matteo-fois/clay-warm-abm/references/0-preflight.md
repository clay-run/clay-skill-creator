# Phase 0 · Preflight

Goal: prove the workspace is ready, before anything is created. Read only, 0 credits.

## Steps

1. **Clay CLI and sign-in.** Run `clay --version` and `clay whoami`. The CLI must be **1.23.0 or newer** (tested
   with 1.23.0; older versions use other commands). If older: `clay update`, or rerun the plugin's `cli-setup`.
   - Not installed: run the Clay plugin's `cli-setup` skill (it installs the CLI to `~/.local/bin/clay`).
     If `clay` is not on PATH, use the full path and set `CLAY_BIN=~/.local/bin/clay` for the scripts.
   - `auth_required`: `clay login`. In a remote or cloud session use `clay login --device`, run it in the
     background, read the link and code from its stderr, and give them to the person. Poll `clay whoami`.
2. **Workspace.** `clay workspaces current`. Show the name and id and ask: "Is this the workspace to build in?"
   If not, `clay workspaces list`, then `clay workspaces switch <id>` after they pick. Remember the id: every
   script takes it as `--workspace` and refuses to write anywhere else.
3. **Prefix.** Ask which prefix to use (default `ABM ·` for objects and `ABM` for fields). Keep it short.
4. **Working folder.** Create `./abm/` in the current directory. It holds `icp.json`, `ids.json` (ids this run
   uses), `clay-warm-abm.state.json` (every object this run created, the phases done), the segment filters and node
   maps. Start `ids.json` as `{}`. Never put secrets in it. If `./abm/` already exists, run
   `python3 <skill>/scripts/state.py show --ids abm/ids.json` and ask whether to continue that run.
5. **Run the checks:**

   ```bash
   python3 <skill>/scripts/preflight.py --workspace <id> --prefix "ABM ·" --field-prefix ABM --ids abm/ids.json
   ```

   It checks: the CLI version, workspace, credit balance, companies/people/deals in Audiences, the deal fields (stage, close date,
   is closed, is won, amount, closed lost reason), people linked to companies, which CRM the data came from and its
   connection in Clay, a CRM id on a lost-deal company (needed to read notes), and that the prefix is free.

   The last line, `CRM: <hubspot | salesforce | other>`, is the value for `"crm"` in `icp.json`. Tell the person
   what it means: HubSpot, the emails use its notes; Salesforce, they use its logged calls, emails, meetings and
   the opportunity's description and next step; other, they use the deal and contact records only (no notes). If
   the detection is wrong (for example data from two CRMs), rerun with `--crm <value>` after they say which.
   A Salesforce company with no Salesforce id in its sync status (check 7 INFO) still works, from its records alone.

6. **Map the CRM fields** (read only):

   ```bash
   python3 <skill>/scripts/setup_fields.py --ids abm/ids.json --workspace <id> --map-crm
   ```

   Anything it cannot find is printed; ask the person which field holds it, or record that it is missing.

## The stop

Show the preflight table as it printed, then one line per FAIL with its fix. Then ask one question:

- All PASS: "Everything is ready. Shall I start Phase 1 (find the warm accounts)? It only reads, then asks you a
  few questions about your ICP."
- Any FAIL: "These need fixing in Clay first: <fixes>. Tell me when it is done and I'll check again." Do not
  continue past a FAIL on checks 1, 3, 4, 5, 6 or 7. A prefix clash (8) is fixed by picking another prefix. A
  missing HubSpot or Salesforce connection (6) can also be settled by building without notes: their yes, then
  `--crm other`.

## Notes

- CRM notes are not in Audiences activities. HubSpot: the plays read them live (object `0-46`) using the HubSpot id
  in the record's `Sync status`. Salesforce: read-only SOQL lookups (tasks, events, opportunities, contact roles,
  contacts) on the Account id in `Sync status`. The first real read happens on the Phase 4 test account, with a yes.
- Never connect apps, import data or change limits for the person: the CLI cannot, and it is their call. Give the
  exact clicks from `troubleshooting.md`.
