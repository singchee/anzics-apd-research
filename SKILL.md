---
name: apd-research
description: Analyse ANZICS CORE Adult Patient Database (APD) ICU registry data safely. Use for any task involving APD, ANZICS, ANZROD, APACHE III-J diagnosis codes, ICU registry extracts, SMR or risk-adjusted ICU mortality, ICU cohort definitions, or linking APD to death data. Gives field definitions, cohort rules, derived variables and a mixed-effects mortality model, and keeps real patient data away from the assistant.
---

# APD research

APD rows are ICU admissions from the ANZICS CORE Adult Patient Database (Data Dictionary
v7, October 2026). This skill supplies field definitions, the cohort rules and derived
variables that ANZICS CORE papers use, and a mixed-effects mortality model in R.

## Rules that always apply

- **Never open, print or run code on the real data.** It lives outside the project at
  `APD_DATA_PATH`. Write code against made-up data and the schema; the user runs real-data
  code. Mark such cells `# REAL DATA: run by the user`.
- Real-data code returns aggregates only. Counts below 5 are hidden and marked.
- Never print hospital or site names.
- If the project has no `AGENTS.md` with these rules, set it up first (below).

## Start of a project

Run once, from the skill folder:

```
python scripts/init_project.py PROJECT_FOLDER
```

This copies `apd_kit/` (helpers and the R model), `AGENTS.md` (the rules above, loaded on
every task), `CLAUDE.md`, `environment.yml`, a worked example notebook and a `.gitignore`.
The user then sets up R (`environment.yml`, or `Rscript apd_kit/setup_r.R`) and runs the
example notebook, which checks the model recovers planted odds ratios.

## Look up fields and codes

Do not read the schema files. Ask the lookup script:

```
python scripts/lookup.py ICU_SRCE ELECT_SURG     one or more fields
python scripts/lookup.py --search ventilat       find fields by text
python scripts/lookup.py --diag 1207             a diagnosis code
python scripts/lookup.py --diag-search sepsis    diagnosis codes by text
python scripts/lookup.py --sub 501               sub-diagnosis codes
python scripts/lookup.py --extract               names used in CORE research extracts
```

Research extracts from ANZICS CORE use some different names (for example `DIED_HOSP`,
`ICU_AD_DTM`, `ANZRODIsSMR`). Check `--extract` before writing code against a user's file,
and ask the user for their column list if unsure.

## Defaults worth knowing before reading further

- One row = one ICU admission. Keep the index admission per hospital stay for outcomes.
- Elective surgical admission = `PLAN_ICU == 1` AND `ELECT_SURG == 1` (not ELECT_SURG alone).
- Standard mortality exclusions: age under 16, readmissions, transfers in from another
  hospital (`ICU_SRCE` 5 or 6), palliative care or organ donation (`TREAT_LMT` 3 or 4),
  missing outcome, missing diagnosis.
- Risk adjustment: log-odds of ANZROD + hospital type (+ year), site as a random intercept.
  Do not also adjust for variables already inside ANZROD.

## Read when relevant

| Task | Read |
|---|---|
| Cohort rules, derived variables, study designs used in ANZICS CORE papers | `references/patterns.md` |
| Any mortality or outcome model, risk adjustment, reporting odds ratios | `references/risk-adjustment.md` |
| Deaths after discharge, long-term survival, linking to other datasets | `references/linkage.md` |

## Code in the project (after init)

- `apd_kit/derive.py`: `admission_type`, `icu_episode_number`, `died_in_hospital`,
  `unpack_yn_string`, `is_frail`, `diagnosis_group_ses`, `apply_funnel`,
  `STANDARD_MORTALITY_STEPS`.
- `apd_kit/r_glmer.py`: `fit_risk_adjusted_glmer()` runs `apd_kit/glmer_risk_adjusted.R`
  with Rscript and returns aggregate tables only. Do not write a new glmer call.

## Publication

Registry results go to ANZICS CORE for approval before any paper or presentation.
