# Rules for AI assistants in this APD project

This project analyses ANZICS CORE Adult Patient Database (APD) data, which is patient-level
health data. These rules apply to every task here, whether or not the anzics-apd-research skill
has been loaded.

## Privacy (always)

1. **Never open, read, print or summarise the real data.** It lives outside this folder, at
   the path in the `APD_DATA_PATH` environment variable. Do not look inside that path.
2. **Never run code that reads the real data.** Write it; the user runs it. Cells or
   scripts that touch real data are marked `# REAL DATA: run by the user`.
3. Write and test code against made-up data or the schema (`anzics-apd-research` skill:
   `scripts/lookup.py`).
4. Code that touches real data must only produce aggregate results: counts, rates, model
   estimates. Hide counts below 5 and mark them as below the threshold. No row-level
   output, no `head()`, no lists of identifiers, postcodes or dates.
5. Never print or plot hospital or site names. Site numbers only, and only in aggregate.
6. If an error message or output shows patient-level values, stop and tell the user
   instead of repeating them.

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
