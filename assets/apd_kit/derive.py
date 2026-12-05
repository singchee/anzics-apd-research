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
def admission_type(df):
    """Return 'elective surgical', 'emergency surgical' or 'non-surgical' for each admission.

    Elective surgical = PLAN_ICU == 1 AND ELECT_SURG == 1. ELECT_SURG alone is not enough: an elective
    operation can lead to an unplanned ICU admission after an intra-operative complication
    (dictionary examples for ELECT_SURG and PLAN_ICU). The APACHE II chronic health points use the
    same pair. Surgical = ICU source OT/Recovery, or a post-operative diagnosis (code 1200 and above)
    after transfer straight from another hospital's theatre.
    """
    elective = (df["PLAN_ICU"] == 1) & (df["ELECT_SURG"] == 1)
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


# the exclusions most ANZICS CORE mortality papers share; drop or add steps to suit the question
STANDARD_MORTALITY_STEPS = [
    ("Adults (age 16 and over)", lambda d: d["AGE"] >= 16),
    ("Index ICU admission in the hospital stay (readmissions removed)", lambda d: d["icu_episode"] == 1),
    ("Not an inter-hospital transfer in (counted at the sending hospital)", lambda d: ~is_interhospital_transfer_in(d)),
    ("Not admitted for palliative care or organ donation", lambda d: ~is_palliative_or_donation(d)),
    ("Hospital outcome recorded", lambda d: d["HOSP_OUTCM"].notna()),
    ("Diagnosis recorded (needed for ANZROD)", lambda d: d["AP3DIAG"].fillna(0) > 0),
]
