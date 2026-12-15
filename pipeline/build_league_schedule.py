"""Propose a full-season weekly schedule for a league.

Rules, for an N-team league (N even, divisible by 3 x 2 for the tiered weeks -
12 teams is the case this was built for):

  Weeks 1..(N-2)   Round robin: every team plays every other team exactly once
                   (standard circle method).
  Week (N-1)       Rivalry week: last year's championship rematch (if both
                   finalists are still in the league), then every remaining
                   team is greedily paired with its highest all-time-meeting
                   opponent still available.
  Weeks N, N+1     Strength tiers: teams are ranked by last year's final
                   standing (W, then PF) and split into tiers of 3. Within a
                   tier, one team is the "hub" and plays each of the other two
                   once across the two weeks; whichever tier-mate isn't
                   playing the hub that week ("the leftover") crosses over and
                   plays the leftover from the adjacent tier instead. The hub
                   is whichever team in the tier did *not* already play a
                   tier-mate in rivalry week, so that pairing isn't repeated.

No team may face the same opponent more than twice in a season: the round
robin already gives everyone one meeting with every other team, so a team's
rivalry/tier-week opponents (3 of them) must all be different from each other.
The script checks this and raises if a generated schedule ever violates it.

    python pipeline/build_league_schedule.py --league "Pennoni Younglings" --year 2027
    python pipeline/build_league_schedule.py --league "Pennoni Younglings" --year 2027 --out schedule_2027.csv
"""
import os as _os
import sys as _sys

_d = _os.path.dirname(_os.path.abspath(__file__))
while _d != _os.path.dirname(_d) and not _os.path.exists(_os.path.join(_d, 'paths.py')):
    _d = _os.path.dirname(_d)
_sys.path.insert(0, _d)

import argparse
import itertools

import pandas as pd
from espn_api.football import League

import ffapp.metrics.hall_of_fame as hof
import ffapp.metrics.lifetime as lt
from ffapp import league_registry as registry
from ffapp.leagues_config import get_leagues_for_year


# --------------------------------------------------------------------- data

def _current_roster(league_name, year):
    """{owner_id: team_name} for every team in the league this year, live from ESPN."""
    leagues = get_leagues_for_year(year)
    meta = next((l for l in leagues if l['name'] == league_name), None)
    if meta is None:
        raise ValueError(f"No ESPN credentials/league_id for {league_name!r} in {year}")
    api = League(league_id=meta['league_id'], year=year,
                 espn_s2=meta['espn_s2'], swid=meta['swid'])
    return {t.owners[0]['id']: t.team_name for t in api.teams if t.owners}


def _last_year_standings(league_name, last_year):
    """{owner_id: (W, PF)} from last season, for ranking into tiers."""
    ts = hof.team_seasons()
    g = ts[(ts['League'] == registry.canonical(league_name)) & (ts['Year'] == last_year)]
    return {row['Owner ID']: (row['W'], row['PF']) for _, row in g.iterrows()}


def _last_year_finalists(league_name, last_year):
    """(champion_owner_id, runner_up_owner_id), or None if no finals data."""
    ts = hof.team_seasons()
    g = ts[(ts['League'] == registry.canonical(league_name)) & (ts['Year'] == last_year)
           & ts['Reached Final']]
    if len(g) != 2:
        return None
    champ = g[g['Champion']]
    other = g[~g['Champion']]
    if len(champ) != 1 or len(other) != 1:
        return None
    return champ.iloc[0]['Owner ID'], other.iloc[0]['Owner ID']


def _meeting_counts(league_name, owner_ids):
    """{frozenset({a, b}): all-time meetings}, restricted to this year's roster."""
    tg = lt.team_games(league_name)
    valid = tg.dropna(subset=['Owner ID', 'Opp Owner ID'])
    valid = valid[valid['Owner ID'].isin(owner_ids) & valid['Opp Owner ID'].isin(owner_ids)]
    counts = {}
    for a, b in zip(valid['Owner ID'], valid['Opp Owner ID']):
        key = frozenset((a, b))
        counts[key] = counts.get(key, 0) + 1
    return {k: v // 2 for k, v in counts.items()}  # each game counted once per side


# ---------------------------------------------------------------- scheduling

def round_robin(teams):
    """List of rounds; each round is a list of (team_a, team_b) pairs covering everyone once."""
    teams = list(teams)
    n = len(teams)
    assert n % 2 == 0, "round robin needs an even number of teams"
    fixed, rotating = teams[0], teams[1:]
    rounds = []
    for _ in range(n - 1):
        arr = [fixed] + rotating
        rounds.append([(arr[i], arr[n - 1 - i]) for i in range(n // 2)])
        rotating = [rotating[-1]] + rotating[:-1]
    return rounds


def rivalry_week(teams, meeting_counts, forced_pair=None):
    """Championship rematch first (if both teams are here), then greedy by meeting count."""
    used = set()
    pairs = []
    if forced_pair and all(t in teams for t in forced_pair):
        pairs.append(tuple(forced_pair))
        used.update(forced_pair)
    remaining = [t for t in teams if t not in used]
    candidates = sorted(
        ((meeting_counts.get(frozenset((a, b)), 0), a, b)
         for i, a in enumerate(remaining) for b in remaining[i + 1:]),
        key=lambda x: -x[0])
    for _, a, b in candidates:
        if a in used or b in used:
            continue
        pairs.append((a, b))
        used.update((a, b))
    return pairs


def make_tiers(ranked_teams, tier_size=3):
    return [ranked_teams[i:i + tier_size] for i in range(0, len(ranked_teams), tier_size)]


def _tier_hub(tier, used_pairs):
    """Pick the hub (plays both tier-mates) so the tier's two in-tier games avoid any pair
    already matched in `used_pairs` (e.g. rivalry week). Defaults to the middle-ranked team."""
    best, mid, worst = tier
    conflicting = [pair for pair in itertools.combinations(tier, 2)
                   if frozenset(pair) in used_pairs]
    if conflicting:
        bad = set(conflicting[0])
        hub = next(t for t in tier if t not in bad)
    else:
        hub = mid
    others = [t for t in tier if t != hub]
    return hub, others[0], others[1]


def tiered_weeks(ranked_teams, used_pairs, tier_size=3):
    """Two weeks of pairings built from strength tiers. `used_pairs` = pairs already
    played this season's extra weeks (so far), to avoid a 3rd meeting."""
    tiers = make_tiers(ranked_teams, tier_size)
    assert len(tiers) % 2 == 0, "need an even number of tiers to pair leftovers across tiers"

    hubs = [_tier_hub(tier, used_pairs) for tier in tiers]

    week_a, week_b = [], []
    leftovers_a, leftovers_b = [], []
    for hub, o1, o2 in hubs:
        week_a.append((hub, o1))
        week_b.append((hub, o2))
        leftovers_a.append(o2)
        leftovers_b.append(o1)

    def cross_pair(leftovers):
        # try adjacent-tier pairing first, fall back to the other grouping if it repeats a pair
        for grouping in [list(zip(leftovers[0::2], leftovers[1::2])),
                         list(zip(leftovers, leftovers[1:] + leftovers[:1]))]:
            if all(frozenset(p) not in used_pairs for p in grouping):
                return grouping
        raise RuntimeError(f"couldn't find a conflict-free cross-tier pairing for {leftovers}")

    week_a += cross_pair(leftovers_a)
    week_b += cross_pair(leftovers_b)
    return week_a, week_b


def validate_schedule(all_weeks, teams):
    """Every week covers every team exactly once; no team faces the same opponent 3+ times."""
    opponent_counts = {t: {} for t in teams}
    for week in all_weeks:
        seen = set()
        for a, b in week:
            assert a not in seen and b not in seen, f"team double-booked in a week: {a}, {b}"
            seen.update((a, b))
            opponent_counts[a][b] = opponent_counts[a].get(b, 0) + 1
            opponent_counts[b][a] = opponent_counts[b].get(a, 0) + 1
        assert seen == set(teams), f"week doesn't cover every team: missing {set(teams) - seen}"
    for t, opps in opponent_counts.items():
        for opp, n in opps.items():
            assert n <= 2, f"{t} faces {opp} {n} times this season"


# --------------------------------------------------------------------------

def build_schedule(league_name, year, tier_size=3):
    last_year = year - 1
    roster = _current_roster(league_name, year)
    owner_ids = list(roster.keys())

    standings = _last_year_standings(league_name, last_year)
    ranked = sorted(owner_ids,
                     key=lambda o: standings.get(o, (-1, 0.0)),
                     reverse=True)

    finalists = _last_year_finalists(league_name, last_year)
    meetings = _meeting_counts(league_name, owner_ids)

    rr = round_robin(owner_ids)
    rivalry = rivalry_week(owner_ids, meetings, forced_pair=finalists)
    used_pairs = {frozenset(p) for p in rivalry}
    wk_a, wk_b = tiered_weeks(ranked, used_pairs, tier_size=tier_size)

    all_weeks = rr + [rivalry, wk_a, wk_b]
    validate_schedule(all_weeks, owner_ids)

    notes = []
    if finalists is None:
        notes.append("No championship-rematch forced: last year's finalists aren't both "
                      "in the league this year (or final data is missing).")
    return all_weeks, roster, notes


def to_dataframe(all_weeks, roster):
    rows = []
    for wk, pairs in enumerate(all_weeks, start=1):
        for a, b in pairs:
            rows.append({'Week': wk, 'Team A': roster[a], 'Team B': roster[b]})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--league', default='Pennoni Younglings')
    ap.add_argument('--year', type=int, required=True)
    ap.add_argument('--tier-size', type=int, default=3)
    ap.add_argument('--out', default=None, help='optional CSV path to write the schedule to')
    args = ap.parse_args()

    all_weeks, roster, notes = build_schedule(args.league, args.year, tier_size=args.tier_size)
    df = to_dataframe(all_weeks, roster)

    n = len(all_weeks)
    labels = {n - 2: 'rivalry week', n - 1: 'strength tier', n: 'strength tier'}
    for wk in sorted(df['Week'].unique()):
        label = labels.get(wk, 'round robin')
        print(f"\nWeek {wk} ({label}):")
        for _, row in df[df['Week'] == wk].iterrows():
            print(f"  {row['Team A']}  vs  {row['Team B']}")

    for note in notes:
        print(f"\nNote: {note}")

    if args.out:
        df.to_csv(args.out, index=False)
        print(f"\nWrote {len(df)} games to {args.out}")


if __name__ == '__main__':
    main()
