"""Parse the ANZICS APD Data Dictionary (pdftotext -layout output) into one record per field.

Usage: python scripts/parse_data_dictionary.py apd_dd_v7.txt schema/apd_fields_raw.json
The output is a first pass: schema/apd_fields.yaml is the checked version.
"""
import json
import re
import sys

KEYS = [
    ("version", r"Version"),
    ("data_item_type", r"Data item type"),
    ("representation_class", r"Representation class"),
    ("data_type", r"Data type"),
    ("format", r"Format"),
    ("max_length", r"Maximum (?:field size|character length|characters? length|length)"),
    ("permissible", r"Permissible (?:value\(s\)|values|value|range)"),
    ("unknown_null", r"Unknown/Null value"),
    ("unit", r"Unit of measure"),
    ("validation_rule", r"Validation rule"),
    ("validation_check", r"Validation check"),
    ("reference", r"Reference"),
]
KEY_RE = re.compile(r"^\s{0,3}(" + "|".join(p for _, p in KEYS) + r")\b\s*(.*)$")
FOOTER_RE = re.compile(r"APD Data Dictionary Version|^\s*ANZICS CORE\s*$|^\f")
CODE_RE = re.compile(r"\b([A-Z][A-Z0-9_]{1,24})\b")

lines = [l.rstrip("\n").replace("\f", "") for l in open(sys.argv[1], encoding="utf-8")]
anchors = [i for i, l in enumerate(lines) if l.strip() in ("Technical Attributes", "Value Domain Attributes")]

records = []
for n, a in enumerate(anchors):
    # look back to the section title: the nearest line written from the left margin
    title_i = a - 1
    while title_i > 0 and (not lines[title_i].strip() or lines[title_i].startswith(" ") or FOOTER_RE.search(lines[title_i])):
        title_i -= 1
    title = lines[title_i].strip()
    head = lines[title_i + 1:a]
    def_lines, in_def = [], False
    for l in head:
        s_ = l.strip()
        if s_.startswith("Definition"):
            in_def = True
            def_lines.append(s_[len("Definition"):].strip())
        elif in_def and l.startswith(" " * 20) and s_:
            def_lines.append(s_)
        elif in_def:
            in_def = False
    # a long definition can start on the line above the "Definition" label in the PDF
    d_i = next((i for i, l in enumerate(head) if l.strip().startswith("Definition")), None)
    above = []
    if d_i is not None:
        j = d_i - 1
        while j >= 0 and head[j].startswith(" " * 20) and head[j].strip():
            above.insert(0, head[j].strip())
            j -= 1
    definition = " ".join(above + [x for x in def_lines if x])
    names = []
    in_names = False
    for l in head:
        s = l.strip()
        if re.match(r"Field\s+[Nn]ame", s):
            in_names = True
            rest = re.sub(r"Field\s+[Nn]ames?", "", s)
            names += [t for t in CODE_RE.findall(rest.split("  ")[0] if rest else "")]
            names += [t for t in CODE_RE.findall(rest)[:1] if t not in names]
            continue
        if s.startswith("Field") and not s.startswith("Field name"):
            in_names = True
            names += CODE_RE.findall(s[len("Field"):].split("   ")[0] + " " + " ".join(s.split()[1:2]))
            continue
        if in_names and s.startswith("Names"):
            names += CODE_RE.findall(" ".join(s.split()[1:2]))
            continue
        if in_names and s and re.match(r"^[A-Z][A-Z0-9_]+\s", s):
            names.append(s.split()[0])
        if re.fullmatch(r"[A-Z][A-Z0-9_]{2,}", s):
            names.append(s)
    # forward to the end of the technical block
    end = a + 1
    stop = anchors[n + 1] if n + 1 < len(anchors) else len(lines)
    while end < stop and not lines[end].strip().startswith("Data Element Attributes"):
        end += 1
    attrs, key = {}, None
    for l in lines[a + 1:end]:
        if FOOTER_RE.search(l) or not l.strip():
            continue
        m = KEY_RE.match(l)
        if m:
            label = m.group(1)
            key = next(k for k, p in KEYS if re.fullmatch(p, label))
            attrs[key] = [m.group(2).strip()]
        elif key:
            attrs[key].append(l.strip())
    body = "\n".join(lines[end:stop])
    records.append({
        "title": title,
        "field_names": list(dict.fromkeys(n for n in names if n not in {"APD", "ICU", "HDU"})),
        "definition": definition,
        **{k: [x for x in v if x] for k, v in attrs.items()},
        "collection_and_context": body[:4000],
        "line": a + 1,
    })

json.dump(records, open(sys.argv[2], "w"), indent=1, ensure_ascii=False)
print(len(records), "sections")
for r in records:
    print(r["line"], "|", r["title"][:45], "|", r["field_names"])
