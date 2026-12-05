# APD schema

Built from the **ANZICS CORE APD Data Dictionary, Version 7 (October 2026)** by
`scripts/parse_data_dictionary.py` and `scripts/build_schema.py`. The dictionary PDF itself
is not in this repo.

| File | What it holds |
|---|---|
| `apd_fields.csv` / `.json` | 114 submission fields: definition, type, format, length, unit, range, codes, Y/N string positions, minimum dataset flag, validation rules |
| `codes/ap3diag.csv` | 117 rows: APACHE III-J diagnosis codes (Appendix B non-operative, C post-operative) with body system, plus a "0 = no diagnosis" row in each |
| `codes/ap3_subcode.csv` | 493 sub-diagnosis codes (Appendix D); first line of each description only, 24 descriptions left to the PDF |
| `extract_names.csv` | Names used in ANZICS CORE research extracts, which differ from submission names |

## Known limits

- Built by reading the PDF's text layout. Spot-checked against the PDF, not checked line by
  line: report any mismatch.
- Validation rules are copied as text, not yet turned into code.
- `SiteID` and `HospitalClassification` are held by ANZICS CORE, not submitted by sites;
  their names come from a research extract.
- **Before this repo goes public:** the definitions and code lists are ANZICS's text. Ask
  ANZICS CORE whether they may be redistributed, or ship the build scripts only and let
  each user point them at their own copy of the dictionary.

## Rebuild

```
pdftotext -layout ANZICS-APD-Data-Dictionary-Version-7.pdf dd.txt
python scripts/parse_data_dictionary.py dd.txt dd_raw.json
python scripts/build_schema.py dd.txt dd_raw.json schema/
```
