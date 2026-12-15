---
name: weekly-refresh
description: Runbook for pulling the latest week's ESPN results and regenerating every derived data file, in a safe order, with the check to run after each step. Use when Louie says it's time for the weekly update, or asks what's left to refresh.
argument-hint: ""
disable-model-invocation: true
---
# Weekly refresh

At its core: **pull live results first, rebuild everything derived from them offline
second** - that way a bad ESPN pull is caught before it propagates into every
cross-league aggregate.

Before starting: `python tools/check_league_access.py` passes (beyond the known-dormant
leagues - see CLAUDE.md). A league failing here will silently fail every step below too.

| Step | Command | Check before moving on |
|---|---|---|
| Pre-flight | `python tools/check_league_access.py` | No new FAILED leagues. |
| Current week | `python pipeline/add_current_week_results.py` | Per-league workbook's latest week matches what ESPN shows live for that league. |
| Betting odds | `create_betting_odds(leagues, year)` (see `ffapp/metrics/create_betting_odds.py`'s own `if __name__` usage, or call it directly for just the leagues that changed) | New/updated files land in `data/odds/` under `"{registry name} {year} Betting Odds.xlsx"` - not a raw ESPN `settings.name`. |
| Standings | `python pipeline/refresh_standings.py` (`--years <Y>` to scope it) | `Finish` populated in `data/drafts/Draft_Grades_with_Standings.csv` for the current season. |
| Aggregates | `python pipeline/rebuild_aggregates.py` | Runs offline, no ESPN calls. Cross-league pages (Lifetime History, Hall of Fame, Playoff Analysis) reflect the new week. |
| Regression | `python tools/smoke_pages.py` | Every page still renders without a runtime error. |
| Spot-check | Ask the `weekly-update-analyst` agent | Anything it flags gets a second look before moving on. |

Loop rule: if `refresh_standings.py` or `rebuild_aggregates.py` turns up a league with
unresolved team identities (`lt.unresolved_teams(league)` non-empty), that's a
`resolve_teams()` gap, not a data-pull problem - see CLAUDE.md Hard rule 5 and
`lifetime.py`'s module docstring before trying to patch around it.

Don't run `pipeline/regrade_drafts.py` or `pipeline/backfill_transactions.py` as part of
the routine weekly refresh - they're for new draft data / a one-time historical backfill,
not the weekly results pull.

When done, give a one-line status per step (done / skipped / flagged) and what's left.
