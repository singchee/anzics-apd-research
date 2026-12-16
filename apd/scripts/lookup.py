"""Look up APD fields and codes without reading the whole schema.

Examples (run from anywhere):
  python lookup.py ICU_SRCE              one field: definition, type, range or codes, rules
  python lookup.py TEMPHI HRHI           several fields
  python lookup.py --search ventilat     fields whose name, title or definition contains the text
  python lookup.py --list                every field name with its title, one per line
  python lookup.py --diag 1207           an APACHE III-J diagnosis code
  python lookup.py --diag-search sepsis  diagnosis codes whose label contains the text
  python lookup.py --sub 501             sub-diagnosis codes under a diagnosis code
  python lookup.py --extract             names used in ANZICS CORE research extracts

Source: ANZICS CORE APD Data Dictionary, Version 7, October 2026 (assets/schema/).
"""
import argparse
import csv
import json
from pathlib import Path

SCHEMA = Path(__file__).resolve().parent.parent / "assets" / "schema"


def load_fields():
    """Return the field records keyed by upper-case field name."""
    fields = json.loads((SCHEMA / "apd_fields.json").read_text(encoding="utf-8"))["fields"]
    return {f["field"].upper(): f for f in fields}


def read_csv(name):
    """Return the rows of a CSV in assets/schema."""
    with open(SCHEMA / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def show_field(f):
    """Print one field in a compact, readable block."""
    print(f"## {f['field']}: {f['title']}")
    print(f"Definition: {f['definition']}")
    print(f"Type: {f['data_type']} | format {f['format']} | max length {f['max_length']}"
          + (f" | unit {f['unit']}" if f["unit"] else ""))
    if f["range_min"]:
        print(f"Range: {f['range_min']} to {f['range_max']}")
    elif f["permissible"]:
        print(f"Permissible: {f['permissible']}")
    if f["codes"]:
        group = None
        for c in f["codes"]:
            if c["group"] != group:
                group = c["group"]
                if group:
                    print(f"  {group}")
            print(f"  {c['code']} = {c['label']}")
    if f["string_positions"]:
        print("Positions: " + "; ".join(f"{i + 1}={p}" for i, p in enumerate(f["string_positions"])))
    if f["unknown_null"]:
        print(f"Unknown/null: {f['unknown_null']}")
    if f["validation_rule"]:
        print(f"Validation rule: {f['validation_rule']}")
    if f["validation_check"]:
        print(f"Validation check: {f['validation_check']}")
    flag = "held by ANZICS CORE, not submitted" if f["held_by_anzics_core"] else f"in minimum dataset: {f['in_minimum_dataset'] or 'not listed'}"
    print(f"({flag})\n")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("fields", nargs="*", help="field names, e.g. ICU_SRCE")
    p.add_argument("--search")
    p.add_argument("--list", action="store_true")
    p.add_argument("--diag")
    p.add_argument("--diag-search")
    p.add_argument("--sub")
    p.add_argument("--extract", action="store_true")
    a = p.parse_args()
    fields = load_fields()

    for name in a.fields:
        if name.upper() in fields:
            show_field(fields[name.upper()])
        else:
            close = [k for k in fields if name.upper() in k]
            print(f"No field called {name}." + (f" Did you mean: {', '.join(close)}?" if close else " Try --search."))
    if a.search:
        text = a.search.lower()
        hits = [f for f in fields.values() if text in (f["field"] + f["title"] + f["definition"]).lower()]
        for f in hits:
            print(f"{f['field']}: {f['title']}")
        print(f"({len(hits)} fields)")
    if a.list:
        for f in fields.values():
            print(f"{f['field']}: {f['title']}")
    if a.diag:
        for r in read_csv("codes/ap3diag.csv"):
            if r["AP3DIAG"] == a.diag:
                print(f"{r['AP3DIAG']} {r['label']} | {r['body_system']} | {r['operative']}"
                      + (" | ANZICS addition" if r["anzics_addition"] == "True" else ""))
    if a.diag_search:
        for r in read_csv("codes/ap3diag.csv"):
            if a.diag_search.lower() in r["label"].lower():
                print(f"{r['AP3DIAG']} {r['label']} | {r['body_system']} | {r['operative']}")
    if a.sub:
        for r in read_csv("codes/ap3_subcode.csv"):
            if r["AP3DIAG"] == a.sub:
                print(f"{r['AP3_SUBCODE']} {r['label_first_line']}")
    if a.extract:
        for r in read_csv("extract_names.csv"):
            print(f"{r['extract_name']} <- {r['submission_name']}: {r['meaning']} [{r['status']}]")


if __name__ == "__main__":
    main()
