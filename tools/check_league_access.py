"""Given raw ESPN credentials, what does that actually get you?

Walks every league in the registry for the current year and reports, per
league, whether the credentials work and - if so - who owns each team. Meant
as a quick "what's broken right now" pass across all the leagues the pipeline
pulls, without touching any file under data/.

    python tools/check_league_access.py
    python tools/check_league_access.py --year 2025
"""
import os as _os
import sys as _sys

_d = _os.path.dirname(_os.path.abspath(__file__))
while _d != _os.path.dirname(_d) and not _os.path.exists(_os.path.join(_d, 'paths.py')):
    _d = _os.path.dirname(_d)
_sys.path.insert(0, _d)

import argparse
import sys

from espn_api.football import League

from ffapp.leagues_config import get_leagues_for_year

# League/team names often carry emoji; Windows consoles default to cp1252 and
# raise UnicodeEncodeError on them instead of just showing '?'.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(errors='replace')


def check_league_access(league_config):
    league = League(
        league_id=league_config["league_id"],
        year=league_config["year"],
        espn_s2=league_config["espn_s2"],
        swid=league_config["swid"],
    )
    settings = league.settings
    print(f"League: {settings.name} ({league.year})")
    print(f"Teams ({len(league.teams)}):")
    for team in league.teams:
        owner = team.owners[0].get('firstName', '?') if team.owners else '?'
        print(f"  {team.team_id:>2}  {team.team_name}  (owner: {owner})")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--year', type=int, default=2026)
    args = ap.parse_args()

    leagues = get_leagues_for_year(args.year)
    results = []
    for league_config in leagues:
        print(f"=== {league_config['name']} ({league_config['league_id']}) ===")
        try:
            check_league_access(league_config)
            results.append((league_config['name'], True, None))
        except Exception as e:
            print(f"  FAILED: {type(e).__name__}: {e}")
            results.append((league_config['name'], False, str(e)))
        print()

    print("=== Summary ===")
    failed = 0
    for name, ok, err in results:
        status = "OK" if ok else f"FAILED - {err}"
        if not ok:
            failed += 1
        print(f"  {name:<30} {status}")

    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
