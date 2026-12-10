"""Set up an APD analysis project: copy the helper code and the always-on rules into it.

Usage:  python init_project.py PROJECT_FOLDER
        python init_project.py PROJECT_FOLDER --force     overwrite files the kit wrote before

It copies:
  apd_kit/             derived variables, exclusion funnel, R model runner and R template
  AGENTS.md            privacy and method rules every assistant reads on every task
  CLAUDE.md            points Claude Code at AGENTS.md
  environment.yml      Python + R + lme4 + arrow in one conda environment
  0 Example risk-adjusted mortality (glmer).ipynb   worked example on made-up data
  .gitignore           keeps data files out of git
Existing files are left alone unless --force is given; AGENTS.md is never overwritten
(add the kit's rules to yours by hand if you already have one).
"""
import argparse
import shutil
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
GITIGNORE_LINES = ["*.csv", "*.parquet", "*.xlsx", "*.sav", "*.dta", "*.rds", ".env", "__pycache__/",
                   ".ipynb_checkpoints/"]
CLAUDE_MD = "Read and follow AGENTS.md in this folder before doing anything else.\n\n@AGENTS.md\n"


def copy(src, dst, force):
    """Copy a file or folder unless it already exists (or force is set); report what happened."""
    if dst.exists() and not force:
        print("kept (already there):", dst.name)
        return
    if src.is_dir():
        shutil.copytree(src, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    else:
        shutil.copy2(src, dst)
    print("added:", dst.name)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("project")
    p.add_argument("--force", action="store_true")
    a = p.parse_args()
    project = Path(a.project).expanduser().resolve()
    project.mkdir(parents=True, exist_ok=True)

    copy(ASSETS / "apd_kit", project / "apd_kit", a.force)
    copy(ASSETS / "project_template" / "environment.yml", project / "environment.yml", a.force)
    copy(ASSETS / "project_template" / "0 Example risk-adjusted mortality (glmer).ipynb",
         project / "0 Example risk-adjusted mortality (glmer).ipynb", a.force)

    # the privacy rules must be in an always-loaded file; never overwrite the user's own
    agents = project / "AGENTS.md"
    template = ASSETS / "project_template" / "AGENTS.md"
    if agents.exists() and agents.read_text(encoding="utf-8") == template.read_text(encoding="utf-8"):
        print("kept (already there): AGENTS.md")
    elif agents.exists():
        print("kept your AGENTS.md: add the rules from", template)
    else:
        shutil.copy2(template, agents)
        print("added: AGENTS.md")
    claude = project / "CLAUDE.md"
    if not claude.exists():
        claude.write_text(CLAUDE_MD)
        print("added: CLAUDE.md")
    elif "AGENTS.md" not in claude.read_text(encoding="utf-8"):
        print("CLAUDE.md exists but does not mention AGENTS.md: add the line '@AGENTS.md' to it")

    gitignore = project / ".gitignore"
    existing = gitignore.read_text().splitlines() if gitignore.exists() else []
    missing = [line for line in GITIGNORE_LINES if line not in existing]
    if missing:
        gitignore.write_text("\n".join(existing + ["# data files never go in git (anzics-apd-research)"] + missing) + "\n")
        print("updated: .gitignore")

    print("\nNext: put the real data OUTSIDE this folder and set APD_DATA_PATH to it;"
          " set up R (see environment.yml); run the example notebook.")
    print("Privacy settings are yours to choose: check them with"
          f" python {Path(__file__).resolve().parent / 'privacy_check.py'} --project {project}")


if __name__ == "__main__":
    main()
