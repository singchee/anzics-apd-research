# Rules for AI assistants in this APD project

This project analyses ANZICS CORE Adult Patient Database (APD) data, which is patient-level
health data.

## Privacy (always)

The privacy and workflow rules live in one place: the **aggregate-research** skill. Load it
and follow it on every task here, whether or not the anzics-apd-research skill is loaded.

If the aggregate-research skill is not available, do not open, read or run code on the data
in `APD_DATA_PATH`. Stop and tell the user.

## Method (defaults; change only with a stated reason)

- Use the anzics-apd-research skill for APD field definitions, cohort rules and models.
- Elective surgical admission = `PLAN_ICU == 1` AND `ELECT_SURG == 1`.
- Mortality models: `apd_kit.r_glmer.fit_risk_adjusted_glmer()`, log-odds of ANZROD plus
  hospital type, with site as a random intercept.
- Apply exclusions one at a time with `apd_kit.derive.apply_funnel()` and report the funnel.

## Publication

Results from ANZICS registry data must be approved by ANZICS CORE before they appear in a
paper or presentation. The user is responsible for their own ethics approval and data
agreement.
