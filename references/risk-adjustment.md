# Risk-adjusted mortality on APD data

Part of the anzics-apd-research skill. Use this pattern whenever
the question is "is X linked to hospital (or ICU) mortality once illness severity is
accounted for?"

## The model

```
DIED_HOSP ~ logit(ANZROD) + exposure + HospitalClassification [+ year] + (1 | SiteID)
```

- **ANZROD** (ANZICS's risk-of-death model) carries the patient's severity. It already
  contains age, diagnosis, physiology, chronic conditions, admission source and treatment
  limitations. Do not add those variables again as confounders. If the question needs one
  of them on its own (for example age), use ANZROD's component variables without that one,
  and say so.
- **logit(ANZROD)** is the default: a predicted risk acts as a straight line on the
  log-odds scale. Use `anzrod_form="logit_spline"` if calibration bends, and
  `anzrod_form="raw"` only to reproduce the published SES paper.
- **HospitalClassification** (tertiary, metropolitan, rural/regional, private) is a fixed
  effect: it explains part of the difference between sites.
- **SiteID** is a random intercept: patients in the same ICU are alike.
- **year** as a covariate when the period is long, because ANZROD calibration drifts.
- Say which ANZROD version the extract carries (for example `ANZRODRiskofDeath_old`) in
  the notebook's markdown.

## Rows

- SMR-eligible rows only (`ANZRODIsSMR == 1`), so ANZROD is defined and readmissions are
  handled the way ANZICS handles them for the SMR.
- Exclusions are applied one at a time and counted in a funnel table.

## How to run it

Call `apd_kit.r_glmer.fit_risk_adjusted_glmer()` from the notebook. It runs the fixed R
template `apd_kit/glmer_risk_adjusted.R` (R's `lme4::glmer`) and returns aggregate
tables only. Do not write a new glmer call, and do not swap in a Python mixed model.

- List every categorical variable in `factors=` with its reference level, so its counts
  are checked against the small-count rule.
- Default `nAGQ=1` (the Laplace approximation, lme4's default). `nAGQ=0` is faster and was
  used in the SES paper; use it only when a model takes too long, and say so.
- Read `model_summary["fit_warnings"]`. Anything other than "none" must be reported to the
  user before the results are used.

## Reporting

- Odds ratios from this model are **within-site** (conditional) odds ratios. Say so.
- Report the median odds ratio for how much sites differ.
- A level marked `below_min_cell` has fewer than 5 rows or events: report it as below
  the threshold and let the user decide whether to group levels.
- Before a real-data result goes into a paper or talk, ANZICS CORE must approve it.

## Never

- Never run the real-data cells. Write the code against the synthetic data; the user
  runs it on real data.
- Never print rows, `head()`, or unique values of identifying columns.
