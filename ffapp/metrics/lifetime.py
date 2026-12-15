"""Lifetime league history: careers, rivalries, playoff records and stat feats.

For leagues with more than one season on file. Everything is computed from data
already on disk - no ESPN round trip - which is only possible because of the
identity layer below.

The hard part: **who is who across seasons.** Team names change constantly
("Philadelphia British Army" becomes "Philadelphia Bills Mafia"), so a name is
not an identity. Three sources get stitched together:

1. ``data/drafts/<league> Draft Results <year>.csv`` carries an ``Owner ID`` for
   every team in all 39 league-seasons. That is the stable key.
2. ``data/all_matchups.csv`` carries only team names, and the name recorded is
   whatever the team was called *when that week was pulled* - which can differ
   from its name on draft day. Those extra names are matched onto owners by
   residual matching: within a league-season, if exactly one matchup name and
   exactly one draft name are unaccounted for, they are the same team.
3. The "Louie Power Index" sheets carry human owner names for 27 of 42
   workbooks, used for display only.

League names drift too, so everything is folded through
``league_registry.canonical()`` first - see the note there about Family League.
"""
import os as _os
import sys as _sys

_d = _os.path.dirname(_os.path.abspath(__file__))
while _d != _os.path.dirname(_d) and not _os.path.exists(_os.path.join(_d, 'paths.py')):
    _d = _os.path.dirname(_d)
_sys.path.insert(0, _d)

import glob
import itertools
import os
import re
from functools import lru_cache

import numpy as np
import pandas as pd

from paths import (AGGREGATED_DRAFT_GRADES, ALL_MATCHUPS, ALL_PLAYOFF_DFS,
                   DRAFTS_DIR, DRAFT_GRADES_WITH_STANDINGS, LEAGUES_DIR)
from ffapp import league_registry as registry

# Streamlit keeps already-imported modules in sys.modules across reruns and only
# re-executes the page script, so after a deploy that ADDS a symbol to an existing
# module the running process can still hold the old version. That surfaces as a
# baffling AttributeError deep in a call stack; this turns it into an instruction.
if not hasattr(registry, 'canonical'):
    raise RuntimeError(
        "ffapp.league_registry is loaded from an older deploy (no `canonical`). "
        "Streamlit reuses already-imported modules across reruns, so a deploy that "
        "adds a function needs a full process restart: Manage app -> Reboot app."
    )

DRAFT_RE = re.compile(r'^(.+?) Draft Results (\d{4})\.csv$')


def clear_caches():
    """Drop the memoised identity layer.

    `owner_crosswalk`, `owner_display_names`, `_raw_matchups_cached`, and
    `_live_league_mapping` are `lru_cache`d because building cross-league views
    calls them once per league. That cache lives in the *process*, underneath
    Streamlit's `st.cache_data`, so a page whose own cache key changed would
    still be handed the previous crosswalk - which is how a newly added league
    could be missing from the Hall of Fame while showing up everywhere else.
    Pages call this when their key moves.
    """
    for fn in (owner_crosswalk, owner_display_names, _raw_matchups_cached, _live_league_mapping):
        try:
            fn.cache_clear()
        except AttributeError:
            pass


def owner_name_lookup():
    """(league, year, team) -> owner display name, using the full identity layer.

    Resolves the team to an owner id through the draft crosswalk, then that id to
    a name via any workbook that names them. That is why this beats reading a
    single workbook's owner column: a league-season whose own sheet has no owner
    column still gets a name if the same person is named in another season.
    """
    xw = owner_crosswalk()
    names = owner_display_names()
    out = {}
    for league, year, team, oid in zip(xw['League'], xw['Year'], xw['Team'],
                                       xw['Owner ID']):
        name = names.get(str(oid))
        if name:
            out[(league, int(year), str(team).strip())] = name
    return out


# --------------------------------------------------------------- identity layer
@lru_cache(maxsize=1)
def owner_crosswalk():
    """(league, year, team) -> owner id, from the draft files.

    Memoised: called once per league while building cross-league views. Callers
    filter rather than mutate the result.
    """
    rows = []
    for path in glob.glob(os.path.join(DRAFTS_DIR, '* Draft Results *.csv')):
        m = DRAFT_RE.match(os.path.basename(path))
        if not m:
            continue
        league = registry.canonical(m.group(1))
        year = int(m.group(2))
        df = pd.read_csv(path, usecols=['Team', 'Owner ID']).drop_duplicates()
        for team, oid in zip(df['Team'], df['Owner ID']):
            if pd.isna(oid):
                continue
            rows.append({'League': league, 'Year': year,
                         'Team': str(team).strip(), 'Owner ID': str(oid)})
    return pd.DataFrame(rows).drop_duplicates()


@lru_cache(maxsize=1)
def owner_display_names():
    """owner id -> a human name, harvested from the Louie Power Index sheets.

    Those sheets name owners but not their IDs, so they are joined by team name
    within a league-season. Only 27 of 42 workbooks carry owner names at all.
    """
    xw = owner_crosswalk()
    key = dict(zip(zip(xw['League'], xw['Year'], xw['Team']), xw['Owner ID']))
    names = {}
    for path in glob.glob(os.path.join(LEAGUES_DIR, '*.xlsx')):
        base = os.path.splitext(os.path.basename(path))[0]
        league, year = registry.split_league_year(base)
        if not year:
            continue
        league = registry.canonical(league)
        try:
            df = pd.read_excel(path, sheet_name='Louie Power Index')
        except Exception:
            continue
        col = next((c for c in ('Owner', 'Owners') if c in df.columns), None)
        if not col or 'Teams' not in df.columns:
            continue
        for team, owner in df[['Teams', col]].dropna().itertuples(index=False):
            oid = key.get((league, int(year), str(team).strip()))
            if oid:
                names.setdefault(oid, str(owner).strip())
    return names


@lru_cache(maxsize=16)
def _live_league_mapping(league, year):
    """Match ongoing-season teams to owners using two strategies.

    1. Historical continuity: for teams that existed in past years, use their owner
    2. Live league fallback: for brand-new teams without history, get owner from ESPN API

    Returns dict of {(year, team_name): owner_id}, or {} if unavailable.
    """
    try:
        from credentials import CRED
        from espn_api.football import League

        xw = owner_crosswalk()
        xw = xw[xw['League'] == league]

        am = _raw_matchups()
        am = am[am['League'] == league]

        # Get teams seen in the year's matchup data
        teams_in_year = am[am['Year'] == year]
        teams_to_resolve = {n for n in set(teams_in_year['Home Team']) | set(teams_in_year['Away Team']) if n}

        mapping = {}

        # Strategy 1: Historical continuity for teams that existed in past years
        for team_name in teams_to_resolve:
            # Look through past years (in reverse chronological order) to find this team
            past_years = sorted(xw['Year'].unique(), reverse=True)
            for past_year in past_years:
                past_owner = xw[(xw['Year'] == past_year) & (xw['Team'] == team_name)]['Owner ID'].values
                if len(past_owner) > 0:
                    # Found the team in a past year, use its owner
                    mapping[(int(year), str(team_name).strip())] = str(past_owner[0])
                    break

        # Strategy 2: Live league fallback for teams still unresolved (brand new in this year)
        unresolved = {t for t in teams_to_resolve if (year, t) not in mapping}
        if unresolved:
            creds = registry.credentials_for(league, year)
            if creds and creds[0]:
                league_id, s2_key, swid_key = creds
                s2 = CRED.get(s2_key) if s2_key else None
                swid = CRED.get(swid_key) if swid_key else None

                league_obj = League(
                    league_id=league_id,
                    year=year,
                    espn_s2=s2,
                    swid=swid
                )

                # Build a map of team names to owner IDs from the live league
                for team in league_obj.teams:
                    team_name = str(team.team_name).strip()
                    if team_name in unresolved and team.owners:
                        owner_id = team.owners[0].get('id')
                        if owner_id:
                            mapping[(int(year), team_name)] = str(owner_id)

        return mapping
    except Exception:
        return {}


def _chain_match_renames(g, anchors, extra):
    """Match `extra` team names (seen in matchup frame `g`) onto whichever of
    `anchors` they were renamed from/to, by elimination: a team's names play
    disjoint weeks, never play each other, and their combined game counts
    complete a normal season. A team can rename more than once in a season, so
    every subset of `extra` - not just single names - is tried against each
    anchor whose own week count falls short of a full season.

    Returns {extra_name: anchor_name} for every match found; anything still
    ambiguous is left out.
    """
    names = set(anchors) | set(extra)
    weeks = {name: set(g[(g['Home Team'] == name) | (g['Away Team'] == name)]['Week'])
             for name in names}
    typical = max((len(weeks[n]) for n in anchors if n in weeks), default=0)

    def played_each_other(a, b):
        return not g[((g['Home Team'] == a) & (g['Away Team'] == b)) |
                     ((g['Home Team'] == b) & (g['Away Team'] == a))].empty

    result = {}
    remaining = sorted(extra)
    for cand in sorted(anchors):
        if cand not in weeks or not remaining:
            continue
        cand_weeks = weeks[cand]
        if len(cand_weeks) == typical:
            continue  # already played a full season under its own name

        # smallest subsets first: a single-name rename is far more common than
        # a chain, and this keeps the search cheap in that common case
        found = None
        for size in range(1, len(remaining) + 1):
            for combo in itertools.combinations(remaining, size):
                combo_weeks = [weeks[n] for n in combo]
                if len(cand_weeks) + sum(len(w) for w in combo_weeks) != typical:
                    continue
                if any(a & b for i, a in enumerate(combo_weeks)
                       for b in combo_weeks[i + 1:]):
                    continue  # two of the extra names overlap in-season
                if any(w & cand_weeks for w in combo_weeks):
                    continue  # an extra name overlaps the anchor's own weeks
                pairs = list(combo) + [cand]
                if any(played_each_other(x, y)
                       for i, x in enumerate(pairs) for y in pairs[i + 1:]):
                    continue  # two of these "same team" names played each other
                found = combo
                break
            if found:
                break

        if found:
            for name in found:
                result[name] = cand
                remaining.remove(name)
    return result


def resolve_teams(league):
    """(year, team name) -> owner id for one league, including renamed teams.

    Names seen in the matchup data but not in the draft data are matched by
    elimination: if a season has exactly one unclaimed name on each side they
    must be the same team. A team can also rename more than once in a season
    (a chain of two or more extra names); that is matched by trying every
    subset of the still-unclaimed names against each drafted name that didn't
    play a full season under its own name. Anything still ambiguous is left
    unmapped rather than guessed, and surfaced by `unresolved_teams`.

    For ongoing seasons without draft data (e.g., current year), live league
    data from ESPN is used as fallback to resolve teams to owners - but that
    only knows a team's *current* name, so a name retired mid-season by a
    later rename (and never seen in any draft) can still end up unresolved.
    """
    league = registry.canonical(league)
    xw = owner_crosswalk()
    xw = xw[xw['League'] == league]
    mapping = dict(zip(zip(xw['Year'], xw['Team']), xw['Owner ID']))

    am = _raw_matchups()
    am = am[am['League'] == league]
    for year, g in am.groupby('Year'):
        seen = {n for n in set(g['Home Team']) | set(g['Away Team']) if n}
        drafted = set(xw[xw['Year'] == year]['Team'])
        extra = sorted(seen - drafted)
        spare = sorted(drafted - seen)

        # simple case: one unclaimed name on each side, so they are the same team
        if len(extra) == 1 and len(spare) == 1:
            mapping[(year, extra[0])] = mapping[(year, spare[0])]
            continue

        # mid-season rename(s): the name(s) show up in the matchup data, just in
        # different weeks, so set arithmetic finds nothing - see
        # `_chain_match_renames`.
        for name, cand in _chain_match_renames(g, drafted, extra).items():
            mapping[(year, name)] = mapping[(year, cand)]

    # Try to resolve remaining unresolved teams using live league data (e.g.,
    # for ongoing seasons). That only knows each team's *current* ESPN name, so
    # a name retired by an earlier-in-the-season rename (and never seen in any
    # draft) won't resolve this way - chain-match those onto whichever newly
    # resolved name shares disjoint weeks with them, same as above but using
    # the live names as anchors instead of draft-day ones.
    for year, g in am.groupby('Year'):
        seen = {n for n in set(g['Home Team']) | set(g['Away Team']) if n}
        unresolved = {name for name in seen if (year, name) not in mapping}
        if not unresolved:
            continue
        mapping.update(_live_league_mapping(league, year))

        still_unresolved = sorted(name for name in seen if (year, name) not in mapping)
        resolved = {name for name in seen if (year, name) in mapping}
        if still_unresolved and resolved:
            for name, cand in _chain_match_renames(g, resolved, still_unresolved).items():
                mapping[(year, name)] = mapping[(year, cand)]

    return mapping


def unresolved_teams(league):
    """Team-seasons whose owner could not be identified - shown, not hidden."""
    league = registry.canonical(league)
    mapping = resolve_teams(league)
    am = _raw_matchups()
    am = am[am['League'] == league]
    out = []
    for year, g in am.groupby('Year'):
        for name in sorted({n for n in set(g['Home Team']) | set(g['Away Team']) if n}):
            if (year, name) not in mapping:
                out.append({'Year': year, 'Team': name})
    return pd.DataFrame(out)


# ------------------------------------------------------------------ base tables
@lru_cache(maxsize=1)
def _raw_matchups_cached():
    am = pd.read_csv(ALL_MATCHUPS)
    am = am.dropna(subset=['Home Team', 'Away Team']).copy()
    am['League'] = am['League'].map(registry.canonical)
    for c in ('Home Team', 'Away Team'):
        am[c] = am[c].astype(str).str.strip()
    return am


def _raw_matchups():
    """A copy, so callers can filter and add columns freely."""
    return _raw_matchups_cached().copy()


def multi_season_leagues(min_seasons=2):
    """Leagues with enough history for a lifetime view."""
    am = _raw_matchups()
    counts = am.groupby('League')['Year'].nunique()
    return sorted(counts[counts >= min_seasons].index)


def playoff_games(league):
    """Playoff matchups for one league, byes dropped."""
    league = registry.canonical(league)
    try:
        pg = pd.read_csv(ALL_PLAYOFF_DFS)
    except FileNotFoundError:
        return pd.DataFrame()
    pg['League'] = pg['League'].map(registry.canonical)
    pg = pg[pg['League'] == league].copy()
    for c in ('Team 1', 'Team 2'):
        pg[c] = pg[c].astype(str).str.strip()
    pg = pg[(pg['Team 2'] != 'Bye') & (pg['Team 2'] != '-') & pg['Team 2'].notna()]
    for c in ('Score 1', 'Score 2'):
        pg[c] = pd.to_numeric(pg[c], errors='coerce')
    return pg.dropna(subset=['Score 1', 'Score 2'])


def team_games(league):
    """One row per team per game: long form, owner-resolved, playoff flagged.

    This is the base every lifetime view is built from.
    """
    league = registry.canonical(league)
    am = _raw_matchups()
    am = am[am['League'] == league].copy()
    mapping = resolve_teams(league)

    # a playoff appearance is keyed on (year, team, score) so a coincidentally
    # equal score elsewhere in the season cannot be mistaken for a playoff game
    pg = playoff_games(league)
    playoff_keys = set()
    for a, b in (('Team 1', 'Score 1'), ('Team 2', 'Score 2')):
        if len(pg):
            playoff_keys |= set(zip(pg['Year'], pg[a], pg[b].round(2)))

    cols = ['Year', 'Week', 'Team', 'Opponent', 'Score', 'Opp Score', 'Predicted']
    home = am.rename(columns={'Home Team': 'Team', 'Home Score': 'Score',
                              'Home Predicted Score': 'Predicted',
                              'Away Team': 'Opponent', 'Away Score': 'Opp Score'})
    away = am.rename(columns={'Away Team': 'Team', 'Away Score': 'Score',
                              'Away Predicted Score': 'Predicted',
                              'Home Team': 'Opponent', 'Home Score': 'Opp Score'})
    tg = pd.concat([home[cols], away[cols]], ignore_index=True)
    tg = tg.dropna(subset=['Score', 'Opp Score'])
    if tg.empty:
        return tg
    tg['Score'] = tg['Score'].astype(float)
    tg['Opp Score'] = tg['Opp Score'].astype(float)
    tg['Owner ID'] = [mapping.get((y, t)) for y, t in zip(tg['Year'], tg['Team'])]
    tg['Opp Owner ID'] = [mapping.get((y, t)) for y, t in zip(tg['Year'], tg['Opponent'])]
    tg['Is Playoff'] = [(y, t, round(s, 2)) in playoff_keys
                        for y, t, s in zip(tg['Year'], tg['Team'], tg['Score'])]
    tg['Margin'] = tg['Score'] - tg['Opp Score']
    tg['Result'] = np.where(tg['Margin'] > 0, 'W', np.where(tg['Margin'] < 0, 'L', 'T'))
    tg['vs Projection'] = tg['Score'] - tg['Predicted']
    names = owner_display_names()
    tg['Owner'] = tg['Owner ID'].map(names).fillna(tg['Team'])
    tg['Opp Owner'] = tg['Opp Owner ID'].map(names).fillna(tg['Opponent'])
    # fall back to the most recent team name when no owner name is on file
    latest = (tg.sort_values('Year').groupby('Owner ID')['Team'].last())
    tg['Owner'] = tg['Owner'].fillna(tg['Owner ID'].map(latest))
    tg['Opp Owner'] = tg['Opp Owner'].fillna(tg['Opp Owner ID'].map(latest))
    return tg


# ============================================================== lifetime views
def _wlt(g):
    return (int((g['Result'] == 'W').sum()),
            int((g['Result'] == 'L').sum()),
            int((g['Result'] == 'T').sum()))


def _owner_label(g, oid):
    return g['Owner'].dropna().iloc[-1] if g['Owner'].notna().any() else str(oid)


def all_time_table(tg):
    """One row per owner: the franchise record book."""
    rows = []
    for oid, g in tg[tg['Owner ID'].notna()].groupby('Owner ID'):
        w, l, t = _wlt(g)
        reg, po = g[~g['Is Playoff']], g[g['Is Playoff']]
        rw, rl, _ = _wlt(reg)
        pw, pl, _ = _wlt(po)
        played = w + l + t
        rows.append({
            'Owner': _owner_label(g, oid),
            'Seasons': g['Year'].nunique(),
            'W': w, 'L': l, 'T': t,
            'Win %': round(100 * (w + 0.5 * t) / played, 1) if played else 0.0,
            'Reg Season': f"{rw}-{rl}",
            'Playoffs': f"{pw}-{pl}",
            'Playoff Apps': int(po['Year'].nunique()),
            'Points For': round(g['Score'].sum(), 1),
            'Points Against': round(g['Opp Score'].sum(), 1),
            'Avg Score': round(g['Score'].mean(), 1),
            'Best Week': round(g['Score'].max(), 1),
        })
    out = pd.DataFrame(rows).sort_values(['Win %', 'W'], ascending=False)
    return out.reset_index(drop=True)


def owner_careers(tg, league):
    """Season-by-season career table, with finish and draft grade where known."""
    league = registry.canonical(league)

    # Draft grades come from Aggregated_Draft_Grades.csv, which `regrade_drafts`
    # rewrites in full every run and therefore always covers the latest season.
    # Draft_Grades_with_Standings.csv is only used for the final Finish, because
    # that needs a live ESPN standings pull and so lags a season behind - reading
    # grades from it was why the newest year showed no draft grades at all.
    grades = {}
    if os.path.exists(AGGREGATED_DRAFT_GRADES):
        ag = pd.read_csv(AGGREGATED_DRAFT_GRADES)
        parts = ag['League Name'].str.rsplit(' ', n=1)
        ag['_league'] = parts.str[0].map(registry.canonical)
        ag['_year'] = pd.to_numeric(parts.str[1], errors='coerce')
        ag = ag[ag['_league'] == league]
        grades = {(int(y), str(t).strip()): g
                  for y, t, g in zip(ag['_year'], ag['Team'], ag['Draft Grade'])
                  if pd.notna(y)}

    standings = pd.DataFrame()
    if os.path.exists(DRAFT_GRADES_WITH_STANDINGS):
        standings = pd.read_csv(DRAFT_GRADES_WITH_STANDINGS)
        standings['League Name'] = standings['League Name'].map(registry.canonical)
        standings = standings[standings['League Name'] == league]

    # Transaction Grade belongs here and only here: it is a per-season
    # per-manager number, so the careers table is the one place it lines up with
    # the draft grade for the same team-year and the two can be read together.
    txn_grades = _transaction_grades(league)

    rows = []
    for (oid, year), g in tg[tg['Owner ID'].notna()].groupby(['Owner ID', 'Year']):
        reg, po = g[~g['Is Playoff']], g[g['Is Playoff']]
        rw, rl, _ = _wlt(reg)
        pw, pl, _ = _wlt(po)
        team = g.sort_values('Week')['Team'].iloc[-1]
        grade = grades.get((int(year), team), np.nan)
        finish = np.nan
        if len(standings):
            hit = standings[(standings['Year'] == year) &
                            (standings['Team'].astype(str).str.strip() == team)]
            if len(hit):
                finish = hit.iloc[0].get('Standing', np.nan)
        rows.append({
            'Owner': _owner_label(g, oid),
            'Year': year, 'Team': team,
            'Record': f"{rw}-{rl}",
            'Playoffs': f"{pw}-{pl}" if len(po) else '-',
            'Points For': round(g['Score'].sum(), 1),
            'Points Against': round(g['Opp Score'].sum(), 1),
            'Avg Score': round(g['Score'].mean(), 1),
            'Finish': finish, 'Draft Grade': grade,
            'Transaction Grade': txn_grades.get((int(year), team), np.nan),
        })
    return pd.DataFrame(rows).sort_values(['Owner', 'Year']).reset_index(drop=True)


def _transaction_grades(league):
    """(year, team) -> Transaction Grade, or {} if never backfilled.

    Imported lazily and wrapped: the transaction data is optional, and a league
    with no snapshots must still get a careers table.
    """
    try:
        from ffapp.espn import transactions as _tx
        from ffapp.metrics import transaction_analysis as _ta
    except Exception:
        return {}
    out = {}
    for lg, year in _tx.available_seasons():
        if registry.canonical(lg) != league:
            continue
        rosters, moves = _tx.load_season(lg, year)
        if rosters.empty:
            continue
        summary = _ta.owner_summary(rosters, moves)
        for team, grade in zip(summary['Team'], summary['Transaction Grade']):
            out[(int(year), str(team).strip())] = grade
    return out


def head_to_head_matrix(tg, metric='meetings'):
    """Owner x owner grid across every season.

    ``metric='meetings'`` counts total games played between the pair - the
    default, because a lone win total in a cell is ambiguous: 4 could be 4-0 or
    4-9, and the reader cannot tell without hunting for the mirrored cell.
    Meetings are symmetric and unambiguous, and the rivalry view underneath
    gives the actual record.

    ``metric='wins'`` gives the old row-beats-column win totals.
    """
    valid = tg.dropna(subset=['Owner', 'Opp Owner'])
    if metric == 'wins':
        valid = valid[valid['Result'] == 'W']
    if valid.empty:
        return pd.DataFrame()
    piv = valid.pivot_table(index='Owner', columns='Opp Owner', values='Score',
                            aggfunc='size').fillna(0).astype(int)
    owners = sorted(set(piv.index) | set(piv.columns))
    return piv.reindex(index=owners, columns=owners, fill_value=0)


def head_to_head_records(tg):
    """Owner x owner grid of 'W-L' strings - the record, not a bare count.

    The one display that is never ambiguous, at the cost of not being sortable
    or gradient-able. Diagonal is blank; a pair that never met shows '-'.
    """
    valid = tg.dropna(subset=['Owner', 'Opp Owner'])
    if valid.empty:
        return pd.DataFrame()
    wins = valid[valid['Result'] == 'W'].pivot_table(
        index='Owner', columns='Opp Owner', values='Score', aggfunc='size')
    played = valid.pivot_table(index='Owner', columns='Opp Owner',
                               values='Score', aggfunc='size')
    owners = sorted(set(played.index) | set(played.columns))
    wins = wins.reindex(index=owners, columns=owners)
    played = played.reindex(index=owners, columns=owners)
    out = pd.DataFrame('', index=owners, columns=owners, dtype=object)
    for a in owners:
        for b in owners:
            if a == b:
                continue
            n = played.at[a, b]
            if pd.isna(n) or n == 0:
                out.at[a, b] = '-'
                continue
            w = wins.at[a, b]
            w = 0 if pd.isna(w) else int(w)
            out.at[a, b] = f'{w}-{int(n) - w}'
    return out


def rivalry(tg, owner_a, owner_b):
    """Every meeting between two owners, newest first."""
    g = tg[(tg['Owner'] == owner_a) & (tg['Opp Owner'] == owner_b)].copy()
    cols = ['Year', 'Week', 'Team', 'Score', 'Opp Score', 'Margin', 'Result',
            'Opponent', 'Is Playoff']
    return g.sort_values(['Year', 'Week'], ascending=False)[cols].reset_index(drop=True)


# ----------------------------------------------------------- playoffs & feats
def playoff_records(tg, league):
    """Per-owner playoff record, titles and finals appearances."""
    league = registry.canonical(league)
    pg = playoff_games(league)
    mapping = resolve_teams(league)
    champs, finals = {}, {}
    if len(pg):
        for rnd, year, t1, t2, winner in zip(pg['Round'], pg['Year'], pg['Team 1'],
                                             pg['Team 2'], pg['Winner']):
            if 'champ' not in str(rnd).strip().lower():
                continue
            for team in (t1, t2):
                tid = mapping.get((year, str(team).strip()))
                if tid:
                    finals[tid] = finals.get(tid, 0) + 1
            wid = mapping.get((year, str(winner).strip()))
            if wid:
                champs[wid] = champs.get(wid, 0) + 1

    rows = []
    for oid, g in tg[tg['Is Playoff'] & tg['Owner ID'].notna()].groupby('Owner ID'):
        w, l, _ = _wlt(g)
        rows.append({
            'Owner': _owner_label(g, oid),
            'Playoff Apps': int(g['Year'].nunique()),
            'W': w, 'L': l,
            'Win %': round(100 * w / (w + l), 1) if (w + l) else 0.0,
            'Titles': champs.get(oid, 0),
            'Finals': finals.get(oid, 0),
            'Avg Playoff Score': round(g['Score'].mean(), 1),
        })
    if not rows:
        return pd.DataFrame()
    return (pd.DataFrame(rows)
            .sort_values(['Titles', 'Win %'], ascending=False).reset_index(drop=True))


def clutch_and_choke(tg, min_games=2):
    """Playoff scoring against the same owner's own regular-season average.

    Negative means they showed up smaller when it counted. Owners below
    ``min_games`` playoff appearances are dropped - one bad game is not a pattern.
    """
    rows = []
    for oid, g in tg.groupby('Owner ID'):
        po, reg = g[g['Is Playoff']], g[~g['Is Playoff']]
        if len(po) < min_games or reg.empty:
            continue
        rows.append({
            'Owner': _owner_label(g, oid),
            'Playoff Games': len(po),
            'Reg Season Avg': round(reg['Score'].mean(), 1),
            'Playoff Avg': round(po['Score'].mean(), 1),
            'Difference': round(po['Score'].mean() - reg['Score'].mean(), 1),
        })
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values('Difference').reset_index(drop=True)


def _longest_run(g, result):
    """Longest run of one result for a single owner, chronologically."""
    g = g.sort_values(['Year', 'Week'])
    best = cur = 0
    span = start = None
    for r, y, w in zip(g['Result'], g['Year'], g['Week']):
        if r == result:
            cur += 1
            if cur == 1:
                start = f"{y} wk{w}"
            if cur > best:
                best, span = cur, (start, f"{y} wk{w}")
        else:
            cur = 0
    return best, (f"{span[0]} - {span[1]}" if span else '')


def streaks(tg):
    """Longest winning and losing runs per owner, spanning seasons."""
    rows = []
    for oid, g in tg[tg['Owner ID'].notna()].groupby('Owner ID'):
        wn, wspan = _longest_run(g, 'W')
        ln, lspan = _longest_run(g, 'L')
        rows.append({
            'Owner': _owner_label(g, oid),
            'Longest Win Streak': wn, 'When (wins)': wspan,
            'Longest Losing Streak': ln, 'When (losses)': lspan,
        })
    return (pd.DataFrame(rows)
            .sort_values('Longest Win Streak', ascending=False).reset_index(drop=True))


def records_book(tg):
    """The fun ones: single-game extremes, as a tidy list."""
    def row(label, r, value):
        return {'Record': label, 'Value': round(float(value), 1), 'Owner': r['Owner'],
                'Team': r['Team'], 'Season': int(r['Year']), 'Week': int(r['Week']),
                'Detail': f"{r['Score']:.1f} vs {r['Opp Score']:.1f} ({r['Opponent']})"}

    recs = []
    if tg.empty:
        return pd.DataFrame()
    hi = tg.loc[tg['Score'].idxmax()]
    recs.append(row('Highest score', hi, hi['Score']))
    lo = tg.loc[tg['Score'].idxmin()]
    recs.append(row('Lowest score', lo, lo['Score']))
    blow = tg.loc[tg['Margin'].idxmax()]
    recs.append(row('Most lopsided win', blow, blow['Margin']))
    close = tg[tg['Margin'] > 0]
    if len(close):
        c = close.loc[close['Margin'].idxmin()]
        recs.append(row('Narrowest win', c, c['Margin']))
    losses = tg[tg['Result'] == 'L']
    if len(losses):
        ml = losses.loc[losses['Score'].idxmax()]
        recs.append(row('Most points in a loss', ml, ml['Score']))
    wins = tg[tg['Result'] == 'W']
    if len(wins):
        fw = wins.loc[wins['Score'].idxmin()]
        recs.append(row('Fewest points in a win', fw, fw['Score']))
    po = tg[tg['Is Playoff']]
    if len(po):
        ph = po.loc[po['Score'].idxmax()]
        recs.append(row('Highest playoff score', ph, ph['Score']))
        pb = po.loc[po['Margin'].idxmax()]
        recs.append(row('Most lopsided playoff win', pb, pb['Margin']))
        pl = po.loc[po['Score'].idxmin()]
        recs.append(row('Lowest playoff score', pl, pl['Score']))
    beat = tg.dropna(subset=['vs Projection'])
    if len(beat):
        ob = beat.loc[beat['vs Projection'].idxmax()]
        recs.append(row('Most over projection', ob, ob['vs Projection']))
        ub = beat.loc[beat['vs Projection'].idxmin()]
        recs.append(row('Most under projection', ub, ub['vs Projection']))
    return pd.DataFrame(recs)


def season_extremes(tg):
    """Best and worst single seasons by points scored."""
    per = tg.groupby(['Owner', 'Year']).agg(
        **{'Points For': ('Score', 'sum'), 'Avg Score': ('Score', 'mean'),
           'Games': ('Score', 'size'),
           'Wins': ('Result', lambda s: int((s == 'W').sum()))}).reset_index()
    per['Points For'] = per['Points For'].round(1)
    per['Avg Score'] = per['Avg Score'].round(1)
    return per.sort_values('Points For', ascending=False).reset_index(drop=True)


def franchise_trends(tg):
    """Season totals per owner, shaped for line charts."""
    per = tg.groupby(['Owner', 'Year']).agg(
        Wins=('Result', lambda s: int((s == 'W').sum())),
        **{'Points For': ('Score', 'sum')}).reset_index()
    per['Points For'] = per['Points For'].round(1)
    return per
