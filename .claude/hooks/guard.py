"""Claude Code PreToolUse guard for FantasyFootballApp.

Reads the hook JSON on stdin and:
  * Edit/Write: denies content that hardcodes an ESPN espn_s2/SWID cookie, password,
    token or API key. This repo's credentials went through exactly this incident once
    already - hardcoded across 54 files, in a repo linked from a live public app, fixed
    2026-07-28 (see SCOPE.md) - everything goes through credentials.py's CRED[...] now.
  * Bash/PowerShell: asks before commands that run a wide-blast-radius pipeline script
    (hits every league's live ESPN data and rewrites committed files) or a one-time
    historical backfill; denies a few generically destructive git/shell commands.

Fails open: any error in this script lets the tool call proceed (exit 0, no output).
"""
import json
import re
import sys

SECRET_PATTERNS = [
    # password = "literal"   (but not getpass(), os.environ, CRED[...], or placeholders)
    re.compile(r"""(?i)(?<![a-z])(pass(word)?|pwd|api[_-]?key|token|secret)(?![a-z0-9_])\s*[:=]\s*["'](?!\s*["'])(?!<)(?!\$\{)[^"'\n]{4,}["']"""),
    # a literal SWID: "{...-...-...}"
    re.compile(r"(?i)swid\s*[:=]\s*[\"']\{?[0-9a-f-]{20,}\}?[\"']"),
    # a literal, long URL-encoded espn_s2 cookie value
    re.compile(r"(?i)espn_s2\s*[:=]\s*[\"'][A-Za-z0-9%]{30,}[\"']"),
]
ALLOW_HINTS = ("getpass", "os.environ", "os.getenv", "CRED[", "CRED.get", "st.secrets",
               "PLACEHOLDER", "<password>", "<espn_s2>", "<swid>")

DENY_CMDS = [
    (re.compile(r"\bgit\s+push\s+(-f|--force)\b"), "Force push is blocked."),
    (re.compile(r"\bgit\s+reset\s+--hard\b"), "git reset --hard is blocked; stash or branch instead."),
    (re.compile(r"\brm\s+-rf?\s+(/|~|\*|\.\s*$)"), "Recursive delete of a broad path is blocked."),
    (re.compile(r"(?i)Remove-Item\b.*-Recurse"), "Recursive Remove-Item is blocked."),
]
ASK_CMDS = [
    (re.compile(r"(?i)ESPNWeeklyUpdateList\.py|ESPNWeeklyUpdate\.py"),
     "This is the full weekly pipeline: live ESPN calls across every league, rewriting "
     "committed data. Confirm this is an intentional full run."),
    (re.compile(r"(?i)backfill_transactions\.py|ESPN_Add_Old_Season\.py|ESPN_Add_Mid_Season_League\.py"),
     "One-time historical backfill script - hundreds to thousands of ESPN requests. "
     "Confirm this is meant to run now, not routine."),
    (re.compile(r"(?i)regrade_drafts\.py"),
     "Rewrites every season's draft grades in place (grades are pooled across all "
     "seasons). Confirm this is intentional, not part of a routine weekly refresh."),
]


def emit(decision, reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": reason,
    }}))
    sys.exit(0)


def main():
    data = json.load(sys.stdin)
    tool = data.get("tool_name", "")
    ti = data.get("tool_input", {}) or {}

    if tool in ("Edit", "Write", "MultiEdit"):
        path = str(ti.get("file_path", ""))
        if path.lower().endswith((".md", ".txt")):
            return
        chunks = [ti.get("content", ""), ti.get("new_string", "")]
        chunks += [e.get("new_string", "") for e in ti.get("edits", []) or []]
        for text in chunks:
            for line in str(text).splitlines():
                if any(h in line for h in ALLOW_HINTS):
                    continue
                if any(p.search(line) for p in SECRET_PATTERNS):
                    emit("deny", f"Looks like a hardcoded credential in {path}. "
                                 "Use CRED[...] from credentials.py instead.")
        return

    if tool in ("Bash", "PowerShell"):
        cmd = str(ti.get("command", ""))
        for pat, why in DENY_CMDS:
            if pat.search(cmd):
                emit("deny", why)
        for pat, why in ASK_CMDS:
            if pat.search(cmd):
                emit("ask", why)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit(0)
