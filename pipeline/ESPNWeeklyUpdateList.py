import os as _os, sys as _sys
_d = _os.path.dirname(_os.path.abspath(__file__))
while _d != _os.path.dirname(_d) and not _os.path.exists(_os.path.join(_d, 'paths.py')):
    _d = _os.path.dirname(_d)
_sys.path.insert(0, _d)
from credentials import CRED
import pandas as pd
from espn_api.football import League
import pandas as pd
import time
from tabulate import tabulate
from operator import itemgetter
# import xlsxwriter
from itertools import combinations
import itertools
import math
import numpy as np
import random
import openpyxl
import runpy
from ffapp import league_registry as registry
from ffapp.metrics.monte_carlo_odds import (
    calculate_team_stats,
    simulate_remaining_season,
    create_summary_dataframes,
    add_weekly_analysis_to_main,
    calculate_remaining_schedule_difficulty,
    simulate_playoff_bracket,
    create_playoff_bracket_summary,
)
from ffapp.espn.all_matchups import get_weeks_matchups
from ffapp.metrics.create_betting_odds import create_betting_odds
from ffapp.metrics.owner_overrides import resolve_owner, owner_id_for
from ffapp.espn import week_utils
from ffapp.espn import league_settings
from ffapp.espn import transactions
from paths import DATA_DIR, LEAGUES_DIR

start_time = time.time()

louie_s2 = CRED["louie_s2"]
prahlad_s2 = CRED["prahlad_s2"]
la_s2 = CRED["la_s2"]
hannah_s2 = CRED["hannah_s2"]
ava_s2 = CRED["ava_s2"]
matt_s2 = CRED["matt_s2"]
elle_s2 = CRED["elle_s2"]
dave_s2 = CRED["dave_s2"]
ayush_s2 = CRED["ayush_s2"]
nolan_s2 = CRED["nolan_s2"]
prahlad2_s2 = CRED["prahlad2_s2"]
amanda_s2 = CRED["amanda_s2"]
ayush_s2_2026 = CRED["ayush_s2_2026"]
ayush_league2_s2 = CRED["ayush_league2_s2"]
# List of league configurations
year = 2026
from ffapp.leagues_config import get_leagues_for_year

leagues = get_leagues_for_year(year)

# leagues = [
#     # # Pennoni Younglings
#     # {"league_id": 310334683, "year": year, "espn_s2": louie_s2, "swid": CRED["louie_swid"], "name": "Pennoni Younglings"},
#     # Family League
#     {"league_id": 1343668602, "year": year, "espn_s2": louie_s2, "swid": CRED["louie_swid"], "name": "Family League"},
#     # # EBC League
#     # {"league_id": 1118513122, "year": year, "espn_s2": louie_s2, "swid": CRED["louie_swid"], "name": "EBC League"},
#     # # Game of Yards
#     # {"league_id": 1781851, "year": year, "espn_s2": prahlad_s2, "swid": CRED["prahlad_swid"], "name": "Game of Yards!"},
#     # # Brown Munde
#     # {"league_id": 367134149, "year": year, "espn_s2": prahlad_s2, "swid": CRED["prahlad_swid"], "name": "Brown Munde"},
#     # # Turf On Grade 2.0 League
#     # {"league_id":1242265374, "year":year, "espn_s2":CRED["turf_s2"], "swid":CRED["prahlad_swid"], "name": "Turf On Grade 2.0"},
#     # # Las League
#     # {"league_id": 1049459, "year": year, "espn_s2": la_s2, "swid": CRED["la_swid"], "name": "THE BEST OF THE BEST"},
#     # # Hannahs League
#     # {"league_id": 1399036372, "year": year, "espn_s2": hannah_s2, "swid": CRED["hannah_swid"], "name": "The Girl's Room 💞🏈"},
#     # # Avas League
#     # {"league_id": 417131856, "year": year, "espn_s2": ava_s2, "swid": CRED["ava_swid"], "name": "Philly Extra Special"},
#     # # Matts League
#     # {"league_id": 29400230, "year": year, "espn_s2": matt_s2, "swid": CRED["matt_swid"], "name": "BP- Loudoun 2025"},
#     # # Ayush League
#     # {"league_id": 558148583, "year": year, "espn_s2": ayush_s2_2026, "swid": CRED["ayush_swid_2026"], "name": "Ross' Fantasy League"},
#     # # Nolans League
#     # {"league_id": 496646254, "year": year, "espn_s2": nolan_s2, "swid": CRED["nolan_swid"], "name": "Nolan's League"},
#     # # The Goofy Goobers League
#     # {"league_id": 1616305229, "year": year, "espn_s2": prahlad2_s2, "swid": CRED["prahlad_swid"], "name": "The Goofy Goobers"},
#     # # Campers and Skiers and Prahlad League
#     # {"league_id": 47829282, "year": year, "espn_s2": prahlad2_s2, "swid": CRED["prahlad_swid"], "name": "Campers and Skiers and Prahlad"},
#     # # Amandas League
#     # {"league_id": 1165085642, "year": year, "espn_s2": "AEBShd2SDIa7%2BvTUJZKxCHVtyGxh%2Bvu1Tlz6HGKABaqowv3SBk%2Fu5FXgGKaVf7cI%2BPDKtpfHPVRvZV3Fbuu0UDGrNtVrUcwEVScJ8KjZtjxn%2F8fJThHcOjzk%2FaZe1qWGwOicnMEG5j6O3H%2BT9HA2pRRt94zOaUj9yyOgHV1Z9gLRGfazxfc4UP3LIyITE85shykkjiwwMpSyVCsw1Ze1I8WsX048NNrCfPqghNKlGO%2FlaSE0YKlWrYyfz8wFo4CoZyeczkUl%2BIb1jb05YWB6YZkH5Sytxnjrc7PP%2FL73uAJGdA%3D%3D", "swid": "{9979E92C-9818-4436-9671-ABA329BBE6D9}", "name": "Amandas League"},
#     # # Ayush League
#     # {"league_id": 250835749, "year": year, "espn_s2": ayush_league2_s2, "swid": CRED["ayush_league2_swid"], "name": "Ayush League"},
# ]

# Loop through each league configuration
for league_config in leagues:
    _league_start = time.time()
    try:
        # Resolve the id for this season: a league ESPN rebuilt keeps its old
        # id resolvable, so a hardcoded one fails silently rather than loudly.
        _lid = (registry.league_id_for(league_config["name"], league_config["year"])
                or league_config["league_id"])
        _step_start = time.time()
        league = League(
            league_id=_lid,
            year=league_config["year"],
            espn_s2=league_config["espn_s2"],
            swid=league_config["swid"],
        )
        print(f"Processing league: {league_config['name']}")
        print(f"  [timing] League() fetch: {time.time() - _step_start:.1f}s")
    
        settings = league.settings

        # Canonical, not raw: ESPN renames leagues, and filing under the new
        # name silently forks a league's history into two (see league_registry).
        leagueName = registry.canonical(settings.name.replace(" 22/23", ""))
        league_settings.save_settings(leagueName, year, settings)
        fileName = leagueName + " "+str(year)
        file = leagueName + ".xlsx"

        # team_owners = [team.owners for team in league.teams]
        team_names = [team.team_name for team in league.teams]
        team_scores = [team.scores for team in league.teams] 
        team_scores_x = [team.scores for team in league.teams] 
        schedules = []
        for team in league.teams:
            schedule = [opponent.team_name for opponent in team.schedule]
            schedules.append(schedule)


        # Store data in DataFrames 
        scores_df = pd.DataFrame(team_scores, index=team_names)

        # Weeks played, derived from the scores (ffapp/espn/week_utils.py).
        # current_week is the next week to play, so range(1, current_week)
        # walks exactly the completed weeks - including the final one, which
        # the old `scores_df.shape[1]` fallback silently dropped. Replaces a
        # hard-coded `current_week = 19`.
        current_week = week_utils.current_week(scores_df)
        print(f"{leagueName}: {current_week - 1} weeks played, current week {current_week}")
        schedules_df = pd.DataFrame(schedules, index=team_names)
        # print(scores_df)
        # print()
        # print(schedules_df)
        # For every week, and every (team, hypothetical-opponent) pair, work out
        # whether `team` would have won that week had it used `opponent`'s
        # schedule instead of its own - this is the "wins against every
        # schedule" matrix that LPI and Expected Wins are built from. The
        # original approach recomputed that full n^2 matrix from scratch for
        # every week 1..current_week (O(weeks^2 * teams^2)): each week's
        # single-week result doesn't depend on which week we're "viewing from",
        # so computing it once per week and cumulatively summing gives the
        # identical numbers in O(weeks * teams^2) - verified byte-identical
        # against the original nested-loop output on real league data before
        # swapping it in.
        n_teams = len(team_names)
        team_pos = {name: i for i, name in enumerate(team_names)}
        scores_arr = scores_df.to_numpy(dtype=float)
        opp_idx_arr = schedules_df.applymap(team_pos.get).to_numpy()

        W = current_week - 1  # weeks actually played
        win_stack = np.zeros((W, n_teams, n_teams), dtype=np.int64)
        loss_stack = np.zeros((W, n_teams, n_teams), dtype=np.int64)
        tie_stack = np.zeros((W, n_teams, n_teams), dtype=np.int64)

        for i in range(W):
            week_scores = scores_arr[:, i]            # each team's real score this week
            real_opp = opp_idx_arr[:, i]               # each team's real opponent this week
            oppo_score = week_scores[real_opp]         # score of whoever O's opponent was this week

            # general case: team's real score vs. what hypothetical-opponent O's
            # real opponent scored this week (the "strength of schedule" swap)
            diff_general = week_scores[:, None] - oppo_score[None, :]
            # when O is the team itself, or O is the team's actual opponent this
            # week, that reduces to the team's own real result this week -
            # using the general formula there would wrongly compare a team to
            # itself (opponents play each other, so O's opponent is the team)
            diff_real = week_scores - oppo_score
            idx_range = np.arange(n_teams)
            is_self_or_real_opponent = ((idx_range[None, :] == idx_range[:, None])
                                        | (idx_range[None, :] == real_opp[:, None]))
            diff = np.where(is_self_or_real_opponent, diff_real[:, None], diff_general)

            win_stack[i] = diff > 0
            loss_stack[i] = diff < 0
            tie_stack[i] = diff == 0

        cum_win = np.cumsum(win_stack, axis=0)
        cum_loss = np.cumsum(loss_stack, axis=0)
        cum_tie = np.cumsum(tie_stack, axis=0)

        # Only the final week's full win/loss/tie grid is kept (the 'Schedule
        # Grid' sheet); every earlier week's grid was discarded after reducing
        # it to that week's LPI score, same as before.
        w_last, l_last, t_last = cum_win[W - 1], cum_loss[W - 1], cum_tie[W - 1]
        records_df = pd.DataFrame(
            [[f"{w_last[a, b]}-{l_last[a, b]}-{t_last[a, b]}" for b in range(n_teams)]
             for a in range(n_teams)],
            index=team_names, columns=team_names,
        )
        total_wins_weekly_df = pd.DataFrame(w_last, index=team_names, columns=team_names)

        lpi_weekly_df = pd.DataFrame(index=team_names)
        num_teams_in_league = n_teams
        for week in range(1, W + 1):
            wins_matrix = cum_win[week - 1]
            team_wins = wins_matrix.sum(axis=1)
            schedule_wins = wins_matrix.sum(axis=0)
            lpi_scores = np.round((team_wins - schedule_wins) * (12 / num_teams_in_league)).astype(int)
            week_name = "Week " + str(week)
            lpi_weekly_df[week_name] = lpi_scores
        lpi_weekly_df = lpi_weekly_df.sort_values(by=[week_name], ascending=[False])
        # Display the DataFrame with LPI scores for each week

        # Calculate actual wins
        actual_records = records_df.values.diagonal()
        # Calculate the total wins for each team
        team_wins = total_wins_weekly_df.sum(axis=1)
        avg_team_wins = team_wins / len(team_names)
        # Calculate expected wins
        expected_wins = total_wins_weekly_df.mean(axis=1)

        # Calculate differences
        differences = avg_team_wins - total_wins_weekly_df.values.diagonal()
        # Create a DataFrame for ranking
        rank_df = pd.DataFrame({
            'Team': team_names,
            'Expected Wins': avg_team_wins,
            'Difference': differences,
            'Record': actual_records,
        })
        # print(rank_df)
        # Create schedule_rank_df
        schedule_rank_df = pd.DataFrame({
            'Teams': rank_df['Team'],
            'Wins Against Schedule': [sum(total_wins_weekly_df[team]) / len(team_names) for team in rank_df['Team']],
            'Record': rank_df['Record']
        })
        # print(schedule_rank_df)


        # Function to format the change value
        def format_change(change):
            if change > 0:
                return f'↑{change}'
            elif change < 0:
                return f'↓{abs(change)}'
            else:
                return str(change)

        # lpi_weekly_df.insert(loc = 0, column = 'Teams', value = lpi_weekly_df.index)
        # lpi_weekly_df.reset_index(drop=True, inplace=True)

        # Needs two completed weeks to diff. With one week played the old
        # `> 1` test still ran and looked up a non-existent 'Week 0'.
        if current_week > 2:
            # Calculate the "Change from last week" column
            lpi_weekly_df['Change From Last Week'] = lpi_weekly_df[week_name] - lpi_weekly_df['Week ' + str(week - 1)]
            # Apply the formatting function to the "Change from last week" column
            lpi_weekly_df['Change From Last Week'] = lpi_weekly_df['Change From Last Week'].apply(format_change)
        else:
            lpi_weekly_df['Change From Last Week'] = 0

        # Display the updated DataFrame
        # print(lpi_weekly_df)
        def owner_df_creation(league):
            """
            Creates a DataFrame mapping owner IDs to Display Names and Team Names for a given league.

            Parameters:
            - league (League): The league object.

            Returns:
            - pd.DataFrame: A DataFrame with columns 'Display Name', 'ID', and 'Team Name'.
            """
            # Co-owned teams resolve to their canonical owner (owner_overrides)
            data = []
            for team in league.teams:
                owner = resolve_owner(league, team)
                data.append({
                    "Display Name": f"{owner.get('firstName', '')} {owner.get('lastName', '')}".strip(),
                    "ID": owner.get('id'),
                    "Team Name": team.team_name
                })

            # Create the DataFrame
            return pd.DataFrame(data)

        owner_df = owner_df_creation(league)
        team_dict = dict(zip(owner_df['Team Name'], owner_df['Display Name']))
        # Display the updated DataFrame
        # print(lpi_weekly_df)
        lpi_df = lpi_weekly_df[[week_name, 'Change From Last Week']]
        lpi_df = lpi_df.rename(columns={week_name: "Louie Power Index (LPI)"})
        lpi_df.insert(loc = 0, column = 'Teams', value = lpi_df.index)

        lpi_df.insert(loc = 1, column = 'Owners', value = "")
        # Map the records to lpi_df based on matching team names
        lpi_df['Owners'] = lpi_df['Teams'].map(team_dict)

        lpi_df.reset_index(drop=True, inplace=True)
        lpi_df.index = lpi_df.index + 1 
        lpi_df.insert(loc = 3, column = 'Record', value = "")
        # Create a dictionary to map team names to records from rank_df
        team_to_record = dict(zip(rank_df['Team'], rank_df['Record']))

        # Map the records to lpi_df based on matching team names
        lpi_df['Record'] = lpi_df['Teams'].map(team_to_record)
        # team_dict = dict(zip(team_names, team_owners))

        # Apply dictionary mapping to Teams column
        # lpi_df.insert(1, "Owner", lpi_df['Teams'].map(team_dict))
        print(lpi_df)

        matchup_results = []
        _step_start = time.time()
        # Iterate through each week's matchups
        for week in range(1, current_week):
            matchups = league.scoreboard(week)
            for matchup in matchups:
                if matchup.home_score == 0 or matchup.away_score == 0:
                    # Skip this matchup
                    continue
                home_team = matchup.home_team.team_name
                away_team = matchup.away_team.team_name
                # Get LPI for home and away teams for this week
                home_lpi = lpi_weekly_df.at[home_team, 'Week ' + str(week)]
                away_lpi = lpi_weekly_df.at[away_team, 'Week ' + str(week)]
                # Calculate LPI difference
                higher_lpi = max(home_lpi, away_lpi)
                lower_lpi = min(home_lpi, away_lpi)
                lpi_difference = higher_lpi - lower_lpi
                # Determine the winner of the matchup
                winner = home_team if matchup.home_score > matchup.away_score else away_team
                # Record the matchup results and LPI differences
                matchup_result = {
                    'Week': week,
                    'Home Team': home_team,
                    'Away Team': away_team,
                    'Home LPI': home_lpi,
                    'Away LPI': away_lpi,
                    'LPI Difference': lpi_difference,
                    'Winner': winner
                }
                # Append the dictionary to the list
                matchup_results.append(matchup_result)
        print(f"  [timing] scoreboard() x{current_week - 1} weeks: {time.time() - _step_start:.1f}s")
        # Convert the list of matchup results to a DataFrame
        matchup_results_df = pd.DataFrame(matchup_results)
        # Find the biggest upsets based on LPI difference
        biggest_upsets = matchup_results_df.nlargest(30, 'LPI Difference')
        # Filter for rows where the LPI_Difference is negative and the AwayTeam won
        upsets_df = biggest_upsets[((biggest_upsets['Winner'] == biggest_upsets['Away Team']) & (biggest_upsets['Home LPI'] > biggest_upsets['Away LPI'])) | ((biggest_upsets['Winner'] == biggest_upsets['Home Team']) & (biggest_upsets['Away LPI'] > biggest_upsets['Home LPI']))]
        upsets_df.reset_index(drop=True, inplace=True)

        schedule_rank_df = schedule_rank_df.sort_values(by=['Wins Against Schedule'], ascending=[True])
        schedule_rank_df.reset_index(drop=True, inplace=True)
        schedule_rank_df.index = schedule_rank_df.index + 1 
        # print(schedule_rank_df)

        # Sort the DataFrame by total wins and difference
        rank_df = rank_df.sort_values(by=['Expected Wins', 'Difference'], ascending=[False, True])
        rank_df.reset_index(drop=True, inplace=True)
        rank_df.index = rank_df.index + 1

        # odds_df = oddsCalculator()
        # print(odds_df)

        playoff_df = None   # set below once playoff rounds have been played

        # Regular-season-projection sheets (Playoff Odds, Betting Odds via
        # create_betting_odds.py, Remaining Schedule Difficulty, Playoff Odds
        # By Week) stop meaning anything once the bracket is set - there's no
        # more "remaining schedule" or "will they make it" once that's
        # decided. Computed unconditionally (cheap, no extra ESPN calls) so
        # it's available below regardless of whether any playoff week has
        # actually finished yet.
        season_over = week_utils.regular_season_over(scores_df, settings.reg_season_count)
        playoff_teams_seeded = [
            team.team_name for team in league.standings_weekly(settings.reg_season_count)
        ][:settings.playoff_team_count]

        # Only report playoff rounds that have actually been played. The old
        # `current_week > reg_season_count` test fired before the first playoff
        # game finished, then asked the LPI sheet for weeks it had no columns for.
        playoff_week_indices = week_utils.completed_playoff_week_indices(
            scores_df, settings.reg_season_count
        )
        if playoff_week_indices:
            # Use the LPI table computed in this run rather than re-reading the
            # previous run's workbook: that file does not exist on a league's
            # first run, and a stale copy is missing the weeks being reported.
            lpi_week_df = lpi_weekly_df.drop(columns=['Change From Last Week'], errors='ignore')

            # --------------------------------------------------------------------------------------
            # PLAYOFF RESULTS
            # --------------------------------------------------------------------------------------

            # team_owners = [team.owners for team in league.teams]
            team_names = [team.team_name for team in league.teams]
            team_scores = [team.scores for team in league.teams] 

            schedules = []
            for team in league.teams:
                schedule = [opponent.team_name for opponent in team.schedule]
                schedules.append(schedule)

            # (Removed a second, buggy current_week calculation here. It
            # reassigned current_week with the old `shape[1]` fallback, so during
            # the playoffs the Monte Carlo calls further down ran with a
            # different week than the rest of the script.)

            # Store data in DataFrames
            scores_df = pd.DataFrame(team_scores, index=team_names)
            schedules_df = pd.DataFrame(schedules, index=team_names)
            # print(scores_df)
            last_column_name = scores_df.columns[-1]
            # print(schedules_df)

            # Playoff teams and seeds
            standings = [team.team_name for team in league.standings_weekly(settings.reg_season_count)]
            num_playoff_teams = settings.playoff_team_count
            playoff_teams = standings[:num_playoff_teams]  # Top teams in the playoffs
            reg_season_count = settings.reg_season_count
            # Initialize the results list
            playoff_results = []

            # Function to determine round name based on number of teams
            def get_round_name(num_teams):
                if num_teams >= 5:
                    return "Quarter Final"
                elif num_teams >= 3:
                    return "Semi Final"
                elif num_teams == 2:
                    return "Championship"
                else:
                    return "Final Team"  # Special case if there's one team left (shouldn't be used in matchups)

            # Iterate through playoff weeks
            last_column_name = scores_df.columns[-1]
            for week in playoff_week_indices:
                round_name = get_round_name(len(playoff_teams))
                # print(f"Processing Playoff Round {round_name} (Week {week + 1})")
                # print(playoff_teams)
                # print()
                advancing_teams = []  # Teams that win in the current week
                round_number = week - reg_season_count + 1
                teams_already_processed = set()  # Track teams already in a matchup

                # Matchups: process playoff teams
                for team in playoff_teams:
                    # Skip if this team has already been processed in a matchup
                    if team in teams_already_processed:
                        continue

                    opponent = schedules_df.loc[team, week]  # Get opponent for the current week

                    # Skip if the team has a bye (e.g., they face themselves)
                    if opponent == team:
                        playoff_results.append({
                            "Round": round_name,
                            "Team 1": team,
                            "Seed 1": standings.index(team) + 1,
                            "Score 1": scores_df.loc[team, week],
                            "Team 1 LPI": lpi_week_df.loc[team, f"Week {week + 1}"],  # Add LPI value
                            "Team 2": "Bye",
                            "Seed 2": "-",
                            "Score 2": "-",
                            "Team 2 LPI": "-",
                            "Winner": team
                        })
                        advancing_teams.append(team)  # Auto-advance the team
                        continue

                    # Skip if the opponent has already been processed
                    if opponent in teams_already_processed:
                        continue

                    # Retrieve team and opponent scores
                    score_1 = scores_df.loc[team, week]
                    score_2 = scores_df.loc[opponent, week]

                    # Retrieve LPI values
                    team_1_lpi = lpi_week_df.loc[team, f"Week {week + 1}"]
                    team_2_lpi = lpi_week_df.loc[opponent, f"Week {week + 1}"]

                    # Determine seeds
                    seed_1 = standings.index(team) + 1
                    seed_2 = standings.index(opponent) + 1

                    # Determine winner
                    if score_1 > score_2:
                        winner = team
                    elif score_2 > score_1:
                        winner = opponent
                    else:
                        winner = "Tie"  # Handle tie scenario if needed

                    # Append results to the playoff results list
                    playoff_results.append({
                        "Round": round_name,
                        "Team 1": team,
                        "Seed 1": seed_1,
                        "Score 1": score_1,
                        "Team 1 LPI": team_1_lpi,
                        "Team 2": opponent,
                        "Seed 2": seed_2,
                        "Score 2": score_2,
                        "Team 2 LPI": team_2_lpi,
                        "Winner": winner
                    })

                    # Add the winner to the advancing teams list
                    advancing_teams.append(winner)

                    # Mark both teams as processed
                    teams_already_processed.add(team)
                    teams_already_processed.add(opponent)

                # Update playoff_teams for the next round
                playoff_teams = advancing_teams
                round_number += 1

                # Break the loop if there is only one team left (champion)
                if len(playoff_teams) <= 1:
                    break

            # Convert results to DataFrame
            playoff_df = pd.DataFrame(playoff_results)

            # Display the DataFrame
            # print(playoff_df)

            # Written with the rest of the sheets below. Appending here used to
            # be pointless: the xlsxwriter call that follows recreates the
            # workbook from scratch and wiped this sheet every run.

        # Previous run's per-week playoff odds, if any - weeks already decided
        # are reused rather than re-simulated (see monte_carlo_odds.FRESH_WEEKS).
        # Must be read before `pd.ExcelWriter` below opens this same path: once
        # that write handle is open, reading the "old" file back is unreliable
        # (this is why the cache silently never hit when read after it).
        cached_weekly_df = None
        workbook_path = f"{LEAGUES_DIR}/{fileName}.xlsx"
        if _os.path.exists(workbook_path):
            try:
                cached_weekly_df = pd.read_excel(
                    workbook_path, sheet_name='Playoff Odds By Week', index_col=0
                )
            except Exception:
                cached_weekly_df = None

        writer = pd.ExcelWriter(f"{LEAGUES_DIR}/{fileName}.xlsx", engine='xlsxwriter')
        records_df.to_excel(writer, sheet_name='Schedule Grid')
        schedule_rank_df.to_excel(writer, sheet_name='Wins Against Schedule')
        rank_df.to_excel(writer, sheet_name='Expected Wins')
        teams = league.teams
        reg_season_count = settings.reg_season_count
        num_playoff_teams = settings.playoff_team_count
        _step_start = time.time()
        team_stats = calculate_team_stats(teams, scores_df, current_week, reg_season_count)

        if not season_over:
            # Regular season still in progress: everything below is a
            # projection of the *remaining regular season* (who makes the
            # playoffs, what seed, how hard what's left is) - see
            # CLAUDE.md/the playoff-bracket-odds section below for why this
            # stops once the bracket is set.
            final_records, playoff_makes, last_place_finishes, seed_counts = simulate_remaining_season(
                teams, team_stats, current_week, reg_season_count, num_playoff_teams
            )
            summary_df, seed_df = create_summary_dataframes(
                team_stats, final_records, playoff_makes, last_place_finishes, seed_counts, num_playoff_teams, 1000, len(teams), reg_season_count
            )
            summary_df = (
                summary_df.sort_values('Playoff_Chance_Pct', ascending=False)
                .reset_index(drop=True)
                .set_index("Team")
            )

            remaining_schedue_df = calculate_remaining_schedule_difficulty(
                team_stats, schedules_df, lpi_df, current_week, reg_season_count
            )

            seed_df = (
                seed_df.sort_values('Chance of Making Playoffs', ascending=False)
                    .reset_index(drop=True)
                    .set_index("Team")
            )

            # Or use the integrated function for full output
            weekly_df = add_weekly_analysis_to_main(
                teams, scores_df, reg_season_count, num_playoff_teams, current_week,
                cached=cached_weekly_df
            )
            seed_df.to_excel(writer, sheet_name='Playoff Odds')
            weekly_df.to_excel(writer, sheet_name='Playoff Odds By Week')
            remaining_schedue_df.to_excel(writer, sheet_name='Remaining Schedule Difficulty')
            summary_df.to_excel(writer, sheet_name='Record Odds')
        else:
            # Regular season is over and the bracket is set: simulate the
            # bracket itself (see monte_carlo_odds.simulate_playoff_bracket)
            # instead of "will they make the playoffs" projections.
            advance_counts, championship_counts, round_names, total_rounds = simulate_playoff_bracket(
                teams, team_stats, playoff_teams_seeded, scores_df, reg_season_count,
                settings.playoff_matchup_period_length, num_simulations=1000
            )
            bracket_df = create_playoff_bracket_summary(
                playoff_teams_seeded, advance_counts, championship_counts, round_names, total_rounds, 1000
            )
            bracket_df.to_excel(writer, sheet_name='Playoff Bracket Odds', index=False)

        print(f"  [timing] team_stats + simulation ({'regular season' if not season_over else 'playoff bracket'}): "
              f"{time.time() - _step_start:.1f}s")

        lpi_df.to_excel(writer, sheet_name='Louie Power Index')
        lpi_weekly_df.to_excel(writer, sheet_name='LPI By Week')
        upsets_df.to_excel(writer, sheet_name='Biggest Upsets')
        if playoff_df is not None:
            playoff_df.to_excel(writer, sheet_name='Playoff Results', index=False)
        _step_start = time.time()
        writer.close()
        print(f"  [timing] Excel write: {time.time() - _step_start:.1f}s")
        # --------------------------------------------------------------------------------------

        # --------------------------------------------------------------------------------------
        # TRANSACTIONS
        # Weekly roster snapshots plus the season's add/drop/trade log. Must run
        # in-season: ESPN serves the transaction feed for the current season only
        # and 404s it forever after, so a week missed here can never be recovered
        # with its real labels (the snapshots themselves stay backfillable).
        # Isolated in its own try - a transaction failure must not lose the
        # workbook that was just written above.
        # --------------------------------------------------------------------------------------
        _step_start = time.time()
        try:
            transactions.build_season(league, leagueName, year)
        except Exception as e:
            print(f"  transactions skipped for {leagueName}: {type(e).__name__}: {e}")
        print(f"  [timing] transactions.build_season: {time.time() - _step_start:.1f}s")
        # --------------------------------------------------------------------------------------
        print(f"  [timing] TOTAL for {league_config['name']}: {time.time() - _league_start:.1f}s")
    except Exception as e:
        # Handle errors, such as the league not existing
        print(f"Error: League '{league_config['name']}' for year {league_config['year']} does not exist or could not be loaded.")
        print(f"Details: {str(e)}")
        print(f"  [timing] TOTAL for {league_config['name']} (failed): {time.time() - _league_start:.1f}s")
        continue  # Move to the next league

# --------------------------------------------------------------------------------------
# CURRENT WEEK RESULTS
# Appends the most recently completed week's box scores for every league to
# data/all_matchups.csv (ffapp/espn/all_matchups.py's get_weeks_matchups).
# This used to silently no-op: a single league's box_scores failure made that
# function `return None` for the whole batch, and its own week number came
# from ESPN's `league.current_week` rather than the scores-based week_utils
# logic the rest of this script uses - both fixed 2026-12-14. Isolated in its
# own try - a failure here must not block create_betting_odds/rebuild_aggregates
# below.
# --------------------------------------------------------------------------------------
try:
    all_matchups_df = get_weeks_matchups(leagues, year)
    if all_matchups_df is not None and not all_matchups_df.empty:
        try:
            current_matchups = pd.read_csv(f"{DATA_DIR}/all_matchups.csv")
            all_matchups_df = pd.concat([current_matchups, all_matchups_df])
        except FileNotFoundError:
            print("No existing all_matchups.csv found, creating a new one.")
        all_matchups_df = all_matchups_df.drop_duplicates(
            subset=['League', 'Year', 'Week', 'Home Team', 'Away Team'], keep='last'
        ).reset_index(drop=True)
        all_matchups_df["Home Predicted Score"] = all_matchups_df["Home Predicted Score"].round(2)
        all_matchups_df["Away Predicted Score"] = all_matchups_df["Away Predicted Score"].round(2)
        all_matchups_df["Predicted Winner"] = all_matchups_df.apply(lambda row: row["Home Team"] if row["Home Predicted Score"] > row["Away Predicted Score"] else (row["Away Team"] if row["Away Predicted Score"] > row["Home Predicted Score"] else "Tie"), axis=1)
        all_matchups_df["Actual Winner"] = all_matchups_df.apply(lambda row: row["Home Team"] if row["Home Score"] > row["Away Score"] else (row["Away Team"] if row["Away Score"] > row["Home Score"] else "Tie"), axis=1)
        all_matchups_df.to_csv(f"{DATA_DIR}/all_matchups.csv", index=False)
        print(f"Updated all_matchups.csv with {len(all_matchups_df)} total rows")
    else:
        print("No current-week matchups fetched; all_matchups.csv left unchanged")
except Exception as e:
    print(f"current week results skipped: {type(e).__name__}: {e}")
# --------------------------------------------------------------------------------------

create_betting_odds(leagues, year)

# --------------------------------------------------------------------------------------
# CROSS-LEAGUE AGGREGATES
# Rebuilds data/all_playoff_dfs.csv / all_playoffs_with_predictions.csv from
# the league workbooks just written above - offline, no ESPN calls. Per
# pipeline/rebuild_aggregates.py's own docstring: "Run it after any weekly
# update." Isolated in its own try so a failure here isn't mistaken for the
# ESPN pull above failing.
# --------------------------------------------------------------------------------------
try:
    runpy.run_path(_os.path.join(_d, 'pipeline', 'rebuild_aggregates.py'), run_name='__main__')
except Exception as e:
    print(f"rebuild_aggregates skipped: {type(e).__name__}: {e}")
# --------------------------------------------------------------------------------------

print("--- %s seconds ---" % (time.time() - start_time))