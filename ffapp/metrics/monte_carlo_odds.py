import os as _os, sys as _sys
_d = _os.path.dirname(_os.path.abspath(__file__))
while _d != _os.path.dirname(_d) and not _os.path.exists(_os.path.join(_d, 'paths.py')):
    _d = _os.path.dirname(_d)
_sys.path.insert(0, _d)
from credentials import CRED
import pandas as pd
import numpy as np
from espn_api.football import League
from collections import defaultdict
import warnings
from paths import LEAGUES_DIR
from ffapp.espn import week_utils
warnings.filterwarnings('ignore')

def create_results_dataframe(teams, scores_df, current_week):
    """Create a dataframe of completed matchup results"""
    results = []
    
    for week in range(current_week - 1):  # weeks completed
        for team_idx, team in enumerate(teams):
            opponent = team.schedule[week]
            team_score = scores_df.iloc[team_idx, week]
            
            # Find opponent index
            opponent_idx = next(i for i, t in enumerate(teams) if t == opponent)
            opponent_score = scores_df.iloc[opponent_idx, week]
            
            # Only add each matchup once (avoid duplicates)
            if team_idx < opponent_idx:
                winner = team.team_name if team_score > opponent_score else opponent.team_name
                results.append({
                    'week': week + 1,
                    'team1': team.team_name,
                    'team1_score': team_score,
                    'team2': opponent.team_name,
                    'team2_score': opponent_score,
                    'winner': winner
                })
    
    return pd.DataFrame(results)

def calculate_team_stats(teams, scores_df, current_week, reg_season_count):
    """Calculate current stats and scoring statistics for each team"""
    return calculate_team_stats_for_week(teams, scores_df, current_week - 1, reg_season_count)

def simulate_remaining_season(teams, team_stats, current_week, reg_season_count, num_playoff_teams, num_simulations=1000):
    """Run Monte Carlo simulation for remaining REGULAR SEASON games only"""
    
    # Storage for simulation results
    final_records = defaultdict(list)
    playoff_makes = defaultdict(int)
    last_place_finishes = defaultdict(int)
    seed_counts = defaultdict(lambda: defaultdict(int))
    
    # Check if regular season is already complete
    remaining_reg_games = max(0, reg_season_count - (current_week - 1))
    
    for sim in range(num_simulations):
        # Initialize records for this simulation
        sim_records = {}
        
        for team_name, stats in team_stats.items():
            sim_records[team_name] = {
                'wins': stats['wins'], 
                'losses': stats['losses'],
                'ties': stats['ties'],
                'points_for': stats['total_points']
            }
        
        # Only simulate remaining REGULAR SEASON games
        for week in range(current_week, min(current_week + remaining_reg_games, reg_season_count + 1)):
            week_matchups = []
            used_teams = set()
            
            # Create matchups for this week
            for team_idx, team in enumerate(teams):
                if team.team_name in used_teams:
                    continue
                    
                if week - 1 < len(team.schedule):
                    opponent = team.schedule[week - 1]
                    if opponent.team_name not in used_teams:
                        week_matchups.append((team.team_name, opponent.team_name))
                        used_teams.add(team.team_name)
                        used_teams.add(opponent.team_name)
            
            # Simulate each matchup
            for team1_name, team2_name in week_matchups:
                team1_stats = team_stats[team1_name]
                team2_stats = team_stats[team2_name]
                
                # Generate random scores
                team1_score = max(0, np.random.normal(team1_stats['avg_score'], team1_stats['score_std']))
                team2_score = max(0, np.random.normal(team2_stats['avg_score'], team2_stats['score_std']))
                
                # Determine winner or tie (tie if within 0.5 points)
                if abs(team1_score - team2_score) < 0.5:
                    sim_records[team1_name]['ties'] += 1
                    sim_records[team2_name]['ties'] += 1
                elif team1_score > team2_score:
                    sim_records[team1_name]['wins'] += 1
                    sim_records[team2_name]['losses'] += 1
                else:
                    sim_records[team2_name]['wins'] += 1
                    sim_records[team1_name]['losses'] += 1
                
                # Update points
                sim_records[team1_name]['points_for'] += team1_score
                sim_records[team2_name]['points_for'] += team2_score
        
        # Determine final REGULAR SEASON standings
        teams_with_records = []
        for team_name, record in sim_records.items():
            # Calculate win percentage (ties count as 0.5 wins)
            total_games = record['wins'] + record['losses'] + record['ties']
            win_pct = (record['wins'] + 0.5 * record['ties']) / total_games if total_games > 0 else 0
            
            teams_with_records.append({
                'team': team_name,
                'wins': record['wins'],
                'losses': record['losses'],
                'ties': record['ties'],
                'points_for': record['points_for'],
                'win_pct': win_pct
            })
        
        # Sort by wins (descending), then by points_for as tiebreaker
        teams_with_records.sort(key=lambda x: (x['wins'] + 0.5 * x['ties'], x['points_for']), reverse=True)
        
        # Record final standings and playoff makes
        for idx, team_data in enumerate(teams_with_records):
            team_name = team_data['team']
            seed = idx + 1
            
            # Store final regular season record
            if team_data['ties'] > 0:
                final_record = f"{team_data['wins']}-{team_data['losses']}-{team_data['ties']}"
            else:
                final_record = f"{team_data['wins']}-{team_data['losses']}"
            final_records[team_name].append(final_record)
            
            # Count seed positions
            seed_counts[team_name][seed] += 1
            
            # Count playoff makes
            if seed <= num_playoff_teams:
                playoff_makes[team_name] += 1

            # Count last place finishes
            if seed == len(teams):
                last_place_finishes[team_name] += 1
    
    return final_records, playoff_makes, last_place_finishes, seed_counts

def create_summary_dataframes(team_stats, final_records, playoff_makes, last_place_finishes, seed_counts, num_playoff_teams, num_simulations, num_teams, reg_season_count):
    """Create summary dataframes with results (including ties)"""
    
    # Playoff chances and expected records
    summary_data = []
    for team_name, stats in team_stats.items():
        # Calculate most common final record
        record_counts = defaultdict(int)
        for record in final_records[team_name]:
            record_counts[record] += 1
        
        if stats['ties'] > 0:
            current_record = f"{stats['wins']}-{stats['losses']}-{stats['ties']}"
        else:
            current_record = f"{stats['wins']}-{stats['losses']}"
        
        most_common_record = max(record_counts.items(), key=lambda x: x[1])[0] if record_counts else current_record
        
        # Calculate average final record
        if final_records[team_name]:
            total_wins = 0
            total_ties = 0
            for record in final_records[team_name]:
                parts = record.split('-')
                total_wins += int(parts[0])
                if len(parts) == 3:  # Has ties
                    total_ties += int(parts[2])
            
            avg_wins = total_wins / len(final_records[team_name])
            avg_ties = total_ties / len(final_records[team_name])
        else:
            avg_wins = stats['wins']
            avg_ties = stats['ties']
        
        avg_losses = reg_season_count - avg_wins - avg_ties
        
        playoff_pct = (playoff_makes[team_name] / num_simulations) * 100
        last_chance_pct = (last_place_finishes[team_name] / num_simulations) * 100
        
        # Calculate win percentage (ties count as 0.5)
        current_games = stats['wins'] + stats['losses'] + stats['ties']
        current_win_pct = (stats['wins'] + 0.5 * stats['ties']) / current_games if current_games > 0 else 0
        
        # Format expected final record
        if avg_ties > 0.05:  # Show ties if average is significant
            expected_record = f"{avg_wins:.1f}-{avg_losses:.1f}-{avg_ties:.1f}"
        else:
            expected_record = f"{avg_wins:.1f}-{avg_losses:.1f}"
        
        summary_data.append({
            'Team': team_name,
            'Current_Record': current_record,
            'Current_Win_Pct': current_win_pct,
            'Avg_Score': stats['avg_score'],
            'Total_Points_For': stats['total_points'],
            'Playoff_Chance_Pct': playoff_pct,
            'Last_Place_Chance_Pct': last_chance_pct,
            'Expected_Final_Record': expected_record,
            'Most_Likely_Record': most_common_record
        })
    
    summary_df = pd.DataFrame(summary_data)
    
    # Seed probability matrix
    seed_data = []
    for team_name in team_stats.keys():
        row = {'Team': team_name}
        
        for seed in range(1, num_teams + 1):
            seed_pct = (seed_counts[team_name][seed] / num_simulations) * 100
            place_suffix = get_ordinal_suffix(seed)
            row[f'{seed}{place_suffix} Place'] = round(seed_pct, 1)
        
        seed_data.append(row)
    
    seed_df = pd.DataFrame(seed_data)
    
    # Add playoff chance column
    # num_playoff_teams = settings.playoff_team_count
    playoff_places = [f'{i}{get_ordinal_suffix(i)} Place' for i in range(1, num_playoff_teams + 1)]
    seed_df['Chance of Making Playoffs'] = seed_df[playoff_places].sum(axis=1).round(1)
    
    return summary_df, seed_df

def get_ordinal_suffix(n):
    """Get ordinal suffix for numbers (1st, 2nd, 3rd, etc.)"""
    if 10 <= n % 100 <= 20:
        suffix = 'th'
    else:
        suffix = {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')
    return suffix

# A week this far back from the current one is treated as decided: its
# Monte Carlo odds-as-of-that-week will never change, so re-running 1000
# simulations for it every pipeline run is pure waste. Kept in step with
# transactions.FRESH_WEEKS so "settled" means the same thing everywhere.
FRESH_WEEKS = 2


def calculate_playoff_chances_by_week(teams, scores_df, reg_season_count, num_playoff_teams, current_week, num_simulations=1000, cached=None):
    """
    Calculate each team's playoff chances week by week from week 1 to current week.

    Args:
        teams: List of team objects from ESPN API
        scores_df: DataFrame of team scores
        reg_season_count: Number of regular season games
        num_playoff_teams: Number of teams that make playoffs
        current_week: Current week number
        num_simulations: Number of Monte Carlo simulations per week
        cached: optional DataFrame (team-name index, 'Week_N' columns) from a
            previous run - usually the 'Playoff Odds By Week' sheet of the
            league's existing workbook. Weeks older than FRESH_WEEKS are reused
            from here instead of re-simulated, since a past week's odds are
            fixed once that week is in the books. Weeks within the fresh
            window, and anything missing from `cached`, are always simulated.

    Returns:
        pd.DataFrame: DataFrame with teams as index and weeks as columns showing playoff %
    """

    # Initialize results dictionary
    weekly_playoff_chances = defaultdict(dict)
    team_names = {team.team_name for team in teams}

    stable_cutoff = max(0, current_week - FRESH_WEEKS)
    reused_weeks = []
    if cached is not None and not cached.empty:
        # Trust a cached week only if it covers exactly today's teams - a
        # mid-season rename would otherwise silently drop or blank a team
        # for every week before the rename, which is worse than just
        # recomputing the handful of weeks affected.
        if set(cached.index) == team_names:
            for week in range(1, stable_cutoff + 1):
                col = f'Week_{week}'
                if col not in cached.columns:
                    continue
                values = cached[col]
                if values.isna().any():
                    continue
                for team_name, pct in values.items():
                    weekly_playoff_chances[team_name][col] = float(pct)
                reused_weeks.append(week)

    # Calculate for each week from 1 to current_week, skipping ones just reused
    weeks_to_simulate = [w for w in range(1, current_week + 1) if w not in reused_weeks]
    if reused_weeks:
        print(f"Reusing playoff odds for weeks {reused_weeks[0]}-{reused_weeks[-1]} "
              f"from the previous run ({len(weeks_to_simulate)} week(s) left to simulate)")
    for week in weeks_to_simulate:
        print(f"Calculating playoff odds for week {week}...")

        # Calculate team stats up to this week
        team_stats = calculate_team_stats_for_week(teams, scores_df, week, reg_season_count)

        # Run simulation from this week forward
        playoff_makes = simulate_from_week(
            teams, team_stats, week, reg_season_count, num_playoff_teams, num_simulations
        )

        # Calculate playoff percentage for each team
        for team_name in team_stats.keys():
            playoff_pct = (playoff_makes[team_name] / num_simulations) * 100
            weekly_playoff_chances[team_name][f'Week_{week}'] = playoff_pct

    # Convert to DataFrame
    playoff_df = pd.DataFrame(weekly_playoff_chances).T

    # Reusing cache + simulating fresh weeks can interleave columns out of
    # order - put them back in Week_1..Week_N order.
    week_cols = [f'Week_{w}' for w in range(1, current_week + 1) if f'Week_{w}' in playoff_df.columns]
    playoff_df = playoff_df[week_cols]

    # Sort by current week's playoff chances
    last_week_col = f'Week_{current_week}'
    playoff_df = playoff_df.sort_values(last_week_col, ascending=False)

    return playoff_df

def calculate_team_stats_for_week(teams, scores_df, through_week, reg_season_count):
    """Calculate team stats through a specific week"""
    team_stats = {}

    # Determine how many regular season games have been completed through this week
    completed_reg_games = min(through_week, reg_season_count)

    # League-wide scoring std, used to stabilize each team's std estimate early in
    # the season when a team only has 1-2 games (too few to estimate volatility from)
    all_scores = scores_df.iloc[:, :completed_reg_games].to_numpy().flatten()
    all_scores = all_scores[all_scores > 0]
    league_std = np.std(all_scores) if len(all_scores) > 1 else 15.0
    MIN_STD = 12.0
    SHRINKAGE_GAMES = 4  # games of history needed before a team's own std dominates its estimate

    for team_idx, team in enumerate(teams):
        # Only use regular season scores through this week
        reg_season_scores = [score for score in scores_df.iloc[team_idx, :completed_reg_games] if score > 0]

        # Calculate regular season record including ties
        reg_season_outcomes = team.outcomes[:completed_reg_games]
        wins = sum(1 for outcome in reg_season_outcomes if outcome == 'W')
        losses = sum(1 for outcome in reg_season_outcomes if outcome == 'L')
        ties = sum(1 for outcome in reg_season_outcomes if outcome == 'T')

        # Scoring statistics
        avg_score = np.mean(reg_season_scores) if reg_season_scores else 100.0
        games_played = len(reg_season_scores)
        raw_std = np.std(reg_season_scores) if games_played > 1 else league_std

        # Blend the team's own std with the league-wide std so a couple of similar
        # scores early in the season don't make a team look unrealistically consistent
        shrink_weight = games_played / (games_played + SHRINKAGE_GAMES)
        blended_std = shrink_weight * raw_std + (1 - shrink_weight) * league_std
        adjusted_std = max(MIN_STD, blended_std)

        team_stats[team.team_name] = {
            'team_obj': team,
            'wins': wins,
            'losses': losses,
            'ties': ties,
            'avg_score': avg_score,
            'score_std': adjusted_std,
            'games_played': games_played,
            'total_points': sum(reg_season_scores)
        }

    return team_stats

def simulate_from_week(teams, team_stats, start_week, reg_season_count, num_playoff_teams, num_simulations):
    """Simulate remaining season from a specific week forward"""
    
    playoff_makes = defaultdict(int)
    remaining_reg_games = max(0, reg_season_count - start_week + 1)
    
    for sim in range(num_simulations):
        # Initialize records
        sim_records = {}
        for team_name, stats in team_stats.items():
            sim_records[team_name] = {
                'wins': stats['wins'], 
                'losses': stats['losses'],
                'ties': stats['ties'],
                'points_for': stats['total_points']
            }
        
        # Simulate remaining regular season games
        for week in range(start_week, min(start_week + remaining_reg_games, reg_season_count + 1)):
            week_matchups = []
            used_teams = set()
            
            # Create matchups for this week
            for team_idx, team in enumerate(teams):
                if team.team_name in used_teams:
                    continue
                    
                if week - 1 < len(team.schedule):
                    opponent = team.schedule[week - 1]
                    if opponent.team_name not in used_teams:
                        week_matchups.append((team.team_name, opponent.team_name))
                        used_teams.add(team.team_name)
                        used_teams.add(opponent.team_name)
            
            # Simulate each matchup
            for team1_name, team2_name in week_matchups:
                team1_stats = team_stats[team1_name]
                team2_stats = team_stats[team2_name]
                
                # Generate random scores
                team1_score = max(0, np.random.normal(team1_stats['avg_score'], team1_stats['score_std']))
                team2_score = max(0, np.random.normal(team2_stats['avg_score'], team2_stats['score_std']))
                
                # Determine winner or tie
                if abs(team1_score - team2_score) < 0.5:
                    sim_records[team1_name]['ties'] += 1
                    sim_records[team2_name]['ties'] += 1
                elif team1_score > team2_score:
                    sim_records[team1_name]['wins'] += 1
                    sim_records[team2_name]['losses'] += 1
                else:
                    sim_records[team2_name]['wins'] += 1
                    sim_records[team1_name]['losses'] += 1
                
                # Update points
                sim_records[team1_name]['points_for'] += team1_score
                sim_records[team2_name]['points_for'] += team2_score
        
        # Determine standings
        teams_with_records = []
        for team_name, record in sim_records.items():
            total_games = record['wins'] + record['losses'] + record['ties']
            win_pct = (record['wins'] + 0.5 * record['ties']) / total_games if total_games > 0 else 0
            
            teams_with_records.append({
                'team': team_name,
                'wins': record['wins'],
                'losses': record['losses'],
                'ties': record['ties'],
                'points_for': record['points_for'],
                'win_pct': win_pct
            })
        
        # Sort by wins + ties, then points
        teams_with_records.sort(key=lambda x: (x['wins'] + 0.5 * x['ties'], x['points_for']), reverse=True)
        
        # Count playoff makes
        for idx, team_data in enumerate(teams_with_records):
            seed = idx + 1
            if seed <= num_playoff_teams:
                playoff_makes[team_data['team']] += 1
    
    return playoff_makes

# Example usage function to integrate with existing code
def add_weekly_analysis_to_main(teams, scores_df, reg_season_count, num_playoff_teams, current_week, cached=None):
    """
    Function to add to your main script to show weekly playoff progression

    `cached`: previous run's weekly playoff-odds DataFrame, if available - see
    `calculate_playoff_chances_by_week` for how it's used to skip re-simulating
    weeks that are already decided.
    """
    print("\n" + "="*80)
    print("PLAYOFF CHANCES BY WEEK")
    print("="*80)
    if current_week > reg_season_count:
        current_week = reg_season_count+1

    # Calculate weekly playoff chances
    weekly_df = calculate_playoff_chances_by_week(
        teams, scores_df, reg_season_count, num_playoff_teams, current_week, num_simulations=1000, cached=cached
    )
    
    # Display results
    print("\nPlayoff Chances (%) by Week:")
    print(weekly_df.round(1).to_string())
    
    # Optional: Show change from previous week
    print("\n" + "="*80)
    print("WEEK-OVER-WEEK CHANGE IN PLAYOFF ODDS")
    print("="*80)
    
    change_df = weekly_df.copy()
    for i in range(2, current_week + 1):
        prev_col = f'Week_{i-1}'
        curr_col = f'Week_{i}'
        change_df[f'Δ_Week_{i}'] = change_df[curr_col] - change_df[prev_col]
    
    # Show only the change columns
    change_cols = [col for col in change_df.columns if col.startswith('Δ_')]
    if change_cols:
        print("\nChange in Playoff Odds by Week (percentage points):")
        print(change_df[change_cols].round(1).to_string())
    
    return weekly_df

def convert_probability_to_odds(probability_pct):
    """
    Convert probability percentage to betting odds formats
    
    Args:
        probability_pct: Probability as percentage (0-100)
    
    Returns:
        dict: Dictionary with American, Decimal, and Fractional odds
    """
    # "0 out of N simulations" isn't truly 0% (or 100%), just below the simulation's
    # resolution, so clamp instead of showing infinite odds for a non-certain outcome
    probability_pct = min(99.9, max(0.1, probability_pct))

    prob = probability_pct / 100.0
    
    # Decimal odds
    decimal_odds = 1 / prob
    
    # American odds
    if prob >= 0.5:
        american_odds = -(prob / (1 - prob)) * 100
        american_str = f"{american_odds:.0f}"
    else:
        american_odds = ((1 - prob) / prob) * 100
        american_str = f"+{american_odds:.0f}"
    
    # Fractional odds (simplified)
    if prob < 0.5:
        numerator = (1 - prob) * 100
        denominator = prob * 100
    else:
        numerator = prob * 100
        denominator = (1 - prob) * 100
    
    # Simplify fraction
    from math import gcd
    g = gcd(int(numerator), int(denominator))
    if prob < 0.5:
        frac_str = f"{int(numerator/g)}/{int(denominator/g)}"
    else:
        frac_str = f"{int(denominator/g)}/{int(numerator/g)}"
    
    return {
        'American': american_str,
        'Decimal': f"{decimal_odds:.2f}",
        'Fractional': frac_str,
        'Implied_Prob': f"{probability_pct:.1f}%"
    }

def create_betting_odds_table(seed_df, team_stats):
    """
    Create a betting odds table from seed probability dataframe
    
    Args:
        seed_df: DataFrame with team seed probabilities and playoff chances
        team_stats: Dictionary of team statistics including records
    
    Returns:
        pd.DataFrame: DataFrame with betting odds in American format
    """
    betting_data = []
    
    for _, row in seed_df.iterrows():
        team = row['Team']
        playoff_prob = row['Chance of Making Playoffs']
        
        # Get team record
        stats = team_stats[team]
        if stats['ties'] > 0:
            record = f"{stats['wins']}-{stats['losses']}-{stats['ties']}"
        else:
            record = f"{stats['wins']}-{stats['losses']}"
        
        # Convert to odds
        odds = convert_probability_to_odds(playoff_prob)
        
        betting_data.append({
            'Team': team,
            'Record': record,
            'Playoff_Probability': f"{playoff_prob:.1f}%",
            'American_Odds': odds['American']
        })
    
    betting_df = pd.DataFrame(betting_data)
    return betting_df

def create_position_betting_odds(seed_df, num_teams, team_stats):
    """
    Create betting odds for finishing in each position
    
    Args:
        seed_df: DataFrame with team seed probabilities
        num_teams: Total number of teams
        team_stats: Dictionary of team statistics including records
    
    Returns:
        dict: Dictionary of DataFrames, one for each position
    """
    from collections import defaultdict
    
    position_odds = defaultdict(list)
    
    for position in range(1, num_teams + 1):
        place_suffix = get_ordinal_suffix(position)
        col_name = f'{position}{place_suffix} Place'
        
        if col_name not in seed_df.columns:
            continue
        
        for _, row in seed_df.iterrows():
            team = row['Team']
            prob = row[col_name]
            odds = convert_probability_to_odds(prob)
            
            # Get team record
            stats = team_stats[team]
            if stats['ties'] > 0:
                record = f"{stats['wins']}-{stats['losses']}-{stats['ties']}"
            else:
                record = f"{stats['wins']}-{stats['losses']}"
            
            position_odds[col_name].append({
                'Team': team,
                'Record': record,
                'Probability': f"{prob:.1f}%",
                'American_Odds': odds['American']
            })
    
    # Convert to DataFrames
    position_dfs = {}
    for position, data in position_odds.items():
        df = pd.DataFrame(data)
        # Sort by probability descending
        df = df.sort_values('Probability', ascending=False).reset_index(drop=True)
        position_dfs[position] = df
    
    return position_dfs

def display_betting_odds(seed_df, num_teams, team_stats):
    """
    Display betting odds in a readable format
    
    Args:
        seed_df: DataFrame with seed probabilities
        num_teams: Total number of teams
        team_stats: Dictionary of team statistics including records
    """
    print("\n" + "="*80)
    print("BETTING ODDS - TO MAKE PLAYOFFS")
    print("="*80)
    
    betting_df = create_betting_odds_table(seed_df, team_stats)
    print(betting_df.to_string(index=False))
    
    print("\n" + "="*80)
    print("BETTING ODDS - TO FINISH 1ST PLACE")
    print("="*80)
    
    position_odds = create_position_betting_odds(seed_df, num_teams, team_stats)
    if '1st Place' in position_odds:
        print(position_odds['1st Place'].to_string(index=False))
    
    # Get last place column name
    last_place_suffix = get_ordinal_suffix(num_teams)
    last_place_col = f'{num_teams}{last_place_suffix} Place'
    
    print("\n" + "="*80)
    print("BETTING ODDS - TO FINISH LAST PLACE")
    print("="*80)
    
    if last_place_col in position_odds:
        print(position_odds[last_place_col].to_string(index=False))
    
    print("\n" + "="*80)
    print("BETTING ODDS EXPLANATION")
    print("="*80)
    print("American Odds: Negative = favorite (bet that amount to win $100)")
    print("               Positive = underdog (win that amount on $100 bet)")
    
    return betting_df, position_odds

def retrieve_odds_dfs(seed_df, num_teams, team_stats):
    """
    Create betting odds dataframes without printing
    
    Args:
        seed_df: DataFrame with seed probabilities
        num_teams: Total number of teams
        team_stats: Dictionary of team statistics including records
    
    Returns:
        tuple: (make_playoff_odds_df, first_place_odds_df, last_place_odds_df)
    """
    # Make Playoff Betting Odds
    make_playoff_odds_df = create_betting_odds_table(seed_df, team_stats)
    # Sort by probability descending
    make_playoff_odds_df['_prob_sort'] = make_playoff_odds_df['Playoff_Probability'].str.rstrip('%').astype(float)
    make_playoff_odds_df = make_playoff_odds_df.sort_values('_prob_sort', ascending=False).drop('_prob_sort', axis=1)
    make_playoff_odds_df = make_playoff_odds_df.set_index('Team')
    
    # Get position odds
    position_odds = create_position_betting_odds(seed_df, num_teams, team_stats)
    
    # First Place Betting Odds
    first_place_odds_df = position_odds.get('1st Place', pd.DataFrame())
    if not first_place_odds_df.empty:
        first_place_odds_df['_prob_sort'] = first_place_odds_df['Probability'].str.rstrip('%').astype(float)
        first_place_odds_df = first_place_odds_df.sort_values('_prob_sort', ascending=False).drop('_prob_sort', axis=1)
        first_place_odds_df = first_place_odds_df.set_index('Team')
    
    # Last Place Betting Odds
    last_place_suffix = get_ordinal_suffix(num_teams)
    last_place_col = f'{num_teams}{last_place_suffix} Place'
    last_place_odds_df = position_odds.get(last_place_col, pd.DataFrame())
    if not last_place_odds_df.empty:
        last_place_odds_df['_prob_sort'] = last_place_odds_df['Probability'].str.rstrip('%').astype(float)
        last_place_odds_df = last_place_odds_df.sort_values('_prob_sort', ascending=False).drop('_prob_sort', axis=1)
        last_place_odds_df = last_place_odds_df.set_index('Team')
    
    return make_playoff_odds_df, first_place_odds_df, last_place_odds_df

def calculate_remaining_schedule_difficulty(team_stats, schedules_df, lpi_df, current_week, reg_season_count):
    """
    Calculate the difficulty of remaining schedule for each team based on opponents' stats.
    
    Args:
        team_stats: Dictionary of team statistics including wins, losses, ties, total_points
        schedules_df: DataFrame with team schedules (team names as index, weeks as columns)
        lpi_df: DataFrame with LPI rankings (columns: Teams, Owners, Louie Power Index (LPI), Record, etc.)
        current_week: Current week number (first unplayed week)
        reg_season_count: Total number of regular season games
    
    Returns:
        pd.DataFrame: DataFrame with remaining schedule difficulty metrics
    """
    
    # Create LPI lookup dictionary
    lpi_dict = dict(zip(lpi_df['Teams'], lpi_df['Louie Power Index (LPI)']))
    
    # Create owner lookup dictionary
    owner_dict = dict(zip(lpi_df['Teams'], lpi_df['Owners']))
    
    schedule_data = []
    
    for team_name, stats in team_stats.items():
        # Calculate team's own stats
        total_games = stats['wins'] + stats['losses'] + stats['ties']
        team_record = f"{stats['wins']}-{stats['losses']}-{stats['ties']}"
        win_pct = (stats['wins'] + 0.5 * stats['ties']) / total_games if total_games > 0 else 0
        avg_points_for = stats['total_points'] / total_games if total_games > 0 else 0
        
        # Get remaining opponents (from current_week to end of regular season)
        remaining_weeks = range(current_week - 1, reg_season_count)  # -1 because schedules are 0-indexed
        
        if team_name in schedules_df.index:
            team_schedule = schedules_df.loc[team_name]
            remaining_opponents = [team_schedule[week] for week in remaining_weeks if week < len(team_schedule)]
        else:
            remaining_opponents = []
        
        # Calculate opponent averages
        if remaining_opponents:
            opp_points_list = []
            opp_win_pct_list = []
            opp_lpi_list = []
            
            for opponent in remaining_opponents:
                if opponent in team_stats:
                    opp_stats = team_stats[opponent]
                    opp_total_games = opp_stats['wins'] + opp_stats['losses'] + opp_stats['ties']
                    
                    # Opponent points for
                    opp_avg_points = opp_stats['total_points'] / opp_total_games if opp_total_games > 0 else 0
                    opp_points_list.append(opp_avg_points)
                    
                    # Opponent win percentage
                    opp_win_pct = (opp_stats['wins'] + 0.5 * opp_stats['ties']) / opp_total_games if opp_total_games > 0 else 0
                    opp_win_pct_list.append(opp_win_pct)
                    
                    # Opponent LPI
                    if opponent in lpi_dict:
                        opp_lpi_list.append(lpi_dict[opponent])
            
            avg_opp_points = np.mean(opp_points_list) if opp_points_list else 0
            avg_opp_win_pct = np.mean(opp_win_pct_list) if opp_win_pct_list else 0
            avg_opp_lpi = np.mean(opp_lpi_list) if opp_lpi_list else 0
        else:
            avg_opp_points = 0
            avg_opp_win_pct = 0
            avg_opp_lpi = 0
        
        # Get owner name
        owner = owner_dict.get(team_name, "Unknown")
        
        schedule_data.append({
            'Team': team_name,
            'Owner': owner,
            'Avg_Points_For': round(avg_points_for, 2),
            'Team_Record': team_record,
            'Avg_Opp_Points_For': round(avg_opp_points, 2),
            'Avg_Opp_Win_Pct': round(avg_opp_win_pct, 3),
            'Avg_Opp_LPI': round(avg_opp_lpi, 1),
            'Games_Remaining': len(remaining_opponents) if remaining_opponents else 0
        })
    
    # Create DataFrame
    schedule_df = pd.DataFrame(schedule_data)
    
    # Sort by average opponent difficulty (combination of metrics)
    # Higher opponent stats = harder schedule, so sort descending
    schedule_df = schedule_df.sort_values('Avg_Opp_LPI', ascending=False).reset_index(drop=True)
    
    return schedule_df

def display_remaining_schedule_difficulty(schedule_df):
    """
    Display the remaining schedule difficulty with formatted output.
    
    Args:
        schedule_df: DataFrame from calculate_remaining_schedule_difficulty
    """
    print("\n" + "="*100)
    print("REMAINING SCHEDULE DIFFICULTY")
    print("="*100)
    print("\nTeam's Own Stats vs. Remaining Opponents' Average Stats")
    print("-"*100)
    
    display_cols = ['Team', 'Owner', 'Avg_Points_For', 'Win_Pct', 
                    'Avg_Opp_Points_For', 'Avg_Opp_Win_Pct', 'Avg_Opp_LPI', 'Games_Remaining']
    
    print(schedule_df[display_cols].to_string(index=False))
    
# Example usage function
def analyze_remaining_schedule(team_stats, schedules_df, lpi_df, current_week, reg_season_count):
    """
    Convenience function to calculate and display remaining schedule difficulty.
    
    Args:
        team_stats: Dictionary of team statistics
        schedules_df: DataFrame with team schedules
        lpi_df: DataFrame with LPI rankings
        current_week: Current week number
        reg_season_count: Total regular season games
    
    Returns:
        pd.DataFrame: Schedule difficulty DataFrame
    """
    schedule_df = calculate_remaining_schedule_difficulty(
        team_stats, schedules_df, lpi_df, current_week, reg_season_count
    )
    
    display_remaining_schedule_difficulty(schedule_df)
    
    return schedule_df

def get_round_name(num_teams_remaining):
    """Name a playoff round by how many teams are in it, e.g. 7 -> "Quarter
    Final". Same convention as the real "Playoff Results" sheet (see the
    per-league loop in pipeline/ESPNWeeklyUpdateList.py) so the two sheets use
    matching round names.
    """
    if num_teams_remaining >= 5:
        return "Quarter Final"
    elif num_teams_remaining >= 3:
        return "Semi Final"
    elif num_teams_remaining == 2:
        return "Championship"
    else:
        return "Champion"


def build_bracket_slots(num_playoff_teams):
    """Standard fixed single-elimination seeding order, e.g. [1, 8, 4, 5, 2, 7,
    3, 6] for 8 teams - adjacent pairs are round-1 matchups, and winners of
    adjacent pairs always meet in the next round (same bracket-tree structure
    as an NCAA-style bracket). Byes go to the top seeds when num_playoff_teams
    isn't a power of 2 (returned as None in that slot).

    Verified against three real Pennoni Younglings brackets (2023-2025,
    data/leagues/*.xlsx "Playoff Results" sheet): round 1 is 2v7/3v6/4v5 with
    a bye to the 1-seed, round 2 is (1-seed or its bye-winner) vs the 4v5
    winner, and the 2v7 winner vs the 3v6 winner - exactly what this
    recursive construction produces for 7 teams.
    """
    bracket_size = 1
    while bracket_size < num_playoff_teams:
        bracket_size *= 2

    order = [1]
    size = 1
    while size < bracket_size:
        size *= 2
        order = [seed for s in order for seed in (s, size + 1 - s)]

    return [seed if seed <= num_playoff_teams else None for seed in order]


def simulate_playoff_bracket(teams, team_stats, playoff_team_names, scores_df,
                              reg_season_count, playoff_matchup_period_length=1,
                              num_simulations=1000):
    """Monte Carlo simulation of the fixed playoff bracket (see
    build_bracket_slots), not the regular season.

    A round whose NFL week(s) have already been played uses the real result
    (the same winner in every simulation - there's nothing left to simulate);
    a future round is simulated from each team's avg_score/score_std, the same
    model simulate_from_week uses for the regular season. ESPN's own API has
    no data for a round until the previous one finishes (it only materializes
    a round's matchups once the prior round's results are in), so the bracket
    has to be built here rather than read from ESPN.

    Args:
        teams: list of ESPN Team objects (for .scores)
        team_stats: dict from calculate_team_stats_for_week (avg_score, score_std)
        playoff_team_names: team names in seed order, seed 1 first
        scores_df: DataFrame of every team's scores (0-indexed weeks as columns)
        reg_season_count: number of regular-season weeks
        playoff_matchup_period_length: NFL weeks per playoff round (usually 1)
        num_simulations: number of Monte Carlo simulations

    Returns:
        (advance_counts, championship_counts, round_names, total_rounds)
        advance_counts[team_name][round_num] = sims where that team was still
        alive entering that round (1-indexed); championship_counts[team_name]
        = sims where that team won it all; round_names[round_num] = display
        name for that round.
    """
    num_playoff_teams = len(playoff_team_names)
    team_by_name = {t.team_name: t for t in teams}
    slots = build_bracket_slots(num_playoff_teams)
    bracket_size = len(slots)
    total_rounds = bracket_size.bit_length() - 1  # log2(bracket_size)

    # Round names: round 1 uses the real (non-bye-padded) team count, every
    # later round is a power of 2 (byes only ever exist in round 1).
    round_names = {1: get_round_name(num_playoff_teams)}
    for r in range(2, total_rounds + 1):
        round_names[r] = get_round_name(bracket_size // (2 ** (r - 1)))

    completed_weeks = week_utils.completed_weeks(scores_df)

    advance_counts = {name: [0] * (total_rounds + 1) for name in playoff_team_names}
    championship_counts = {name: 0 for name in playoff_team_names}

    for _ in range(num_simulations):
        current = [playoff_team_names[s - 1] if s is not None else None for s in slots]
        for round_num in range(1, total_rounds + 1):
            for name in current:
                if name is not None:
                    advance_counts[name][round_num] += 1

            week_start = reg_season_count + (round_num - 1) * playoff_matchup_period_length
            week_end = week_start + playoff_matchup_period_length - 1  # 0-indexed, inclusive
            round_played = completed_weeks >= week_end + 1

            next_round = []
            for i in range(0, len(current), 2):
                team_a, team_b = current[i], current[i + 1]
                if team_a is None:
                    next_round.append(team_b)
                    continue
                if team_b is None:
                    next_round.append(team_a)
                    continue

                if round_played:
                    team_a_obj, team_b_obj = team_by_name[team_a], team_by_name[team_b]
                    score_a = sum(team_a_obj.scores[week_start:week_end + 1])
                    score_b = sum(team_b_obj.scores[week_start:week_end + 1])
                else:
                    stats_a, stats_b = team_stats[team_a], team_stats[team_b]
                    score_a = sum(max(0, np.random.normal(stats_a['avg_score'], stats_a['score_std']))
                                  for _ in range(playoff_matchup_period_length))
                    score_b = sum(max(0, np.random.normal(stats_b['avg_score'], stats_b['score_std']))
                                  for _ in range(playoff_matchup_period_length))

                # Real ties are vanishingly rare; fall back to the better
                # seed, same as ESPN's own playoff seed tie-rule.
                if score_a == score_b:
                    winner = team_a if playoff_team_names.index(team_a) < playoff_team_names.index(team_b) else team_b
                else:
                    winner = team_a if score_a > score_b else team_b
                next_round.append(winner)

            current = next_round

        championship_counts[current[0]] += 1

    return advance_counts, championship_counts, round_names, total_rounds


def create_playoff_bracket_summary(playoff_team_names, advance_counts, championship_counts,
                                    round_names, total_rounds, num_simulations):
    """One row per playoff team: % chance of reaching each round beyond the
    first (every playoff team is in round 1 by definition) plus the overall
    championship probability, sorted by that probability descending.
    """
    rows = []
    for name in playoff_team_names:
        row = {'Team': name}
        for round_num in range(2, total_rounds + 1):
            pct = (advance_counts[name][round_num] / num_simulations) * 100
            row[f'Reached {round_names[round_num]}'] = round(pct, 1)
        championship_pct = (championship_counts[name] / num_simulations) * 100
        row['Championship_Probability'] = round(championship_pct, 1)
        row['Championship_Odds'] = convert_probability_to_odds(championship_pct)['American']
        rows.append(row)

    summary_df = pd.DataFrame(rows)
    summary_df = summary_df.sort_values('Championship_Probability', ascending=False).reset_index(drop=True)
    return summary_df

# Global variables for settings
reg_season_count = 17  # Default, will be updated from API
num_playoff_teams = 6  # Default, will be updated from API

def run_simulation_with_data(teams, scores_df, reg_season_count, num_playoff_teams, current_week=None, num_simulations=1000):
    """
    Run simulation with pre-loaded data (for importing into other scripts)
    
    Args:
        teams: List of team objects from ESPN API
        scores_df: DataFrame of team scores
        reg_season_count: Number of regular season games
        num_playoff_teams: Number of teams that make playoffs
        current_week: Current week (will calculate if None)
        num_simulations: Number of Monte Carlo simulations
    
    Returns:
        tuple: (summary_df, seed_df)
    """
    
    # Calculate current week if not provided
    if current_week is None:
        current_week = scores_df.apply(lambda row: row[row != 0.0].last_valid_index(), axis=1).max() + 1
    
    # Calculate team statistics
    team_stats = calculate_team_stats(teams, scores_df, current_week, reg_season_count)
    
    # Run Monte Carlo simulation
    final_records, playoff_makes, last_place_finishes, seed_counts = simulate_remaining_season(
        teams, team_stats, current_week, reg_season_count, num_playoff_teams, num_simulations
    )
    
    # Create summary dataframes
    summary_df, seed_df = create_summary_dataframes(
        team_stats, final_records, playoff_makes, last_place_finishes, seed_counts, num_playoff_teams, num_simulations, len(teams), reg_season_count
    )
    
    # Sort results
    summary_df = summary_df.sort_values('Playoff_Chance_Pct', ascending=False).reset_index(drop=True)
    seed_df = seed_df.sort_values('Chance of Making Playoffs', ascending=False).reset_index(drop=True)
    # print(summary_df)
    
    return summary_df, seed_df