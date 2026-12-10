"""Derived variables and cohort rules for APD-format data, written out literally so a clinician can check them.

Field names follow the submission names in the ANZICS APD Data Dictionary v7 (schema/apd_fields.csv).
ANZICS CORE research extracts can carry ready-made columns (for example DIED_HOSP, READMITTED,
ANZRODIsSMR, ICU_AD_DTM). Where CORE supplies one, use CORE's version and say so; these functions
are for when it does not. See schema/extract_names.csv.
"""
import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Code values used below (APD Data Dictionary v7)
# ---------------------------------------------------------------------------
ICU_SRCE_OT = 1               # OT/Recovery
ICU_SRCE_ED = 2               # Accident & Emergency
ICU_SRCE_WARD = 3             # Ward
ICU_SRCE_SAME_HOSP_ICU = 4    # Other ICU, same hospital
ICU_SRCE_OTHER_HOSP = 5       # Other hospital
ICU_SRCE_OTHER_HOSP_ICU = 6   # Other hospital ICU
ICU_OUTCM_DIED = 2
ICU_OUTCM_TO_OTHER_ICU = 5
ICU_OUTCM_TO_OTHER_HOSP = 6
HOSP_OUTCM_DIED = 2
TREAT_LMT_PALLIATIVE = 3      # palliative care of a dying patient
TREAT_LMT_ORGAN_DONATION = 4  # potential organ donation
CFS_FRAIL_FROM = 5            # Clinical Frailty Scale 5 (mildly frail) and above counted as frail
CHRON_POSITIONS = ["Respiratory", "Cardiovascular", "Liver", "Renal", "Immune disease", "Immunosuppressed"]
COMORB_POSITIONS = ["AIDS", "Hepatic failure", "Lymphoma", "Metastatic cancer", "Leukaemia/Myeloma",
                    "Immunosuppressed", "Cirrhosis"]


# ---------------------------------------------------------------------------
# Admission type
# ---------------------------------------------------------------------------
def is_planned_elective_surgery(df):
    """True for a planned ICU admission after elective surgery: (PLAN_ICU == 1 AND ELECT_SURG == 1) OR ELECT == 1.

    ELECT_SURG alone is not enough: an elective operation can lead to an unplanned ICU admission after
    an intra-operative complication (dictionary examples for ELECT_SURG and PLAN_ICU). The APACHE II
    chronic health points use the same pair. ELECT is a legacy elective-admission flag that CORE
    research extracts still carry for older years; it is OR'd in when present, as in the SES (2025)
    and COVID (2023) papers. Missing flags count as 0.
    """
    plan = df["PLAN_ICU"].fillna(0) == 1
    elect_surg = df["ELECT_SURG"].fillna(0) == 1
    elect = df["ELECT"].fillna(0) == 1 if "ELECT" in df.columns else False
    return (plan & elect_surg) | elect


def admission_type(df):
    """Return 'elective surgical', 'emergency surgical' or 'non-surgical' for each admission.

    Elective surgical = is_planned_elective_surgery(). Surgical = ICU source OT/Recovery, or a
    post-operative diagnosis (code 1200 and above) after transfer straight from another hospital's theatre.
    """
    elective = is_planned_elective_surgery(df)
    surgical = (df["ICU_SRCE"] == ICU_SRCE_OT) | (df["AP3DIAG"] >= 1200)
    return pd.Series(np.select([elective, surgical], ["elective surgical", "emergency surgical"],
                               default="non-surgical"), index=df.index)


def is_interhospital_transfer_in(df):
    """True when the admission came from another hospital (ICU source 5 or 6)."""
    return df["ICU_SRCE"].isin([ICU_SRCE_OTHER_HOSP, ICU_SRCE_OTHER_HOSP_ICU])


def is_transfer_out(df):
    """True when the patient left ICU for another ICU or another hospital, so the hospital outcome is not this hospital's."""
    return df["ICU_OUTCM"].isin([ICU_OUTCM_TO_OTHER_ICU, ICU_OUTCM_TO_OTHER_HOSP])


def is_palliative_or_donation(df):
    """True when the admission goal was palliative care of a dying patient or potential organ donation."""
    return df["TREAT_LMT"].isin([TREAT_LMT_PALLIATIVE, TREAT_LMT_ORGAN_DONATION])


# APACHE III-J sub-diagnosis codes labelled "associated with suspected or confirmed pandemic infection".
# Same 22 codes as the COVID (2023) paper's list; checked against Data Dictionary v7 on 5 Dec 2026.
PANDEMIC_SUBCODES = ["101.03", "102.03", "104.02", "106.05", "107.06", "110.02", "203.02", "204.02",
                     "206.02", "208.02", "209.02", "210.03", "212.03", "213.02", "301.05", "404.04",
                     "501.07", "503.02", "704.12", "901.08", "1101.10", "1102.02"]
PANDEMIC_TESTED_POSITIVE = 1
PANDEMIC_START = "2020-03-01"  # national emergency declared; the COVID paper's start of the pandemic period


def subcode_text(series):
    """Sub-diagnosis codes as text with two decimals, so 1101.1 and 1101.10 match (never compare them as floats)."""
    return pd.to_numeric(series, errors="coerce").map(lambda x: "" if pd.isna(x) else f"{x:.2f}")


def is_pandemic_related(df):
    """True when the patient tested positive (PANDEMIC == 1) or the sub-diagnosis is a pandemic-associated code."""
    positive = df["PANDEMIC"] == PANDEMIC_TESTED_POSITIVE if "PANDEMIC" in df.columns else False
    return positive | subcode_text(df["AP3_SUBCODE"]).isin(PANDEMIC_SUBCODES)


# ---------------------------------------------------------------------------
# Readmissions within one hospital stay
# ---------------------------------------------------------------------------
def icu_episode_number(df, site="SiteID"):
    """Number each ICU admission within one hospital stay (1 = index admission).

    A hospital stay is the same site, PATIENTID and hospital admission date. PATIENTID is the
    hospital's record number, so it only identifies a person within one site.
    """
    order = df.sort_values([site, "PATIENTID", "HOSP_AD_DT", "ICU_AD_DT", "ICU_AD_TM"])
    numbers = order.groupby([site, "PATIENTID", "HOSP_AD_DT"]).cumcount() + 1
    return numbers.reindex(df.index)


# ---------------------------------------------------------------------------
# Outcomes and times
# ---------------------------------------------------------------------------
def died_in_hospital(df):
    """1 if HOSP_OUTCM is 'died', 0 if another outcome is recorded, missing if none is recorded."""
    return df["HOSP_OUTCM"].map(lambda x: np.nan if pd.isna(x) else int(x == HOSP_OUTCM_DIED))


def died_in_icu(df):
    """1 if ICU_OUTCM is 'died in ICU', 0 if another outcome is recorded, missing if none is recorded."""
    return df["ICU_OUTCM"].map(lambda x: np.nan if pd.isna(x) else int(x == ICU_OUTCM_DIED))


def combine_date_time(date, time):
    """Join a DD/MM/YYYY date column and an HH:MM time column into one timestamp."""
    return pd.to_datetime(date.astype("string") + " " + time.astype("string"), format="%d/%m/%Y %H:%M", errors="coerce")


def hours_between(start, end):
    """Hours from start to end; negative or impossible values become missing."""
    hours = (end - start).dt.total_seconds() / 3600
    return hours.where(hours >= 0)


# ---------------------------------------------------------------------------
# Time: month series and periods (instead of hard-coded series numbers)
# ---------------------------------------------------------------------------
def admission_month(admit_datetime):
    """Calendar month of ICU admission as a pandas Period (2020-03), for monthly series and month factors."""
    return pd.to_datetime(admit_datetime).dt.to_period("M")


def months_since(admit_datetime, start):
    """Whole months from start (0 in the start month, negative before), for segmented and interrupted time series."""
    month = admission_month(admit_datetime)
    start = pd.Period(start, freq="M")
    return month.map(lambda m: (m - start).n)


def ewma_observed_expected(died, risk, weight=0.005, start=None, limit_sd=3):
    """Exponentially weighted moving averages of observed deaths and ANZROD-expected deaths, with control limits.

    Rows must be in admission order. weight 0.005 is the value ANZICS CORE uses (noted in the COVID
    paper's code); smaller weights smooth more. start defaults to the mean risk. Returns a table with
    ewma_observed, ewma_expected, lower and upper limits.
    """
    died = pd.Series(died).astype(float).to_numpy()
    risk = pd.Series(risk).astype(float).to_numpy()
    obs = exp = float(np.nanmean(risk)) if start is None else start
    var = 0.0
    rows = []
    for d, r in zip(died, risk):
        obs = obs * (1 - weight) + weight * d
        exp = exp * (1 - weight) + weight * r
        var = weight ** 2 * r * (1 - r) + (1 - weight) ** 2 * var
        rows.append((obs, exp, exp - limit_sd * np.sqrt(var), exp + limit_sd * np.sqrt(var)))
    return pd.DataFrame(rows, columns=["ewma_observed", "ewma_expected", "lower", "upper"])


# ---------------------------------------------------------------------------
# Chronic health strings and frailty
# ---------------------------------------------------------------------------
def unpack_yn_string(series, positions, prefix):
    """Split a Y/N string such as CHRON ('NNYNNN') into one 0/1 column per condition, in dictionary order."""
    padded = series.fillna("").astype(str).str.upper().str.pad(len(positions), side="right", fillchar="N")
    out = pd.DataFrame(index=series.index)
    for i, name in enumerate(positions):
        col = prefix + name.lower().replace(" ", "_").replace("/", "_")
        out[col] = (padded.str[i] == "Y").astype(int)
    return out


def is_frail(df):
    """1 if Clinical Frailty Scale is 5 or more, 0 if 1 to 4, missing if not recorded."""
    return df["FRAILTY"].map(lambda x: np.nan if pd.isna(x) else int(x >= CFS_FRAIL_FROM))


# ---------------------------------------------------------------------------
# Diagnosis groups
# ---------------------------------------------------------------------------
def diagnosis_group_ses(ap3diag):
    """APACHE III-J diagnosis groups from the ANZICS SES paper (singchee/ANZICS-SES, 01 Tidying), completed.

    Cardiac surgery (1206-1210, 1212) is split from other cardiovascular codes; haematological
    (800s), musculoskeletal/skin (1100s) and missing (0) go to Other.
    The original left post-operative codes 1701-2201 blank (NA). They are added here:
    renal/genitourinary surgery (1700s) to Renal, post-operative metabolic (2201) to Metabolic,
    gynaecological (1800s), orthopaedic/skin (1900s) and haematological (2101) to Other.
    """
    d = ap3diag
    conditions = [
        d.between(100, 199) | d.isin([1202, 1203, 1204, 1205, 1211, 1213]),
        d.isin([1206, 1207, 1208, 1209, 1210, 1212]),
        d.between(200, 299) | d.between(1300, 1399),
        d.between(300, 399) | d.between(1400, 1499),
        d.between(400, 499) | d.between(1500, 1599),
        d.between(500, 599),
        d.between(600, 699) | d.between(1600, 1699),
        d.between(700, 799) | (d == 2201),
        d.between(900, 999) | d.between(1700, 1799),
        d.between(1000, 1199) | d.between(800, 899) | d.between(1800, 1999) | (d == 2101) | (d == 0),
    ]
    labels = ["CVS", "CardiacSurg", "Respiratory", "GastroIntestinal", "Neuro", "Sepsis", "Trauma",
              "Metabolic", "Renal", "Other"]
    return pd.Series(np.select(conditions, labels, default="Unmapped"), index=d.index)


# ---------------------------------------------------------------------------
# Funnel: apply exclusions one at a time and count them
# ---------------------------------------------------------------------------
def apply_funnel(df, steps):
    """Apply (description, keep_mask_function) steps in order; return the kept rows and a funnel table."""
    rows = [{"step": "All admissions supplied", "removed": 0, "remaining": len(df)}]
    for description, keep in steps:
        mask = keep(df).fillna(False).astype(bool)
        rows.append({"step": description, "removed": int((~mask).sum()), "remaining": int(mask.sum())})
        df = df[mask]
    return df, pd.DataFrame(rows)


def is_first_icu_admission(df):
    """True for the first ICU admission of the hospital stay.

    Uses AdmEpisode when the extract has it: 0 and 1 BOTH mean a first admission, 2 and above are
    readmissions (found in a 2026 extract). Falls back to READMITTED == 0.
    """
    if "AdmEpisode" in df.columns:
        return df["AdmEpisode"].fillna(0) <= 1
    return df["READMITTED"].fillna(0) == 0


# Steps for a CORE research extract, in the order of Sing's papers (SES 2025, COVID 2023).
# Do NOT rely on ANZRODIsSMR to remove other groups: in a 2026 extract the flag did not remove
# readmissions or children, whatever the CORE Portal's SMR rules say. Every exclusion is its own step.
CORE_EXTRACT_MORTALITY_STEPS = [
    ("Eligible for the ANZROD SMR (ANZRODIsSMR == 1)", lambda d: d["ANZRODIsSMR"] == 1),
    ("Adults (age 16 and over)", lambda d: d["AGE"] >= 16),
    ("Australian ICUs only (New Zealand excluded)", lambda d: d["JurisdictionName"] != "NZ"),
    ("First ICU admission of the hospital stay (readmissions removed)", is_first_icu_admission),
    ("Not an inter-hospital transfer in (ICU_SRCE not 5 or 6)", lambda d: ~is_interhospital_transfer_in(d)),
    ("Not transferred out to another ICU (ICU_OUTCM != 5)", lambda d: d["ICU_OUTCM"] != ICU_OUTCM_TO_OTHER_ICU),
    ("Not admitted for palliative care or organ donation", lambda d: ~is_palliative_or_donation(d)),
]

# the exclusions most ANZICS CORE mortality papers share, from submission fields; drop or add steps to suit the question
STANDARD_MORTALITY_STEPS = [
    ("Adults (age 16 and over)", lambda d: d["AGE"] >= 16),
    ("Index ICU admission in the hospital stay (readmissions removed)", lambda d: d["icu_episode"] == 1),
    ("Not an inter-hospital transfer in (counted at the sending hospital)", lambda d: ~is_interhospital_transfer_in(d)),
    ("Not admitted for palliative care or organ donation", lambda d: ~is_palliative_or_donation(d)),
    ("Hospital outcome recorded", lambda d: d["HOSP_OUTCM"].notna()),
    ("Diagnosis recorded (needed for ANZROD)", lambda d: d["AP3DIAG"].fillna(0) > 0),
]
