# FantasyFootballApp

At its core: **ESPN's API is the only source of truth; everything under `data/` is a cache
of it, rebuilt by `pipeline/` scripts.** The one thing that makes the cache trustworthy
across 23+ leagues and 39+ league-seasons of team-name churn and owner turnover is the
identity layer in `ffapp/metrics/lifetime.py` (`resolve_teams`, `owner_crosswalk`) plus
`league_registry.canonical()` for league-name drift. Never hand-match a team or league
name across seasons - go through those.

Personal Streamlit app, not client work. Live at the URL in README.md, publicly linked.

## Read first
- [README.md](README.md): what's on each page, repo layout.
- [SCOPE.md](SCOPE.md): history, the 2026-07-28 credentials incident, open backlog.
- `ffapp/metrics/lifetime.py` module docstring: how the identity layer stitches
  owner/team identity across renames, using draft files as the stable key.
- `ffapp/league_registry.py`: one entry per league (`espn_name`, credential key names,
  page, color). `ALIASES` folds old ESPN league names onto the canonical one.
- `ffapp/leagues_config.py`: `LEAGUES_METADATA` + `get_leagues_for_year()` - the credential
  key *names* here must match `league_registry.py` for the same league, or ESPN calls for
  that league quietly fail (see Hard rule 2).

## Layout
| Path | What |
|---|---|
| `paths.py` | Every data read/write resolves against the repo root from here. |
| `credentials.py` | `CRED[...]` - the only way any script reads an ESPN `espn_s2`/`SWID`. |
| `pages/*.py` | One Streamlit page per league; Streamlit requires `pages/` at the root. |
| `ffapp/espn/` | Raw ESPN pulls: matchups, playoffs, transactions, season results. |
| `ffapp/metrics/` | Derived analytics: `lifetime.py` (identity + history), `hall_of_fame.py`, `monte_carlo_odds.py`, `create_betting_odds.py`, `draft_grading.py`, `transaction_analysis.py`. |
| `ffapp/ui/` | `page_functions.py` (the `display_*` layer every page calls), `playoffNum.py`, `calcPercent.py`. |
| `pipeline/` | One script per rebuild job (see `/weekly-refresh`), run manually, output committed. |
| `tools/` | Read-only diagnostics: `check_league_access.py`, `smoke_pages.py`, `check_draft_board.py`, `check_transactions.py`. |
| `data/leagues/*.xlsx`, `data/drafts/*.csv`, `data/odds/*.xlsx` | Per-league-year. Filenames are `"{registry name} {year}"` - must match what pages build, or a page silently shows "not available" (see Hard rule 4). |
| `data/all_matchups.csv`, `data/all_playoffs.csv`, `data/drafts/Master_Draft_Data.csv` | Cross-league aggregates. Rebuilt offline by `pipeline/rebuild_aggregates.py` from the per-league workbooks - don't hand-edit. |

## Commands you can run here
- `python tools/check_league_access.py [--year Y]`: every league in the registry, real
  ESPN auth + roster. Run after touching `league_registry.py`, `leagues_config.py`,
  `credentials.py`, or a page's credential lines. Exits non-zero on any failure (a few
  leagues with no page - Operators Football League, OnP Fantasy, The Mike Daisy Sports
  IQ League - are known-dormant; everything else should read OK).
- `python tools/smoke_pages.py`: runs every page's real logic against stubbed Streamlit
  calls, catching the runtime errors `py_compile` can't.
- `PYTHONIOENCODING=utf-8 python ...`: needed for any one-off script that prints a league
  or team name to a Windows console - most carry emoji, and cp1252 raises
  `UnicodeEncodeError` without this.

## Hard rules
1. **Credentials never go in code.** Every ESPN `espn_s2`/`SWID` goes through `CRED[...]`
   from `credentials.py`. Before 2026-07-28 these were hardcoded across 54 files in this
   publicly-linked repo (see SCOPE.md) - don't reintroduce that. If you find a literal
   cookie/token, stop, don't print it back, and fix it (done for `tools/check_league_access.py`
   on 2026-12-10).
2. **`league_registry.py` and `leagues_config.py`'s credential key *names* must match
   for the same league.** `leagues_config.LEAGUES_METADATA` had The Goofy Goobers'
   `swid_key` pointing at an s2 value, and Campers and Skiers' `s2_key` pointing at the
   wrong Prahlad account (fixed 2026-12-10) - that class of bug doesn't throw at import
   time, it just makes `get_leagues_for_year()` hand out credentials that fail ESPN auth
   for one specific league. Check both files whenever either changes.
3. **Never hardcode a `league_id` or credential directly in a `pages/*.py` file** - use
   `registry.league_id_for(name, year)` and `CRED[...]` with the key names from
   `league_registry.py`. Two pages did this with the wrong account's cookies (Rizzos'/
   Marvins' League, fixed 2026-12-10) and every call silently failed, caught by a bare
   `except Exception` that just printed "Playoff odds not available."
4. **A betting-odds/league filename must come from the registry's canonical name, not
   ESPN's live `settings.name`.** A league's own ESPN name can drift, or even bake the
   year into itself ("2026 Family League") - `create_betting_odds.py` used to build the
   output filename from `settings.name`, silently producing a file no page ever looked
   up (fixed 2026-12-10). Always build `"{league_config['name']} {year} ..."`.
5. **Don't hand-match team names across seasons or leagues.** Renames (including a team
   renaming twice in one season) go through `lifetime.resolve_teams()` /
   `_chain_match_renames()`; stale names with no current owner go through
   `unresolved_teams()`. Two Hall of Fame rows were silently wrong for exactly this
   reason (fixed 2026-12-09) before that helper existed.
6. **Never commit to git unless asked.** Several sessions' worth of fixes have sat
   uncommitted on purpose - always check with Louie first.
7. After any identity/credential fix, verify with a full-registry regression check
   (`tools/check_league_access.py`, or `lt.unresolved_teams()` across
   `multi_season_leagues()`), not just the one league that was reported broken - the
   same bug class has turned up in 2-3 places at once every time so far.

## Conventions
- Every `pipeline/`, `pages/`, `tools/`, and `ffapp/*` script starts with the same
  repo-root `sys.path` bootstrap (walks up looking for `paths.py`). Keep it - it's what
  lets a script run correctly regardless of current directory.
- Pipeline scripts document in their own docstring what they rewrite and why (see
  `pipeline/rebuild_aggregates.py`, `pipeline/regrade_drafts.py`) - follow that style for
  new ones rather than a separate doc.
- Report/aggregate CSVs are rebuilt offline from the per-league workbooks wherever
  possible (`rebuild_aggregates.py`) rather than re-pulled from ESPN, since old-season
  ESPN data isn't always reliably re-fetchable.

## Agents in this repo (.claude/agents)
- `league-identity-auditor`: cross-checks registry/config credential wiring and scans
  for unresolved team identities across every league. Use after touching
  `league_registry.py`, `leagues_config.py`, or any page's credential lines, or when a
  page shows "not available"/obviously wrong data.
- `weekly-update-analyst`: reads what a weekly ESPN refresh actually changed and flags
  anything that looks stale or wrong, without re-running ESPN calls itself.

Personal agents also apply: `schema-scout` (CSV/Excel header and column lookups),
`test-runner` (`tools/check_league_access.py`, `tools/smoke_pages.py`), `doc-writer`
(README/SCOPE updates). `etl-safety-reviewer` doesn't apply here - nothing in this repo
writes to a live external system; ESPN access is read-only.

## Skills in this repo (.claude/skills)
- `/weekly-refresh`: runbook for pulling the latest week's results and regenerating
  derived data, in order, with the check after each step.
- `/add-league`: runbook for onboarding a brand-new league end to end, written to avoid
  repeating the credential-wiring bugs in Hard rules 2-4.
