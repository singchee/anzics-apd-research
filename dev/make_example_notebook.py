"""Builds assets/project_template/0 Example risk-adjusted mortality (glmer).ipynb from the cells below."""
import json
from pathlib import Path

def md(text): return {"cell_type": "markdown", "metadata": {}, "source": text.strip("\n")}
def code(text): return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": text.strip("\n")}

cells = [
md("""
# 0 Example risk-adjusted mortality (glmer)

The kit's standard pattern for "is X linked to hospital mortality once severity is accounted for?":
a mixed-effects logistic regression in R (`lme4::glmer`), called from this notebook.
The model is `DIED_HOSP ~ logit(ANZROD) + exposure + HospitalClassification + year + (1 | SiteID)`,
the pattern used in the ANZICS socioeconomic status paper (anzics-apd-research skill, references/risk-adjustment.md).

Sections 1 to 3 run on a made-up dataset with a known answer, to show the pattern recovers it.
Section 4 is the template for real data, run by the user only.

- **Reads:** nothing for the test; your APD extract (path from `APD_DATA_PATH`) for section 4
- **Writes:** `fixed_effects.csv`, `model_summary.csv` in `Output/Risk_Adjusted_glmer`

Hospital and patient names are never printed.
"""),
code("""
# Libraries, the kit's R helper, and versions printed so a rerun can be matched
%load_ext autotime
import os
from pathlib import Path

import numpy as np
import pandas as pd

from apd_kit.r_glmer import fit_risk_adjusted_glmer, find_rscript

OUTPUT_DIR = Path.cwd() / "Output" / "Risk_Adjusted_glmer"
SEED = 42  # fixed so the test dataset is the same on every run

print("pandas", pd.__version__, "| numpy", np.__version__, "| Rscript:", find_rscript())
"""),
md("""
## 1. Make a test dataset with a known answer

Made-up data shaped like an APD extract: 40 sites in four hospital classifications, a random
difference between sites, ANZROD risks, and a three-level exposure with **planted** odds ratios
of 1.00 (reference), 1.25 and 1.50. Deaths are drawn from those numbers, so the model should
find odds ratios close to 1.25 and 1.50. If it does not, the pattern is broken.
"""),
code("""
# draw sites, patients, risks and deaths from known values
rng = np.random.default_rng(SEED)
n_sites, n_patients = 40, 20_000
planted_or = {"low": 1.00, "middle": 1.25, "high": 1.50}

site_class = rng.choice(["Tertiary", "Metropolitan", "Rural / Regional", "Private"], size=n_sites, p=[0.3, 0.3, 0.25, 0.15])
site_effect = rng.normal(0, 0.3, size=n_sites)  # log-odds difference between sites
site_id = rng.integers(0, n_sites, size=n_patients)

test_rows = pd.DataFrame({
    "SiteID": site_id + 1,
    "HospitalClassification": site_class[site_id],
    "ANZROD": rng.beta(0.6, 5, size=n_patients).clip(0.001, 0.999),
    "exposure_group": rng.choice(list(planted_or), size=n_patients),
    "year": rng.integers(2015, 2020, size=n_patients),
})
log_odds = (np.log(test_rows["ANZROD"] / (1 - test_rows["ANZROD"]))
            + np.log(test_rows["exposure_group"].map(planted_or))
            + site_effect[site_id])
test_rows["DIED_HOSP"] = rng.binomial(1, 1 / (1 + np.exp(-log_odds)))

print("Rows:", len(test_rows), "| sites:", test_rows["SiteID"].nunique(), "| deaths:", int(test_rows["DIED_HOSP"].sum()))
del log_odds
"""),
md("""
## 2. Fit the model in R

`fit_risk_adjusted_glmer` sends only the model columns to R, runs `patterns/glmer_risk_adjusted.R`
and returns three aggregate tables. ANZROD enters as its log-odds (`anzrod_form="logit"`).
`nAGQ=1` (Laplace) is the default; section 3 reruns with the faster `nAGQ=0` used in the SES paper to show the answers agree.
"""),
code("""
# fit on the test rows, with reference levels set explicitly
fixed_effects, level_counts, model_summary = fit_risk_adjusted_glmer(
    test_rows,
    outcome="DIED_HOSP",
    exposures=["exposure_group"],
    covariates=["HospitalClassification", "year"],
    factors={"exposure_group": "low", "HospitalClassification": "Tertiary"},
    anzrod_form="logit",
    nAGQ=1,
)
print(model_summary.to_string())
fixed_effects.round(3)
"""),
md("""
## 3. Check the planted effects were recovered

Each planted odds ratio should sit inside the model's 95% interval. The fit is then repeated
with `nAGQ=0`; the exposure odds ratios should barely change.
"""),
code("""
# compare recovered odds ratios with the planted values
checks = []
for level in ["middle", "high"]:
    row = fixed_effects.set_index("term").loc[f"exposure_group{level}"]
    inside = row["ci_low"] <= planted_or[level] <= row["ci_high"]
    checks.append(inside)
    print(f"{level}: planted {planted_or[level]:.2f} | found {row['odds_ratio']:.2f} "
          f"({row['ci_low']:.2f} to {row['ci_high']:.2f}) | inside interval (should be True): {inside}")
if not all(checks):
    raise ValueError("A planted odds ratio fell outside its interval: check the R template before using it on real data.")

# repeat with the faster approximation
fixed_effects_agq0, _, _ = fit_risk_adjusted_glmer(
    test_rows, exposures=["exposure_group"], covariates=["HospitalClassification", "year"],
    factors={"exposure_group": "low", "HospitalClassification": "Tertiary"}, nAGQ=0,
)
shift = (fixed_effects.set_index("term")["odds_ratio"] - fixed_effects_agq0.set_index("term")["odds_ratio"]).abs()
print("Largest change in an odds ratio between nAGQ 0 and 1 (should be small):", round(shift.max(), 4))
"""),
md("""
## 4. Your data (run by you, not by the assistant)

Set `APD_DATA_PATH` to your extract outside this folder. Apply your exclusions in a funnel first
(SMR-eligible rows only: `ANZRODIsSMR == 1`). Replace `IRSEAD` with your exposure.
"""),
code("""
# REAL DATA: run by the user
# template for a real extract; left commented so it never runs by accident
# apd = pd.read_csv(os.environ["APD_DATA_PATH"], parse_dates=["ICU_AD_DTM"])
# apd = apd.query("ANZRODIsSMR == 1").assign(ANZROD=lambda d: d["ANZRODRiskofDeath_old"], year=lambda d: d["ICU_AD_DTM"].dt.year)
# fixed_effects, level_counts, model_summary = fit_risk_adjusted_glmer(
#     apd,
#     exposures=["IRSEAD"],
#     covariates=["HospitalClassification", "year"],
#     factors={"IRSEAD": "10", "HospitalClassification": "Tertiary"},
# )
"""),
md("""
## Save

Aggregate tables only.
"""),
code("""
# write the model results
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
fixed_effects.to_csv(OUTPUT_DIR / "fixed_effects.csv", index=False)
model_summary.to_csv(OUTPUT_DIR / "model_summary.csv")
print("Saved to", OUTPUT_DIR)
"""),
]

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
      "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
for i, c in enumerate(nb["cells"]):
    c["id"] = f"cell-{i}"
    c["source"] = [line + "\n" for line in c["source"].split("\n")]
    c["source"][-1] = c["source"][-1].rstrip("\n")
out = Path(__file__).resolve().parent.parent / "assets" / "project_template" / "0 Example risk-adjusted mortality (glmer).ipynb"
out.write_text(json.dumps(nb, indent=1))
print("wrote", out)
