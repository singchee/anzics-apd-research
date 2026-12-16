---
name: chris-research
description: CHRIS (Critical Health Resource Information System) ICU capacity data knowledge, used with secure-ai-research. Use for CHRIS, ICU Activity Index, ICU strain or bed-capacity work, or linking CHRIS to the ANZICS CCR survey.
---

# CHRIS harness

**Load `secure-ai-research` first.** This skill holds knowledge about CHRIS only. It has no
privacy or workflow rules of its own: those are all in `secure-ai-research`, which wins on any
conflict. If `secure-ai-research` is not available, stop and tell the user; do no CHRIS work
without it.

Source of this knowledge: Sing's PhD study 2 (repo `singchee/phd-2-strain-prediction`,
CHRIS 15 Apr 2020 to 31 Dec 2024). The repo's `docs/data_decisions.md` is the full log of every
inclusion choice; `notebooks/settings.py` holds the current campus lists and constants. Read
those when a detail below is not enough. Do not copy site-level lists out of them into outputs.

## What CHRIS is (read this first: it is not a patient registry)

- One row = **one field reported by one ICU campus at one time**. There are no patients and no
  admissions. Units report their census, acuity, open beds, queue and staffing, roughly once a
  day, at irregular times.
- **Every field is compulsory at each submission.** The raw data hold no blanks and no
  carried-forward values: a count of none is recorded as 0. Treat 0 as a real value. A blank, if
  one ever appears, is a data problem: count it and report it, never turn it into 0.
- **The unit that can be identified is the hospital, not a person.** `campusname` is the
  hospital's real name in plain text, not a code. For `secure-ai-research`'s checks, treat
  `campusname` as the identifier column, a single-campus result as a small cell, and a
  jurisdiction-by-hospital-type group with fewer than 5 campuses as a small cell (some
  jurisdictions have only a handful of ICUs). This is an inference about where disclosure risk
  sits, not a custodian rule: confirm with the custodian's own threshold.
- Linking is allowed when the study needs it: CHRIS campus names to CCR `SiteID`s, and CHRIS to
  other sources. Results from linked data still follow the small-cell handling above.

## Raw extract layout

- Long format. Columns (lower-cased on load): `campusname`, `jurisdiction`, `effectivefrom`
  (report time), `fieldname`, `value`. A `state` column appears in some extracts; drop it.
- Sing's extract comes as two files that overlap: `Raw_CHRIS_to_NOV2023.csv` (keep rows before
  1 Nov 2023 only) and `nov2023 to dec 2024.csv`. Concatenate after trimming the first.
- Dates are day-first (DD/MM/YYYY): parse with `dayfirst=True`. In the 2020 to 2024 extract
  none was blank or unreadable; check again on any new extract.
- New Zealand is in the file: `jurisdiction == "NewZealand"`. Remove it for Australian studies.
- `value` is text in places: convert with `to_numeric(errors="coerce")` and count what became
  blank (this should be none for the compulsory count fields).
- Exact duplicate rows exist; drop them. Count conflicting duplicates (same campus, time, field,
  different value) before choosing which to keep (none in 2020 to 2024).

## Field names changed wording over time (map every variant to one name)

| Standard name | Raw wordings seen |
|---|---|
| `bed_open` | "Open beds (ICU equivalent)"; "Presently open staffed and equipped ICU bed spaces (incl. vacant and occupied ICU beds)" |
| `HDU patients` | "HDU patients (under the care of ICU)"; "HDU/ICU 2 patients (under the care of ICU)"; both also with stray quote marks |
| `ICU due in` | "Patients awaiting admission to ICU" |
| `HDU due in` | "Patients awaiting admission to HDU"; "...to HDU/ICU 2" |
| `ICU staff unavailable` | "Critical care medical and nursing staff unavailable due to COVID exposure or illness" |
| `RRT` | "Renal replacement therapy" |
| `COVID Cases` | "Active COVID-19 cases", and every "Confirmed COVID ... ICU/HDU" wording **except** ones containing "Ventilat" |
| `ICU patients`, `Invasive ventilation`, `ECMO` | as named |

Strip whitespace from `fieldname` first. Other fields exist (PPE stock as text, ventilated COVID
cases, cleared COVID cases, COVID hospital admissions, isolation patients, spare ventilators);
check their wording variants the same way before using them. Run a value count of `fieldname`
on the user's extract (header-level, allowed) before writing the mapping.

## Campus name quirks

- Trailing spaces split one ICU into two series: always `str.strip()` campus names.
- Some ICUs changed name or operator mid-period, with a reporting gap at the change. Relabel the
  old name to the new one so each ICU is one series; the current list is `CAMPUS_RENAMES` in
  the PhD 2 `settings.py`.
- Campuses start and stop reporting: some stopped before late 2023, some (new hospitals) began
  late. Check each campus's first and last report before any time-split or trend.

## From irregular reports to a time series (only if the analysis needs one)

- The raw data are submissions, not a time series. Carrying values forward is an analysis
  choice, made only when building an hourly or daily series. PhD 2 did this: about 5.4% of its
  hours held a real submission; the rest were the last submission carried forward.
- Resample each campus to hourly, keeping the last value in each hour, labelled by hour end.
  Carry forward **within each campus only** (a whole-table forward fill leaks values between
  campuses) and for at most 24 hours.
- Keep a `fresh` flag (a real report this hour) and the time of the report each value came
  from. Any outcome in the future must count only values reported after the prediction time;
  otherwise a carried-forward value scores the present against itself.
- 12-hour windows ending 08:00 and 20:00 (handover) are the study's convention.

## ICU Activity Index (Pilcher and colleagues, Crit Care Med 2023)

`(ICU patients + COVID Cases + Invasive ventilation + RRT + ECMO) / bed_open`. HDU patients are
not counted. Published bands (left-closed): below 0.1 very quiet; 0.1 to 0.6 quiet; 0.6 to 1.1
intermediate; 1.1 to 1.6 busy; 1.6 and above very busy.

- Hours with blank or zero `bed_open` have no index: blank them, do not drop them silently.
- Values above 5 are implausible (data-entry errors): blank the hour. Call them "implausible",
  not "impossible": ICU patients exceed open beds in about 2.5% of hours.
- Two consistency checks worth counting (not removing by default): ICU patients above open
  beds; ventilation, RRT or ECMO above ICU plus HDU patients.
- 0 in a count is real (none on ventilation, none with COVID). An index is blank only where the
  analysis has no submission to use (no open beds, implausible, or past the carry-forward
  limit). Never record a blank index as "not busy".

## Linking to the ANZICS CCR survey (funded beds and hospital type)

- CCR gives `HospitalClassification` and `AvailableBedsTotal` (funded beds, used as "business as
  usual" beds) per `SurveyYear`. Survey year is the financial year ending 30 June:
  `fy = year + (month >= 7)`.
- The link goes through the ANZICS/CHRIS/CICM hospital list (`sitename_chris`, `siteid`).
  Exact name matching misses campuses (spacing, renamed hospitals): list the campuses that fail
  to link and resolve each one; never let a merge drop them silently.
- Some private ICUs are not in CCR at all: no classification or funded beds. Decide per study to
  exclude them or use the funded beds they reported to CHRIS (the two can disagree).
- Carry a survey value forward to later years, not backward, so campus-years before a campus's
  first survey have no funded beds. Report how many.

## Defaults worth knowing

- Study period in Sing's extract: 15 Apr 2020 to 31 Dec 2024; 196 Australian campuses in 8
  jurisdictions before renames and exclusions (192 after, in PhD 2). Check against any paper.
- CHRIS was set up in 2020 for COVID-19 surge planning, so how often units report may have
  changed over time (not yet measured). Count reports per campus per day by quarter before
  comparing periods.
- For a time-split validation, use one calendar cut-off for every campus, not one per campus.

## Data custodian

CHRIS data come from ANZICS. Confirm the approval covers the specific use, and that the
custodian approves results before any paper or presentation.
