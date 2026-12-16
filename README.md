# anzics-apd-research: an AI agent skill for ANZICS APD data

**Status: draft, not yet public. Not affiliated with or endorsed by ANZICS.**

A skill (the open Agent Skills format, `SKILL.md`) that helps AI coding assistants work with
ANZICS CORE Adult Patient Database data: Claude Code, Codex, GitHub Copilot, Cursor and
others that read skills. The assistant gets the field definitions, cohort rules and a
risk-adjusted mortality model. It holds APD knowledge only and is used together with the
general **secure-ai-research** skill (repo `singchee/secure-ai-research`), which holds every
privacy and workflow rule. Install both.

## What the assistant sees

Only the skill's name and one-line description, until a task needs it. Then `SKILL.md`
(about 100 lines). Reference notes load only when relevant, and the field schema is read
through `scripts/lookup.py`, so it never enters the assistant's context whole.

## Install

Copy this folder into your assistant's skills folder:

| Assistant | Project | Personal |
|---|---|---|
| Claude Code | `.claude/skills/anzics-apd-research/` | `~/.claude/skills/anzics-apd-research/` |
| Codex, Cursor and others | `.agents/skills/anzics-apd-research/` | `~/.agents/skills/anzics-apd-research/` |

Then, in your analysis folder:

```
python <skills folder>/anzics-apd-research/scripts/init_project.py .
```

This adds `AGENTS.md`, which every assistant reads on every task. It points to the
secure-ai-research rules and holds the APD method defaults; it does not copy the rules.

**Privacy settings are yours to set.** On first use the assistant runs
`scripts/privacy_check.py`, which reports whether a Claude Code deny rule keeps it out of your
data folder (at user or project level). If none is found it shows you the rule and asks
whether to add it, and where. It never changes your settings without your yes. If you
already manage this at user level, say so and it carries on.

## Privacy, and what this does not do

- The privacy rules are in the secure-ai-research skill, not here. This skill refuses to
  work if that skill is not loaded. An assistant that can run commands on the machine holding
  the data can still ignore instructions: this makes exposure less likely; it cannot make it
  impossible. If you need that guarantee, keep the data on a machine the assistant cannot reach.
- It does not give you access to APD data, ethics approval or a data agreement.
- Results for publication or presentation need ANZICS CORE approval.

## Layout

| Path | What it is |
|---|---|
| `SKILL.md` | What the assistant reads first |
| `references/` | Cohort rules and study designs, risk adjustment, linkage |
| `scripts/lookup.py` | Field and code lookup |
| `scripts/init_project.py` | Sets up an analysis folder |
| `scripts/privacy_check.py` | Reports, and with your yes adds, a Claude Code rule keeping the assistant out of the data folder |
| `assets/apd_kit/` | Derived variables, exclusion funnel, R model and its runner |
| `assets/schema/` | Fields and codes from the APD Data Dictionary v7 |
| `assets/project_template/` | AGENTS.md, environment.yml, example notebook |
| `dev/` | Maintainer scripts: rebuild the schema from the dictionary PDF |

## Setting up R

R runs as a separate program (`Rscript`). rpy2 is not used: it has no ready-made Windows
build for Python 3.13 and needs Rtools to compile. Either `conda env create -f
environment.yml`, or install R (Windows: `winget install RProject.R`) and run
`Rscript apd_kit/setup_r.R`.
