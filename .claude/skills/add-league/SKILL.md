---
name: add-league
description: Onboard a brand-new league into the app end to end - registry entry, credentials, page, first data pull, regression check. Use when Louie or a friend joins/creates a new ESPN league and wants it added to the app.
argument-hint: "[league name]"
disable-model-invocation: true
---
# Add a league: $ARGUMENTS

At its core: **the registry and leagues_config credential key *names* must match for
this league from the start** - every credential bug fixed in this repo so far (2026-12-10)
was exactly this drifting between two files that both need the same answer.

1. **Get the real ESPN details**: league_id (from the league's ESPN URL), and whose
   `espn_s2`/`SWID` cookie can read it. If it's a new person, add their cookie to
   `.streamlit/secrets.toml` (gitignored) under a new key, and add the same key names to
   `.streamlit/secrets.toml.example` with placeholder values - never a real value there.
2. **Registry entry** in `ffapp/league_registry.py`'s `LEAGUES` list: `espn_name` (exactly
   what ESPN calls it - `league.settings.name`), `association`, `league_id`, `s2`/`swid`
   (the CRED key *names* from step 1, as strings), `page`, a free `color`, `confirmed`.
3. **leagues_config entry** in `ffapp/leagues_config.py`'s `LEAGUES_METADATA`: same
   `name` as `espn_name` above, `s2_key`/`swid_key` - **must be the identical key names**
   used in step 2, not re-typed from memory.
4. **New page** in `pages/`: copy an existing single-league page (e.g. one that already
   uses `registry.league_id_for(name, year)`, not a hardcoded `league_id` - check which
   ones still hardcode it per CLAUDE.md Hard rule 3 and don't copy those). Never write a
   literal `league_id` or `CRED["..."]` with a key not already in step 2.
5. **Verify wiring**: `python tools/check_league_access.py` - the new league must show
   OK, with the right teams/owners listed.
6. **First data pull**: run whatever `ffapp/espn/draft_data.py` (or the equivalent draft
   pull) and `create_betting_odds(leagues, year)` need to produce
   `data/leagues/<name> <year>.xlsx`, `data/drafts/<name> Draft Results <year>.csv`, and
   `data/odds/<name> <year> Betting Odds.xlsx` - filenames must use the registry name,
   not `league.settings.name` (Hard rule 4).
7. `python pipeline/rebuild_aggregates.py` so the new league shows up in cross-league
   pages too.
8. `python tools/smoke_pages.py` - the new page renders with no runtime error.
9. If the league has prior seasons to backfill, that's `pipeline/ESPN_Add_Old_Season.py`
   or `pipeline/ESPN_Add_Mid_Season_League.py`, not this skill - do that as a separate step
   once the current season is confirmed working.

When done, run the `league-identity-auditor` agent once to confirm nothing about the new
entry is inconsistent with the rest of the registry.
