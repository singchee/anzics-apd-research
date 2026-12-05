# Common patterns in APD research

Part of the apd-research skill. These are the cohort rules,
derived variables and analysis designs that recur in ANZICS CORE papers (many led or
co-authored by David Pilcher, ANZICS CORE chair). Use them as defaults; when a question
needs something different, say what changed and why in the notebook's markdown.

Field names are APD submission names: check any field with `scripts/lookup.py FIELD`.
Research extracts from ANZICS CORE can use other names and carry ready-made columns:
`scripts/lookup.py --extract`.
If CORE supplies a derived column (for example DIED_HOSP, READMITTED, ANZRODIsSMR), use it
and say so, rather than re-deriving it.

Code for every rule below is in `apd_kit/derive.py` (copied into the project by `scripts/init_project.py`).

## 1. Unit of analysis

- The APD row is an **ICU admission**, not a patient. PATIENTID is the hospital record
  number, so it identifies a person only within one site.
- Readmissions within one hospital stay: keep the **index** (first) ICU admission for
  outcome analyses, otherwise hospital deaths are counted twice. `icu_episode_number()`.
- Linking a person across hospitals needs SLK-581 (statistical linkage key) and a data
  request; it cannot be done from PATIENTID.

## 2. Standard exclusions for mortality analyses

Apply one at a time with `apply_funnel()` and report the funnel table.

| Exclusion | Rule | Why |
|---|---|---|
| Children | `AGE < 16` (some papers use 18) | ANZROD is for adults |
| Readmissions | not the index ICU admission in the hospital stay | avoids counting one hospital outcome twice |
| Inter-hospital transfers in | `ICU_SRCE in (5, 6)` | the outcome is counted at the sending hospital |
| Palliative care / organ donation on admission | `TREAT_LMT in (3, 4)` | death is expected or the purpose of admission |
| Missing outcome | `HOSP_OUTCM` blank | |
| Missing diagnosis | `AP3DIAG` blank or 0 | no ANZROD without a diagnosis |
| Not SMR-eligible | `ANZRODIsSMR != 1` (extract column) | CORE's own rule set for ANZROD |

Optional, depending on the question: transfers out to another ICU or hospital
(`ICU_OUTCM in (5, 6)`), private ICUs, New Zealand sites, COVID-related diagnoses, CCU
and HDU care types (`CARETYPE`).

## 3. Derived variables

- **Elective surgical admission = `PLAN_ICU == 1` AND `ELECT_SURG == 1`.** ELECT_SURG alone
  is not enough: an elective operation can end in an unplanned ICU admission after an
  intra-operative complication (dictionary examples for both fields). The APACHE II chronic
  health points use the same pair. `admission_type()` returns elective surgical, emergency
  surgical or non-surgical.
- **Hospital death:** `HOSP_OUTCM == 2`. ICU death: `ICU_OUTCM == 2`. Missing stays missing.
- **Length of stay:** combine the DD/MM/YYYY date and HH:MM time fields, then hours between;
  negative values are errors, not zero.
- **Chronic health:** `CHRON` (APACHE II, 6 characters) and `COMORB` (APACHE III-J,
  7 characters) are Y/N strings in a fixed order. `unpack_yn_string()` splits them into
  one column per condition. Positions: `scripts/lookup.py CHRON COMORB`.
- **Frailty:** Clinical Frailty Scale 5 or more = frail (`is_frail()`); some papers also use
  1-4, 5-6, 7-8.
- **Diagnosis groups:** `diagnosis_group_ses()` (the SES paper grouping, with cardiac
  surgery separate). Codes and body systems: `scripts/lookup.py --diag CODE` or `--diag-search TEXT`.
- **Severity:** ANZROD is the risk-adjustment variable. APACHE III score is used for
  description and for splitting into severity groups (for example at the median).
  Do not adjust for variables already inside ANZROD (age, diagnosis, physiology, chronic
  health, admission source, treatment limitation, ventilation) unless the question needs
  one of them separated out.
- **Area variables:** postcode joined to SEIFA (IRSAD deciles) and remoteness (ARIA+).
  Use the SEIFA release closest to the study period.

## 4. Analysis designs seen in ANZICS CORE papers

| Question | Design | Example |
|---|---|---|
| Is X linked to hospital death? | Mixed-effects logistic regression: ANZROD + hospital type (+ year), ICU as random intercept | SES paper; non-COVID mortality during the pandemic (Tan et al., MJA 2023); BMI and leukocyte papers |
| How did mortality change over time? | Monthly risk-adjusted odds relative to a baseline month, with segmented regression to find breakpoints | Tan et al., MJA 2023 |
| Trends in a care process | ARIMA time series for trends; mixed-effects logistic with ICU random effects for factors | Thromboprophylaxis omission, Intensive Care Med 2022 (Stata 16) |
| Length of stay | Mixed-effects log-normal regression | Risk-adjusted ICU LOS, PLOS ONE 2017 |
| Comparing ICUs | Fixed-effect vs random-intercept models; funnel plots and EWMA charts (CORE outlier programme) | Provider mortality modelling, PLOS ONE 2014 |
| Long-term survival | Kaplan-Meier, Cox model, comparison with ABS life tables; mixed-effects logistic for 12-month death | Indigenous 12-month mortality, MJA 2023 (Stata 15.1) |

Common sensitivity analyses: drop the COVID years (2020-2021); drop patients ventilated on
day one; repeat with APACHE III risk instead of ANZROD; compare linked and unlinked records.

## 5. Software and reporting

- Mixed models: R `lme4::glmer` through `apd_kit/r_glmer.py` (see risk-adjustment.md).
  Many earlier CORE papers used Stata.
- Report STROBE items, the funnel table, and odds ratios with 95% intervals. State which
  ANZROD version the extract carries.
- Results for a paper or presentation go to ANZICS CORE for approval first.
