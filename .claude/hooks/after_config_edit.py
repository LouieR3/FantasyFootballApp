"""PostToolUse hook: after Claude edits league_registry.py, leagues_config.py,
credentials.py, or a pages/*.py league page, run tools/check_league_access.py and hand
back any NEWLY failing league (exit 2) so Claude fixes it at once, instead of leaving a
page that silently shows "not available" - exactly how the Rizzos'/Marvins'/Family League
credential bugs sat unnoticed until reported (fixed 2026-12-10).

A few leagues have no page and are known-dormant already; don't re-flag those every
time. Update KNOWN_BROKEN here if that set changes on purpose.
"""
import json
import os
import subprocess
import sys

WATCH_NAMES = ("league_registry.py", "leagues_config.py", "credentials.py")
KNOWN_BROKEN = {"Operators Football League", "OnP Fantasy", "The Mike Daisy Sports IQ League"}

try:
    data = json.load(sys.stdin)
    path = str((data.get("tool_input") or {}).get("file_path", "")).replace("\\", "/")
    name = path.rsplit("/", 1)[-1]
    if name not in WATCH_NAMES and "/pages/" not in path:
        sys.exit(0)

    root = os.environ.get("CLAUDE_PROJECT_DIR", ".")
    r = subprocess.run(
        [sys.executable, os.path.join(root, "tools", "check_league_access.py")],
        capture_output=True, text=True, timeout=120, cwd=root,
    )

    # Only the "=== Summary ===" block has one line per league in a stable
    # "<name>  <status>" form - the per-league loop above it also prints its own
    # "  FAILED: <type>: <msg>" line with no league name attached, which would
    # otherwise be misread as a league called "".
    summary = r.stdout.split("=== Summary ===", 1)
    newly_broken = []
    if len(summary) == 2:
        for line in summary[1].splitlines():
            if "FAILED" not in line:
                continue
            league_name = line.split("FAILED")[0].strip()
            if league_name and league_name not in KNOWN_BROKEN:
                newly_broken.append(line.strip())

    if newly_broken:
        print("tools/check_league_access.py found a NEW failure after editing " + name
              + ":\n" + "\n".join(newly_broken), file=sys.stderr)
        sys.exit(2)
except Exception:
    sys.exit(0)
