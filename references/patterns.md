# Common patterns in APD research

Part of the anzics-apd-research skill. These are the cohort rules,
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

## 5. The pipeline in Sing's ANZICS papers (SES 2025, COVID 2023)

Both repos (github.com/singchee/ANZICS-SES, github.com/singchee/ANZICS_COVID) run the same
pipeline on a CORE research extract. Follow it for this kind of study.

1. **Select columns:** PatientID, SiteID, HospitalClassification, JurisdictionName, postcode,
   AGE, SEX, AP3DIAG, AP3_SUBCODE, ELECT, ELECT_SURG, PLAN_ICU, READMITTED, ICU_AD_DTM,
   ICU_SRCE, ICU_OUTCM, ICU_HRS, HOSP_OUTCM, HOSP_HRS, DIED_ICU, DIED_HOSP, ANZRODIsSMR,
   ANZRODRiskofDeath_old, Apache3Score, FRAILTY, organ support flags (INV_IND, NIV_IND,
   RENAL_IND, ECMO_IND, INOTROP_IND), PANDEMIC.
2. **Tidy:** binary flags missing -> 0; `ANZROD = ANZRODRiskofDeath_old` (both papers used the
   older calibration although the COVID extract also had `ANZRODRiskOfDeath`; say which and
   why); `SEX` I or blank -> O. Do not set a missing *outcome* to 0: apply the SMR filter
   first, or drop missing outcomes, so unknown outcomes are not counted as survivors.
3. **Exclusions, in this order** (`CORE_EXTRACT_MORTALITY_STEPS`), each its own funnel
   step: `ANZRODIsSMR == 1`; age 16 and over; New Zealand out; first ICU admission of the
   stay (`AdmEpisode` 0 or 1, or `READMITTED == 0`); transfers in out (`ICU_SRCE` 5, 6);
   transfers out to another ICU out (`ICU_OUTCM` 5); palliative care / organ donation out
   (`TREAT_LMT` 3, 4). Then the study window (SES: before 2020; COVID: Jan 2016 to Jun 2022)
   and study-specific rules. **Do not assume the SMR flag removes other groups:** in a 2026
   extract `ANZRODIsSMR == 1` left readmissions and children in, although the CORE Portal's
   SMR rules exclude them. The papers each filtered only some of these explicitly, so check
   their cohorts before reusing their counts.
4. **Elective surgery:** `(PLAN_ICU == 1 & ELECT_SURG == 1) | ELECT == 1`
   (`is_planned_elective_surgery()`). The SES paper excluded these admissions; the COVID
   paper kept them and described them. Decide which the question needs.
5. **COVID-related admissions:** exclude when `PANDEMIC == 1` or the sub-diagnosis is one of
   the 22 pandemic-associated sub-codes (`is_pandemic_related()`; the list matches
   dictionary v7). Monthly COVID counts used sub-codes 204.02 and 213.02 with
   `PANDEMIC != 2`. Compare sub-codes as text with two decimals, not as floats.
6. **Diagnosis groups:** the same `case_when` in both papers (`diagnosis_group_ses()`, with
   the post-operative codes 1701-2201 the original missed now mapped).
7. **Table 1:** `tableone` stratified by the exposure; median (IQR) for AGE, APACHE scores,
   ANZROD and lengths of stay; standardised differences, not p-values.
8. **Model:** `glmer(DIED_HOSP ~ ANZROD + HospitalClassification + exposure + (1|SiteID))`,
   bobyqa optimiser. Exposure was IRSAD decile, remoteness and year (SES) or admission month
   as a factor (COVID). Odds ratios come from `tidy(..., effects = "fixed")` then `exp()`.
   In this kit: `fit_risk_adjusted_glmer()`, with ANZROD on the log-odds scale.
9. **Subgroups:** refit the same model on subsets (hospital type, state group, age 65+).
10. **Time series (COVID):** monthly adjusted odds ratios relative to the first month; then
    segmented regression for breakpoints, interrupted time series (step and slope change at
    March 2020), seasonal decomposition, ARIMA with step and ramp terms, and an EWMA chart
    of observed vs ANZROD-expected deaths (`ewma_observed_expected()`; ANZICS uses a weight of
    0.005). Build month numbers from dates (`months_since()`), never hard-coded positions.

### Traps found in real extracts

- `AdmEpisode`: 0 **and** 1 both mean the first ICU admission of the stay; readmissions are 2+.
- `ANZRODIsSMR == 1` does not remove readmissions or patients under 16.
- `DSITEID` is a de-identified site ID: use it as the site random effect; it cannot be
  matched to a named hospital.
- `TREAT_LMT` codes: 1 full active management, 2 treatment limitation order, 3 palliative
  care of a dying patient, 4 potential organ donation. Recorded on ICU admission only;
  code 5 (unknown) was retired in 2016 and may appear in older years.

## 6. Software and reporting

- Mixed models: R `lme4::glmer` through `apd_kit/r_glmer.py` (see risk-adjustment.md).
  Many earlier CORE papers used Stata.
- Report STROBE items, the funnel table, and odds ratios with 95% intervals. State which
  ANZROD version the extract carries.
- Results for a paper or presentation go to ANZICS CORE for approval first.
