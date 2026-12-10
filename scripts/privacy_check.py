"""Check, and only with the user's say-so set up, Claude Code rules that keep the assistant out of the APD data.

  python privacy_check.py                         report what protects the data now (changes nothing)
  python privacy_check.py --propose               also print the rule that would be added (changes nothing)
  python privacy_check.py --apply --scope user    add the rule to ~/.claude/settings.json
  python privacy_check.py --apply --scope project add it to .claude/settings.local.json in this project

The data folder comes from --data-path or the APD_DATA_PATH environment variable.
--apply must only be run after the user has said yes, at the scope they chose. Existing
settings are kept; the rule is added to permissions.deny, and a backup copy is written first.

What a deny rule does and does not do: it stops Claude Code's own file tools (Read, Edit,
Write) from opening anything under the folder. It does not stop every shell command, so the
AGENTS.md rules still matter. Other assistants (Codex, Cursor, Copilot) have their own
permission settings, which this script does not check.
"""
import argparse
import json
import os
import shutil
from pathlib import Path


def rule_path(folder):
    """Claude Code permission path for an absolute folder: '//' marks an absolute path; forward slashes on every system."""
    p = Path(folder).expanduser().resolve().as_posix()
    return "/" + p if p.startswith("/") else "//" + p


def settings_files(project):
    """The Claude Code settings files that can hold deny rules, from widest to narrowest scope."""
    return {
        "user": Path.home() / ".claude" / "settings.json",
        "project (shared)": project / ".claude" / "settings.json",
        "project (local)": project / ".claude" / "settings.local.json",
    }


def read_deny(path):
    """Return the permissions.deny list in a settings file, or [] if the file or list is absent."""
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("permissions", {}).get("deny", [])
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def covers(rule, folder_rule):
    """True when a Read deny rule covers the data folder (same folder or a parent, ending in /**)."""
    if not rule.startswith("Read(") or not rule.endswith(")"):
        return False
    target = rule[len("Read("):-1]
    if not target.endswith("/**"):
        return False
    base = target[:-3].rstrip("/")
    if base == "~" or base.startswith("~/"):
        base = rule_path(Path.home() / base[2:])
    return folder_rule == base or folder_rule.startswith(base + "/")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--project", default=".", help="the analysis folder (default: current folder)")
    p.add_argument("--data-path", default=os.environ.get("APD_DATA_PATH"))
    p.add_argument("--propose", action="store_true")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--scope", choices=["user", "project"])
    a = p.parse_args()
    project = Path(a.project).expanduser().resolve()

    print("APD privacy check")
    if not a.data_path:
        print("- Data folder: NOT SET. Set APD_DATA_PATH to the folder holding the real data.")
        print("STATUS: unknown (no data folder to protect)")
        return
    data = Path(a.data_path).expanduser().resolve()
    print("- Data folder: set (APD_DATA_PATH)")
    inside = data == project or project in data.parents
    print("- Data folder inside this project:", "YES (move it outside the project)" if inside else "no (good)")

    folder_rule = rule_path(data)
    found = []
    for scope, path in settings_files(project).items():
        if any(covers(r, folder_rule) for r in read_deny(path)):
            found.append(scope)
    broad = [s for s, path in settings_files(project).items()
             if any(r.startswith("Read(") for r in read_deny(path)) and s not in found]
    if found:
        print("- Claude Code deny rule covering the data folder:", ", ".join(found))
        print("STATUS: protected in Claude Code (" + ", ".join(found) + " settings)")
    else:
        print("- Claude Code deny rule covering the data folder: none found")
        if broad:
            print("  (other Read deny rules exist in: " + ", ".join(broad) + "; check whether they cover the data folder)")
        print("STATUS: not protected by settings: ask the user whether to add a rule, and at which scope")

    rule = f"Read({folder_rule}/**)"
    if a.propose or a.apply:
        print("\nRule:", rule)

    if a.apply:
        if not a.scope:
            raise SystemExit("--apply needs --scope user or --scope project (the user's choice)")
        if found:
            print("Already protected; nothing changed.")
            return
        path = settings_files(project)["user" if a.scope == "user" else "project (local)"]
        path.parent.mkdir(parents=True, exist_ok=True)
        settings = {}
        if path.exists():
            try:
                settings = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                raise SystemExit(f"{path} is not valid JSON; fix it by hand, nothing was changed")
            shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
        deny = settings.setdefault("permissions", {}).setdefault("deny", [])
        if rule not in deny:
            deny.append(rule)
        path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
        print(f"Added to {path} (backup: {path.name}.bak if it existed). Restart Claude Code to load it.")


if __name__ == "__main__":
    main()
