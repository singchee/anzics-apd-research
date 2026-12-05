"""Run the risk-adjusted glmer pattern (apd_kit/glmer_risk_adjusted.R) in R from a notebook.

Only aggregate results come back to Python: odds ratios, counts per factor level
(small counts hidden) and a model summary. The rows passed to R are written to a
temporary folder outside the project and deleted as soon as R finishes.

Why Rscript and not rpy2: rpy2 (the usual way to run R inside Python, and what pymer4
uses) has no ready-made Windows build for Python 3.13 and needs Rtools to compile.
Running R as a separate program works the same on Windows, Mac and Linux.
"""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pandas as pd

R_TEMPLATE = Path(__file__).resolve().parent / "glmer_risk_adjusted.R"


def find_rscript():
    """Return the path to Rscript: PATH first, then the newest R under Program Files (Windows), then the usual Mac places."""
    on_path = shutil.which("Rscript")
    if on_path:
        return on_path
    # a machine-wide Windows install is not always on PATH; pick the newest version folder
    windows = sorted(Path("C:/Program Files/R").glob("R-*/bin/Rscript.exe"),
                     key=lambda p: [int(x) for x in p.parts[-3].split("-")[1].split(".") if x.isdigit()])
    mac = [Path("/Library/Frameworks/R.framework/Resources/bin/Rscript"),
           Path("/opt/homebrew/bin/Rscript"), Path("/usr/local/bin/Rscript")]
    for candidate in [*reversed(windows), *mac]:
        if candidate.exists():
            return str(candidate)
    raise RuntimeError(
        "Rscript was not found. Install R and the lme4, jsonlite and arrow packages "
        "(README: Setting up R), then restart the kernel."
    )


def _write_rows(rows, folder):
    """Write the model rows as parquet when pyarrow is installed (fast on millions of rows), otherwise CSV."""
    try:
        import pyarrow  # noqa: F401
        path = folder / "model_rows.parquet"
        rows.to_parquet(path, index=False)
    except ImportError:
        path = folder / "model_rows.csv"
        rows.to_csv(path, index=False)
    return path


def fit_risk_adjusted_glmer(
    data,
    outcome="DIED_HOSP",
    exposures=(),
    covariates=("HospitalClassification",),
    factors=None,
    site="SiteID",
    anzrod="ANZROD",
    anzrod_form="logit",
    nAGQ=1,
    min_cell=5,
):
    """Fit outcome ~ ANZROD + exposures + covariates + (1 | site); return the three result tables."""
    # only the columns the model needs leave the notebook
    columns = list(dict.fromkeys([outcome, anzrod, site, *exposures, *covariates]))
    missing = [c for c in columns if c not in data.columns]
    if missing:
        raise ValueError(f"These model columns are not in the data: {missing}")

    spec = {
        "outcome": outcome,
        "exposures": list(exposures),
        "covariates": list(covariates),
        "factors": {k: str(v) for k, v in (factors or {}).items()},
        "site": site,
        "anzrod": anzrod,
        "anzrod_form": anzrod_form,
        "nAGQ": nAGQ,
        "min_cell": min_cell,
    }

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        rows_path = _write_rows(data[columns], tmp)
        # settings go in a file, not on the command line: Rscript on Windows breaks arguments containing double quotes
        (tmp / "spec.json").write_text(json.dumps(spec))

        result = subprocess.run(
            [find_rscript(), str(R_TEMPLATE), str(tmp / "spec.json"), str(rows_path), str(tmp)],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            # the end of R's message is enough to see what went wrong
            raise RuntimeError("R stopped with an error:\n" + "\n".join(result.stderr.strip().splitlines()[-15:]))

        fixed_effects = pd.read_csv(tmp / "fixed_effects.csv")
        level_counts = pd.read_csv(tmp / "level_counts.csv")
        model_summary = pd.read_csv(tmp / "model_summary.csv").set_index("item")["value"]

    return fixed_effects, level_counts, model_summary
