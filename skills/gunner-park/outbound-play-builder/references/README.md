# Outbound Play Builder

This skill came out of Clay's livestream "How Clay's Sales Team Runs an Outbound Play". Your coding agent interviews you about your outbound plays and your data, then builds a Clay Workflow tailored to you. For the right contacts at each account, the workflow writes:
- a LinkedIn connect note and DM
- a cold email
- a call script: opener, voicemail, discovery questions, objection handling and CTA

It starts from the exact workflow Clay's sales team runs for a competitor takeout, then reshapes it around your play, your accounts and contacts, your CRM and call data, the signals you care about, and the voice of your best-performing copy.

## What you need

1. A coding agent that can run commands, such as [Claude Code](https://claude.com/claude-code).
2. The Clay CLI, installed and signed in to your workspace. Run `clay whoami` to check.
3. Clay Audiences with your accounts in it. If you don't have target accounts or contacts yet, the skill can source them.

Python 3 runs the build script. There are no other dependencies.

## Install

Unzip into your skills folder:

```bash
unzip outbound-play-builder.zip -d ~/.claude/skills/
```

Then start a new session and ask: **"Help me build an outbound play in Clay."**

## What happens

1. **Your play.** The agent asks which plays you've run and which you want to run, then picks one to build.
2. **Your data.** It asks about target accounts, ICP, contacts, first-party data (CRM, call recordings, web, product usage, data warehouse) and third-party signals.
3. **Your voice.** It asks for your best emails, LinkedIn messages and talk tracks.
4. **The build.** It reshapes the template, shows you the plan, and builds it in your workspace with the Clay CLI.
5. **The test.** It runs 1 to 3 of your accounts, with your approval for the credits, and reviews every step's output with you.

Nothing is written outside Clay unless you ask for it.

## What's inside

| Path | What it is |
|---|---|
| `SKILL.md` | The skill: the interview, the decision rules, the build and test steps |
| `references/` | Interview questions, a guide to every node in the workflow, reshaping recipes, CLI build and test steps |
| `references/competitor_takeout_play.json` | Clay's workflow: 24 nodes, with prompts and code included and workspace ids replaced by placeholders |
| `scripts/build_workflow.py` | Builds a template in your workspace. `--plan` previews and checks the build offline. `--check` also compares it with your workspace without changing anything |
| `scripts/export_blueprint.py` | Turns any of your own Clay workflows into a template |
