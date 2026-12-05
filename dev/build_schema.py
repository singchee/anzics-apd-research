"""Build schema/ from the ANZICS APD Data Dictionary.

Steps (run from the repo root):
  pdftotext -layout ANZICS-APD-Data-Dictionary-Version-7.pdf dd.txt
  python scripts/parse_data_dictionary.py dd.txt dd_raw.json
  python scripts/build_schema.py dd.txt dd_raw.json schema/

Writes:
  schema/apd_fields.csv          one row per submission field
  schema/apd_fields.json         the same, with code lists as lists
  schema/codes/ap3diag.csv       APACHE III-J diagnosis codes (Appendix B and C)
  schema/codes/ap3_subcode.csv   APACHE III-J sub-diagnosis codes (Appendix D)
The dictionary itself is not copied into the repo.
"""
import csv
import json
import re
import sys
from pathlib import Path

txt_path, raw_path, out_dir = sys.argv[1], sys.argv[2], Path(sys.argv[3])
lines = [l.rstrip("\n").replace("\f", "") for l in open(txt_path, encoding="utf-8")]
raw = json.load(open(raw_path, encoding="utf-8"))
(out_dir / "codes").mkdir(parents=True, exist_ok=True)

DICTIONARY = "ANZICS CORE APD Data Dictionary, Version 7, October 2026"

# titles the layout parser cannot read cleanly, fixed by hand against the PDF
TITLE_FIXES = {
    "FIO2_O2SATLO": "Fraction of Inspired Oxygen (FiO2) at time of Lowest Oxygen Saturation",
    "AP3CO2O": "Partial Pressure of Carbon Dioxide using Worst Oxygenation: APACHE III-J",
    "RRHI_VENT": "Invasive Ventilation Status for Respiratory Rate (high)",
    "RRLO_VENT": "Invasive Ventilation Status for Respiratory Rate (low)",
}
# fields held centrally by ANZICS CORE: no submission name, so the research-extract name is used
HELD_BY_CORE = {"Hospital Identifier": "SiteID", "Hospital Classification": "HospitalClassification"}
# CHRON and COMORB are strings of Y/N, one character per condition, in the order the dictionary lists them
STRING_POSITIONS = {
    "CHRON": ["Respiratory", "Cardiovascular", "Liver", "Renal", "Immune disease", "Immunosuppressed"],
    "COMORB": ["AIDS", "Hepatic failure", "Lymphoma", "Metastatic cancer", "Leukaemia/Myeloma", "Immunosuppressed", "Cirrhosis"],
}
# Appendix A rows whose mandatory flag sits on a second line in the PDF
MANDATORY_FIXES = {"IND_ORIGIN": "Yes (conditional)", "PREG_GESTWK": "Yes (conditional)",
                   "PREG_STAT": "Yes (conditional)", "THROMB_THERAPY": "Yes (conditional)", "PLATHI": "Yes"}


def section(start_text, end_text):
    """Return the lines of the last appendix starting with start_text, up to end_text."""
    s = max(i for i, l in enumerate(lines) if l.startswith(start_text))
    e = min(i for i, l in enumerate(lines) if i > s and l.startswith(end_text))
    return lines[s:e]


# minimum data set flags from Appendix A
mandatory = {}
for l in section("Appendix A", "Appendix B"):
    m = re.match(r"^ ([A-Z][A-Z0-9_]{1,20}) ", l)
    if m:
        last = l.split()[-1]
        mandatory[m.group(1)] = "Yes" if last == "Yes" else ("No" if last == "No" else "")
mandatory.update(MANDATORY_FIXES)


def clean(values):
    """Join a multi-line attribute into one string."""
    return " ".join(v.strip() for v in (values or [])).replace("(s) ", "").strip()


def parse_codes(values):
    """Turn lines like '1 OT/Recovery' into [{'code': '1', 'label': 'OT/Recovery'}].

    A line ending in a colon heading (for example 'Verbal: Intubated (without sedation)') starts a
    sub-list; its codes carry that heading as 'group'. Other lines continue the label before.
    """
    codes, group = [], ""
    for v in values or []:
        v = re.sub(r"^\(s\)\s+", "", v.strip())
        m = re.match(r"^([0-9]{1,2}|[A-Z])\s+(.+)$", v)
        if m and not re.match(r"^\d+\s*[−-]\s*\d", v):
            # an "Unknown/null value" cell can sit on the same text line as the last code
            label = re.split(r"\s{2,}|Unknown/null value", m.group(2), flags=re.I)[0].strip()
            codes.append({"code": m.group(1), "label": label, "group": group})
        elif re.match(r"^[A-Z][A-Za-z ]+:", v):
            group = v
        elif re.match(r"^Unknown/null value", v, flags=re.I):
            continue
        elif codes and v and not v.endswith(";"):
            codes[-1]["label"] += " " + v
    return codes


def parse_range(text):
    """Pull 'min − max' numbers out of a permissible range, if there is one."""
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*[−–-]\s*(-?\d+(?:\.\d+)?)", text)
    return (m.group(1), m.group(2)) if m else ("", "")


fields = []
for r in raw:
    names = r["field_names"] or ([HELD_BY_CORE[r["title"]]] if r["title"] in HELD_BY_CORE else [])
    permissible = r.get("permissible") or []
    max_length = r.get("max_length") or []
    # one PDF layout puts the permissible values inside the max length cell
    if len(max_length) > 1 and not permissible:
        permissible = [re.sub(r"^Permissible Value\(s\)\s+", "", x) for x in max_length[1:]]
        max_length = max_length[:1]
    # a "Null value" label split over two lines in the PDF belongs to the unknown/null cell
    permissible = [p for p in permissible if not p.strip().startswith("Null value")]
    is_code = clean(r.get("representation_class")) == "Code" or clean(r.get("data_type")) == "Boolean"
    looks_like_codes = sum(bool(re.match(r"^(\(s\)\s+)?\d{1,2}\s+[A-Za-z]", p.strip())) for p in permissible) >= 2
    codes = parse_codes(permissible) if (is_code or looks_like_codes) else []
    range_text = clean(permissible) if not codes else ""
    # some sections swap the representation class and data type labels, so check both
    is_total = "Total" in (clean(r.get("representation_class")), clean(r.get("data_type"))) or clean(r.get("data_type")) == "Number"
    low, high = parse_range(range_text) if is_total else ("", "")
    for name in names:
        fields.append({
            "field": name,
            "title": TITLE_FIXES.get(name, r["title"]),
            "definition": r["definition"],
            "held_by_anzics_core": r["title"] in HELD_BY_CORE,
            "in_minimum_dataset": mandatory.get(name, ""),
            "representation_class": clean(r.get("representation_class")),
            "data_type": clean(r.get("data_type")),
            "format": clean(r.get("format")),
            "max_length": clean(max_length),
            "unit": clean(r.get("unit")),
            "range_min": low,
            "range_max": high,
            "permissible": range_text,
            "codes": codes,
            "string_positions": STRING_POSITIONS.get(name, []),
            "unknown_null": clean(r.get("unknown_null")),
            "validation_rule": clean(r.get("validation_rule")),
            "validation_check": clean(r.get("validation_check")),
            "element_version": clean(r.get("version")),
            "source_line": r["line"],
        })

json.dump({"source": DICTIONARY, "fields": fields}, open(out_dir / "apd_fields.json", "w", encoding="utf-8"),
          indent=1, ensure_ascii=False)
columns = [k for k in fields[0] if k not in ("codes", "string_positions")] + ["codes", "string_positions"]
with open(out_dir / "apd_fields.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=columns)
    w.writeheader()
    for x in fields:
        w.writerow({**x, "codes": "; ".join((f"[{c['group']}] " if c["group"] else "") + f"{c['code']}={c['label']}" for c in x["codes"]),
                    "string_positions": "; ".join(f"{i + 1}={p}" for i, p in enumerate(x["string_positions"]))})

# APACHE III-J diagnosis codes: Appendix B (non-operative) and C (post-operative)
diag = []
for appendix, end, operative in [("Appendix B", "Appendix C", "non-operative"), ("Appendix C", "Appendix D", "post-operative")]:
    group = ""
    for l in section(appendix, end):
        if re.match(r"^ [A-Z][A-Za-z/ ]+$", l) and "APD Data" not in l:
            group = l.strip()
        m = re.match(r"^\s{2,4}(\d{1,4})\s{2,}(.+?)(\s{2,}\(ANZICS Addition\))?\s*$", l)
        if m:
            diag.append({"AP3DIAG": m.group(1), "label": m.group(2).strip().rstrip("*"), "body_system": group,
                         "operative": operative, "anzics_addition": bool(m.group(3))})
with open(out_dir / "codes" / "ap3diag.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(diag[0]))
    w.writeheader()
    w.writerows(diag)

# APACHE III-J sub-diagnosis codes: Appendix D (first line of each description only)
sub = []
for l in section("Appendix D", "Appendix E"):
    m = re.search(r"\b(\d{3,4}\.\d{2})\s{2,}(.+?)\s*$", l)
    if m:
        sub.append({"AP3_SUBCODE": m.group(1), "AP3DIAG": m.group(1).split(".")[0], "label_first_line": m.group(2).strip()})
    elif re.search(r"\b(\d{3,4}\.\d{2})\s*$", l):
        code = re.search(r"\b(\d{3,4}\.\d{2})\s*$", l).group(1)
        sub.append({"AP3_SUBCODE": code, "AP3DIAG": code.split(".")[0], "label_first_line": "(description on the line above in the PDF)"})
with open(out_dir / "codes" / "ap3_subcode.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(sub[0]))
    w.writeheader()
    w.writerows(sub)

print("fields:", len(fields), "| diagnosis codes:", len(diag), "| sub-diagnosis codes:", len(sub))
missing_from_a = sorted(set(mandatory) - {x["field"] for x in fields})
print("In Appendix A but not parsed as a field (should be empty):", missing_from_a)
