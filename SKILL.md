---
name: anzics-apd-research
description: ANZICS CORE Adult Patient Database (APD) knowledge, used with aggregate-research. Use only for APD, ANZICS, ANZROD or APACHE III-J work. Gives fields, extract names, cohort rules, derived variables and the mortality model.
---

# ANZICS APD harness

**Load `aggregate-research` first.** This skill holds knowledge about the APD only. It has no
privacy or workflow rules of its own: those are all in `aggregate-research`, which wins on any
conflict. If `aggregate-research` is not available, stop and tell the user; do no APD work
without it.

APD rows are ICU admissions from the ANZICS CORE Adult Patient Database (Data Dictionary v7,
October 2026). This skill supplies field definitions, the cohort rules and derived variables
that ANZICS CORE papers use, and a mixed-effects mortality model in R.

## Setup tools in this skill

- `scripts/privacy_check.py --project PROJECT_FOLDER` (read-only) reports whether a Claude Code
  deny rule keeps the file tools out of the folder in `APD_DATA_PATH`. `--propose` shows the
  rule; run `--apply --scope user|project` only after the user says yes and picks the scope.
  `STATUS: unknown` means `APD_DATA_PATH` is not set: ask the user to set it.
- `scripts/init_project.py PROJECT_FOLDER` copies `apd_kit/` (helpers and the R model),
  `AGENTS.md`, `CLAUDE.md`, `environment.yml`, a worked example notebook and a `.gitignore`.
  The user then sets up R (`environment.yml`, or `Rscript apd_kit/setup_r.R`) and runs the
  example notebook, which checks the model recovers planted odds ratios on made-up data.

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

Research extracts from ANZICS CORE use some different names from the submission dictionary
(for example `DIED_HOSP`, `ICU_AD_DTM`, `ANZRODIsSMR`). Check `--extract`, then the user's
actual header, before writing code.

## CORE research extract names (seen in extract 2416, Jan 2010 to Oct 2025)

- Dates: `ICU_AD_DTM`, `ICU_DS_DTM`, `HOSP_DS_DTM` (parse several date formats).
- Outcomes: `DIED_HOSP`, `DIED_ICU` (0/1; never turn missing into 0). `HOSP_OUTCM`,
  `ICU_OUTCM` also present.
- Episode: `AdmEpisode` (0 and 1 are both the first ICU admission of the hospital stay;
  2+ readmissions). `READMITTED` also present.
- Physiology uses CORE names, for example `PAO2_ANZ` (fall back to `PAO2_AP2`), `PH_ANZ` for
  `AP3PH`.
- Chronic health: no `COMORB` string. One 0/1 column per condition: `CHR_RESP`, `CHR_CVS`,
  `CHR_LIV`, `CHR_REN`, `IMMUNSUP`, `IMMUNDIS`, `IMMUNRX`, `HEPFAIL`, `LYMPHOMA`, `METAST`,
  `LEUKAEM`, `CIRRHOS`.
- Risk: `ANZRODRiskOfDeath` (current, recalibrated) and `ANZRODRiskOfDeath_old`;
  `Apache3Score`; `ANZRODIsSMR`.
- Codes: `EMG_RSP_ADM` 1 = yes, 2 = no. `FRAILTY` is CFS 1 to 8 (few 9). `AGE` 999.9 = missing.
  `SEX` M/F/I. `TREAT_LMT` 3 palliative, 4 organ donation. `ICU_SRCE` 5/6 transfers in.
- Not in the extract: country or jurisdiction, hospital type, `HOSP_SRCE`, APACHE II score.
  `DSITEID` is a de-identified site ID: use it as the site random effect only.

## Fields that change partway through a study period (check at gate 3)

- `INV_IND` (introduced Feb 2016) filled mostly from 2018; `VENTILATED` fills earlier blanks.
  The fallback is an inference from fill counts, not documented CORE practice.
- `IDDM` before 2017; 5-level `DIABETES` from 2017 (blank before).
- `FRAILTY` phases in: about 11% filled 2017, 55% 2018, 90% by 2023.
- ANZROD version: note which one the paper's summary statistics match.

## Defaults worth knowing

- One row = one ICU admission. Keep the index admission per hospital stay for outcomes.
- Elective surgical admission = (`PLAN_ICU == 1` AND `ELECT_SURG == 1`) OR legacy `ELECT == 1`
  (not `ELECT_SURG` alone).
- Standard mortality exclusions on a CORE extract, in order, each its own funnel step:
  `ANZRODIsSMR == 1`, age 16+, New Zealand out, readmissions (`AdmEpisode` 2+), transfers in
  (`ICU_SRCE` 5 or 6), transfers out to another ICU (`ICU_OUTCM` 5), palliative care or organ
  donation (`TREAT_LMT` 3 or 4). The SMR flag does not remove readmissions or children.
- COVID-related admissions: `PANDEMIC == 1` or one of 22 pandemic sub-codes.
- Diagnosis (`AP3DIAG`) is a label: enter it as categorical, never as a number.
- Risk adjustment: log-odds of ANZROD + hospital type (+ year), site as a random intercept.
  Do not also adjust for variables already inside ANZROD. When a paper does not state ANZROD's
  functional form, pre-register both (log-odds and raw probability) and report both.

## Read when relevant

| Task | Read |
|---|---|
| Cohort rules, derived variables, study designs used in ANZICS CORE papers | `references/patterns.md` |
| Any mortality or outcome model, risk adjustment, reporting odds ratios | `references/risk-adjustment.md` |
| Deaths after discharge, long-term survival, linking to other datasets | `references/linkage.md` |

## Code in the project (after init)

- `apd_kit/derive.py`: `is_planned_elective_surgery`, `admission_type`, `is_pandemic_related`,
  `icu_episode_number`, `died_in_hospital`, `unpack_yn_string`, `is_frail`,
  `diagnosis_group_ses`, `months_since`, `ewma_observed_expected`, `apply_funnel`,
  `CORE_EXTRACT_MORTALITY_STEPS` (CORE extract) and `STANDARD_MORTALITY_STEPS` (submission fields).
- `apd_kit/r_glmer.py`: `fit_risk_adjusted_glmer()` runs `apd_kit/glmer_risk_adjusted.R`
  with Rscript and returns aggregate tables. Do not write a new glmer call.

## Data custodian

ANZICS CORE approves registry results before any paper or presentation.
