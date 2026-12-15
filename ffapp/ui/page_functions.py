import os as _os, sys as _sys
_d = _os.path.dirname(_os.path.abspath(__file__))
while _d != _os.path.dirname(_d) and not _os.path.exists(_os.path.join(_d, 'paths.py')):
    _d = _os.path.dirname(_d)
_sys.path.insert(0, _d)
import pandas as pd
import streamlit as st
from ffapp.ui.calcPercent import percent
from ffapp.ui.playoffNum import playoff_num
from ffapp.ui.lifetime_record_owner import lifetime_record_owner
from streamlit_echarts5 import st_echarts
from pyecharts.charts import Line
from pyecharts import options as opts
from espn_api.football import League
from ffapp.metrics.monte_carlo_odds import add_weekly_analysis_to_main
from ffapp.metrics.owner_overrides import resolve_owner
from ffapp.ui import draft_board_view as draft_view
from ffapp.ui.data_loader import load_sheet, load_csv, load_owner_df, get_league, sheet_names
from ffapp.ui.tables import apply_display_defaults, table_height
from ffapp.utils.record_display import clean_record_column, clean_all_record_columns

# pandas renders styled floats at 6 decimals by default (1954.300000); one
# decimal suits points, percentages and LPI. Explicit .format() calls still win.
apply_display_defaults()
import os

def owner_df_creation(league):
    """
    Creates a DataFrame mapping owner IDs to Display Names and Team Names for a given league.

    Parameters:
    - league (League): The league object.

    Returns:
    - pd.DataFrame: A DataFrame with columns 'Display Name', 'ID', and 'Team Name'.
    """
    # Co-owned teams resolve to their canonical owner (see owner_overrides.py)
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

def display_playoff_results(file):
    try:
        df = load_sheet(file, "Playoff Results")
        st.header('Playoff Results')
        st.write("Every postseason matchup for this season. The winner of each game is shown in gold.")

        # Increment index to start at 1
        df.index += 1

        # Round the specified columns to the 100th
        columns_to_round = ["Score 1", "Total Points 1", "Score 2", "Total Points 2"]
        df[columns_to_round] = df[columns_to_round].round(2).astype(str)

        def style_gold_and_bold(df):
            """
            Styles the last row bright gold, the 2nd and 3rd to last rows muted gold,
            and bolds the winning team's columns.
            """
            def highlight_rows(row):
                # Index of the row in the DataFrame
                row_idx = row.name
                
                # Last row: bright gold
                if row_idx == len(df):
                    return ['background-color: #FFD700'] * len(row)
                # Second and third to last rows: muted gold
                elif row_idx == len(df) - 1 or row_idx == len(df) - 2:
                    return ['background-color: #ffe064'] * len(row)
                # Default: no styling
                return [''] * len(row)

            def bold_winner(row):
                # Determine the winner columns
                winner = row["Winner"]
                if winner == row["Team 1"]:
                    return ['font-weight: bold' if col.endswith("1") else '' for col in df.columns]
                elif winner == row["Team 2"]:
                    return ['font-weight: bold' if col.endswith("2") else '' for col in df.columns]
                return [''] * len(row)

            # Combine the row and column styles
            styled = df.style.apply(highlight_rows, axis=1).apply(bold_winner, axis=1)
            return styled

        # Apply the styling function
        styled_df = style_gold_and_bold(df)

        # Display the styled DataFrame
        st.dataframe(styled_df)
    except:
        print("No Playoffs Yet")

def display_schedule_comparison(file):
    st.header('Schedule Comparison')
    st.write("Read across your row to see what your record would be with each other team's schedule. "
             "Read down your column to see what every other team's record would be with your schedule.")

    df = load_sheet(file, "Schedule Grid")
    df.rename(columns={'Unnamed: 0': 'Teams'}, inplace=True)

    # Format record columns (Schedule Grid contains team records)
    from ffapp.utils.format_record import format_record
    for col in df.columns:
        if col != 'Teams':
            df[col] = df[col].apply(format_record)

    df = df.set_index("Teams")
    pd.options.mode.chained_assignment = None
    names = []
    for col in df.columns:
        if col != "Teams":
            names.append(col)
    
    percentList = percent(file)
    count = percentList[0]
    top25 = percentList[1]
    bot25 = percentList[2]
    top10 = percentList[3]
    bot10 = percentList[4]

    height = table_height(len(names))
    
    # Check number of games played from the first value in df
    first_record = df.iloc[0, 0]  # e.g., "0-1-0"
    games_played = sum(int(x) for x in first_record.split('-'))
    
    if games_played < 4:
        st.dataframe(df, height=height, use_container_width=True)
        return
    # df2 = df.style.apply(lambda x: ["background-color: white" if (int(x.split(" ")[0].split('-')[0]) >= top25 and int(x.split(" ")[0].split('-')[0]) < top10) else "" for x in x], axis=1, subset=names).apply(lambda x: ["background-color: gold" if (int(x.split(" ")[0].split('-')[0]) >= top10 and int(x.split(" ")[0].split('-')[0]) < count) else "" for x in x], axis=1, subset=names).apply(lambda x: ["background-color: goldenrod" if (int(x.split(" ")[0].split('-')[0]) == count) else "" for x in x], axis=1, subset=names).apply(lambda x: ["background-color: tomato; color: white" if (int(x.split(" ")[0].split('-')[0]) <= bot25 and int(x.split(" ")[0].split('-')[0]) > bot10) else "" for x in x], axis=1, subset=names).apply(lambda x: ["background-color: red; color: white" if (int(x.split(" ")[0].split('-')[0]) <= bot10 and int(x.split(" ")[0].split('-')[0]) > 0) else "" for x in x], axis=1, subset=names).apply(lambda x: ["background-color: maroon; color: white" if (int(x.split(" ")[0].split('-')[0]) == 0) else "" for x in x], axis=1, subset=names)
    # df2 = df.style.apply(lambda x: ["background-color: khaki" 
    #                         if (int(i.split(" ")[0]) >= top25 and int(i.split(" ")[0]) < top10) 
    #                         else "" for i in x], axis = 1, subset=names).apply(lambda x: ["background-color: gold" if (int(i.split(" ")[0]) >= top10 and int(i.split(" ")[0]) < count) 
    #                         else "" for i in x], axis = 1, subset=names).apply(lambda x: ["background-color: goldenrod" if (int(i.split(" ")[0]) == count) 
    #                         else "" for i in x], axis = 1, subset=names).apply(lambda x: ["background-color: tomato; color: white" if (int(i.split(" ")[0]) <= bot25 and int(i.split(" ")[0]) > bot10) 
    #                         else "" for i in x], axis = 1, subset=names).apply(lambda x: ["background-color: red; color: white" if (int(i.split(" ")[0]) <= bot10 and int(i.split(" ")[0]) > 0) 
    #                         else "" for i in x], axis = 1, subset=names).apply(lambda x: ["background-color: maroon; color: white" if (int(i.split(" ")[0]) == 0) 
    #                         else "" for i in x], axis = 1, subset=names)
        # df2 = df.style.apply(lambda x: ["background-color: khaki" 
    #                         if (int(i.split(" ")[0]) >= top25 and int(i.split(" ")[0]) < top10) 
    #                         else "" for i in x], axis = 1, subset=names).apply(lambda x: ["background-color: gold" if (int(i.split(" ")[0]) >= top10 and int(i.split(" ")[0]) < count) 
    #                         else "" for i in x], axis = 1, subset=names).apply(lambda x: ["background-color: goldenrod" if (int(i.split(" ")[0]) == count) 
    #                         else "" for i in x], axis = 1, subset=names).apply(lambda x: ["background-color: tomato; color: white" if (int(i.split(" ")[0]) <= bot25 and int(i.split(" ")[0]) > bot10) 
    #                         else "" for i in x], axis = 1, subset=names).apply(lambda x: ["background-color: red; color: white" if (int(i.split(" ")[0]) <= bot10 and int(i.split(" ")[0]) > 0) 
    #                         else "" for i in x], axis = 1, subset=names).apply(lambda x: ["background-color: maroon; color: white" if (int(i.split(" ")[0]) == 0) 
    #                         else "" for i in x], axis = 1, subset=names)

    df2 = df.style.apply(lambda x: ["background-color: khaki" 
                            if (int(x.split(" ")[0].split('-')[0]) >= top25 and int(x.split(" ")[0].split('-')[0]) < top10) 
                            else "" for x in x], axis = 1, subset=names).apply(lambda x: ["background-color: gold" if (int(x.split(" ")[0].split('-')[0]) >= top10 and int(x.split(" ")[0].split('-')[0]) < count) 
                            else "" for x in x], axis = 1, subset=names).apply(lambda x: ["background-color: yellow" if (int(x.split(" ")[0].split('-')[0]) == count) 
                            else "" for x in x], axis = 1, subset=names).apply(lambda x: ["background-color: tomato; color: white" if (int(x.split(" ")[0].split('-')[0]) <= bot25 and int(x.split(" ")[0].split('-')[0]) > bot10) 
                            else "" for x in x], axis = 1, subset=names).apply(lambda x: ["background-color: tomato; color: white" if (int(x.split(" ")[0].split('-')[0]) <= bot10 and int(x.split(" ")[0].split('-')[0]) > 0) 
                            else "" for x in x], axis = 1, subset=names).apply(lambda x: ["background-color: red; color: white" if (int(x.split(" ")[0].split('-')[0]) == 0) 
                            else "" for x in x], axis = 1, subset=names)
    st.dataframe(df2, height=height, use_container_width=True)

def display_strength_of_schedule(file):
    """
    Reads the 'Wins Against Schedule' sheet from the given Excel file
    and displays it with a gradient background in Streamlit.

    Parameters:
    - file (str): Path to the Excel file.
    """
    st.header('Strength of Schedule')
    st.write("This ranks each team's schedule from hardest to easiest based on the average number of wins all other teams would have against that schedule. The Avg Wins Against Schedule column shows the hypothetical average record every team would have with that schedule over the season. Lower averages indicate a tougher slate of opponents.")
    
    # Read the Excel sheet
    df = load_sheet(file, "Wins Against Schedule")
    
    # Process the DataFrame
    df = df.iloc[:, 1:]
    df.index += 1
    df['Wins Against Schedule'] = (df['Wins Against Schedule']
                                        .round(2))
    
    # Apply gradient styling
    df_styled = df.style.background_gradient(subset=['Wins Against Schedule'])
    df_names = load_sheet(file, "Schedule Grid")
    # Display the styled DataFrame
    df_names.rename(columns={'Unnamed: 0': 'Teams'}, inplace=True)
    df_names = df_names.set_index("Teams")
    pd.options.mode.chained_assignment = None
    names = []
    for col in df_names.columns:
        if col != "Teams":
            names.append(col)
    height = table_height(len(names))
        
    # Display the styled DataFrame
    st.dataframe(df_styled, height=height)

def display_expected_wins(file):
    """
    Reads the 'Expected Wins' sheet from the given Excel file
    and displays it with a gradient background in Streamlit.

    Parameters:
    - file (str): Path to the Excel file.
    """
    st.header('Expected Wins')
    st.write('The Expected Wins column shows how many wins each fantasy football team could expect with an average schedule.')
    st.write('Teams with a higher Expected Win value than their actual wins have overcome tough schedules. Teams with lower Expected Wins have benefitted from weaker schedules.')
    # Read the Excel sheet
    df = load_sheet(file, "Expected Wins")
    
    # Process the DataFrame
    df = df.iloc[: , 1:]
    df.index += 1

    df['Expected Wins'] = (df['Expected Wins']
                                          .round(2))
    # Apply gradient styling
    df3 = df.style.background_gradient(subset=['Expected Wins'])
    
    df_names = load_sheet(file, "Schedule Grid")
    # Display the styled DataFrame
    df_names.rename(columns={'Unnamed: 0': 'Teams'}, inplace=True)
    df_names = df_names.set_index("Teams")
    pd.options.mode.chained_assignment = None
    names = []
    for col in df_names.columns:
        if col != "Teams":
            names.append(col)
    height = table_height(len(names))
    # Display the styled DataFrame
    st.dataframe(df3, height=height)

def display_playoff_odds(file, league_id, espn_s2, swid, year):
    """
    Displays the Playoff Odds table with formatting in Streamlit.

    Parameters:
    - file (str): Path to the Excel file.
    """
    if "Playoff Odds" not in sheet_names(file):
        st.header('Playoff Odds')
        st.info("Regular season is over - see Playoff Bracket Simulation below.")
        return

    st.header('Playoff Odds')
    st.write("This chart shows what each team's odds are of getting each place in the league based on the history of each team's scores this year. It does not take projections or byes into account. It uses the team's scoring data to run 10,000 monte carlo simulations of each matchup given a team's average score and standard deviation.")

    # Read the Playoff Odds sheet
    df = load_sheet(file, "Playoff Odds")
    df = df.set_index("Team")
    
    # Function to format and round the values
    def format_and_round(cell):
        if isinstance(cell, (int, float)):
            return f"{cell:.2f}"
        return cell

    # Apply the formatting function to the entire DataFrame
    formatted_df = df.applymap(format_and_round)
    
    # Get the number of playoff positions
    playoff_number = playoff_num(league_id, espn_s2, swid, year)
    slice_ = df.columns[:playoff_number]
    
    # Style the DataFrame
    styled_df = formatted_df.style.set_properties(**{'background-color': 'lightgray'}, subset=slice_)
    
    df_names = load_sheet(file, "Schedule Grid")
    # Display the styled DataFrame
    df_names.rename(columns={'Unnamed: 0': 'Teams'}, inplace=True)
    df_names = df_names.set_index("Teams")
    pd.options.mode.chained_assignment = None
    names = []
    for col in df_names.columns:
        if col != "Teams":
            names.append(col)
    height = table_height(len(names))
    # Display the styled DataFrame
    st.dataframe(styled_df, height=height)

    try:
        # Read the Playoff Odds sheet
        df = load_sheet(file, "Record Odds")
        columns_to_drop = ['Current_Win_Pct', 'Avg_Score', 'Total_Points_For', 'Expected_Final_Record']
        df = df.drop(columns=columns_to_drop)
        df.columns = [col.replace('_', ' ') for col in df.columns]
        df = clean_all_record_columns(df)
        df = df.set_index("Team")
        st.header('Record Predictions')
        st.write("This table shows what each team's predicted final record is based on the history of each team's scores this year. It does not take projections or byes into account. It uses the team's scoring data to run 10,000 monte carlo simulations of each matchup given a team's average score and standard deviation.")

        st.dataframe(df, height=height, width=700)
    except:
        print("No Record Predictions Yet")

def display_playoff_bracket_simulation(file):
    """
    Displays the simulated playoff bracket (round-by-round advancement odds
    and championship probability) once the regular season is over and the
    bracket is set. No-op if the league is still mid-regular-season (the
    'Playoff Bracket Odds' sheet only exists once pipeline/ESPNWeeklyUpdateList.py
    has switched that league over - see ffapp/metrics/monte_carlo_odds.py's
    simulate_playoff_bracket).

    Parameters:
    - file (str): Path to the Excel file.
    """
    if "Playoff Bracket Odds" not in sheet_names(file):
        return

    st.header('Playoff Bracket Simulation')
    st.write("Odds of each team reaching, and winning, each playoff round - 1,000 Monte Carlo "
             "simulations of the actual bracket (not the regular season), using each team's "
             "scoring history. A round that's already been played shows its real outcome "
             "(100%/0%); future rounds are simulated.")

    df = load_sheet(file, "Playoff Bracket Odds")
    df = df.set_index("Team")

    reach_cols = [col for col in df.columns if col.startswith("Reached ")]
    styled_df = df.style.background_gradient(
        cmap="RdYlGn", vmin=0, vmax=100, subset=reach_cols + ["Championship_Probability"]
    ).format("{:.1f}", subset=reach_cols + ["Championship_Probability"])

    st.dataframe(styled_df, height=table_height(len(df)))

def display_playoff_odds_by_week(file):
    """
    Displays the Playoff Odds table with formatting in Streamlit.

    Parameters:
    - file (str): Path to the Excel file.
    """
    if "Playoff Odds By Week" not in sheet_names(file):
        return

    st.header('Playoff Odds By Week')
    st.write("How each team's playoff odds have moved week to week, so you can see whose season is "
             "trending up or down. Each week's number is what the simulations gave that team using "
             "only the games played up to that point.")

    # Read the Playoff Odds sheet
    df = load_sheet(file, "Playoff Odds By Week")
    
    df.rename(columns={'Unnamed: 0': 'Teams'}, inplace=True)
    df.columns = df.columns.str.replace("_", " ")
    df = df.set_index("Teams")
    
    # Function to format and round the values
    def format_and_round(cell):
        if isinstance(cell, (int, float)):
            return f"{cell:.2f}"
        return cell

    # Apply the formatting function to the entire DataFrame
    formatted_df = df.applymap(format_and_round)
    
    df_names = load_sheet(file, "Schedule Grid")
    # Display the styled DataFrame
    df_names.rename(columns={'Unnamed: 0': 'Teams'}, inplace=True)
    df_names = df_names.set_index("Teams")
    pd.options.mode.chained_assignment = None
    names = []
    for col in df_names.columns:
        if col != "Teams":
            names.append(col)
    height = table_height(len(names) + 1)


    # Identify week columns
    week_columns = [col for col in df.columns if col.startswith("Week")]

    # Apply a blue gradient (0 = white, 100 = dark blue)
    df_styled = df.style.background_gradient(
        cmap="Blues",
        vmin=0,
        vmax=100,
        subset=week_columns
    ).format("{:.1f}", subset=week_columns)

    # Show in Streamlit (✅ works without converting to HTML)
    st.dataframe(df_styled, use_container_width=True, height=height)
    
    # Display the styled DataFrame
    # st.dataframe(formatted_df, height=height)

def display_remaining_schedule_difficulty(file):
    if "Remaining Schedule Difficulty" not in sheet_names(file):
        return

    st.header('Remaining Schedule Difficulty')
    st.write("This table shows the average Louie Power Index (LPI) of each team's remaining opponents for the rest of the season. A higher average LPI indicates a tougher remaining schedule, while a lower average LPI suggests an easier path ahead.")

    # Read the Excel sheet
    df = load_sheet(file, "Remaining Schedule Difficulty")

    # Process the DataFrame
    df = df.iloc[:, 1:]
    df.index += 1

    # Remove Owners column for Ketkar Fantasy Football league
    if "Ketkar Fantasy Football" in file and "Owner" in df.columns:
        df = df.drop(columns=["Owner"])

    # Format specific columns
    columns_to_format = ['Avg_Points_For', 'Avg_Opp_Points_For', 'Avg_Opp_LPI']
    df[columns_to_format] = df[columns_to_format].applymap(lambda x: f"{x:.1f}")  # Format to 1 decimal place
    # df = df.drop('Win_Pct', axis=1)
    # df['Win_Pct'] = df['Win_Pct'].apply(lambda x: f"{x:.3f}")  # Format to 3 decimal places
    df['Avg_Opp_Win_Pct'] = df['Avg_Opp_Win_Pct'].apply(lambda x: f"{x:.3f}")  # Format to 3 decimal places

    # df['Avg LPI of Remaining Opponents'] = (df['Avg LPI of Remaining Opponents']
    #                                       .round(2))
    df.columns = df.columns.str.replace('_', ' ')
    # # Apply gradient styling
    df_styled = df.style.background_gradient(subset=['Avg Opp Points For'])

    df_names = load_sheet(file, "Schedule Grid")
    # Display the styled DataFrame
    df_names.rename(columns={'Unnamed: 0': 'Teams'}, inplace=True)
    df_names = df_names.set_index("Teams")
    pd.options.mode.chained_assignment = None
    names = []
    for col in df_names.columns:
        if col != "Teams":
            names.append(col)
    height = table_height(len(names))
    # Display the styled DataFrame
    st.dataframe(df_styled, height=height)

def display_betting_odds(file):
    if not os.path.exists(file):
        st.info("⚠️ Betting odds not yet available for this league. Run `pipeline/create_betting_odds.py` to generate them.")
        return

    st.header('Betting Odds')
    st.write(
        "This section shows American betting odds for various playoff scenarios. "
        "Odds are calculated from 1,000 Monte Carlo simulations based on each team's "
        "scoring history (average score and standard deviation). "
        "Negative odds indicate favorites (bet that amount to win 100), "
        "while positive odds indicate underdogs (win that amount on 100 bet)."
    )
    try:
        df_names = load_sheet(file, "Make Playoff Odds")
    except Exception as e:
        st.warning(f"Could not load betting odds: {e}")
        return
    # Display the styled DataFrame
    df_names = df_names.set_index("Team")
    height = table_height(len(df_names))

    # print(height)

    # Create 3 equal-width columns
    col1, col2, col3 = st.columns(3)

    # -----------------------------------------------------------
    # 1) MAKE PLAYOFF ODDS
    # -----------------------------------------------------------
    with col1:
        st.subheader("Make Playoffs")
        df = load_sheet(file, "Make Playoff Odds")

        if 'Team' in df.columns:
            df = df.set_index('Team')

        # Format display
        df_display = df.copy()
        df_display.columns = df_display.columns.str.replace('_', ' ')

        prob_col = "Playoff_Probability"
        prob_col_display = prob_col.replace('_', ' ')

        if prob_col in df.columns:
            df_display['_numeric'] = df[prob_col].str.rstrip('%').astype(float)

            styled = (
                df_display.style.background_gradient(
                    cmap="RdYlGn",
                    subset=[prob_col_display],
                    gmap=df_display['_numeric']
                )
            )
        else:
            styled = df_display.style

        st.dataframe(styled, height=height, column_config={"_numeric": None})


    # -----------------------------------------------------------
    # 2) FIRST PLACE ODDS
    # -----------------------------------------------------------
    with col2:
        st.subheader("First Place")
        df = load_sheet(file, "First Place Odds")

        if 'Team' in df.columns:
            df = df.set_index('Team')

        df_display = df.copy()
        df_display.columns = df_display.columns.str.replace('_', ' ')

        prob_col = "Probability"

        if prob_col in df_display.columns:
            df_display["_numeric"] = df_display[prob_col].str.rstrip('%').astype(float)

            styled = (
                df_display.style.background_gradient(
                    cmap="RdYlGn",
                    subset=[prob_col],
                    gmap=df_display["_numeric"]
                )
            )
        else:
            styled = df_display.style

        st.dataframe(styled, height=height, column_config={"_numeric": None})


    # -----------------------------------------------------------
    # 3) LAST PLACE ODDS
    # -----------------------------------------------------------
    with col3:
        st.subheader("Last Place")
        df = load_sheet(file, "Last Place Odds")

        if 'Team' in df.columns:
            df = df.set_index('Team')

        df_display = df.copy()
        df_display.columns = df_display.columns.str.replace('_', ' ')

        prob_col = "Probability"

        if prob_col in df_display.columns:
            df_display["_numeric"] = df_display[prob_col].str.rstrip('%').astype(float)

            # styled = (
            #     df_display.style.background_gradient(
            #         cmap="RdYlGn_r",
            #         subset=[prob_col],
            #         gmap=df_display["_numeric"]
            #     )
            # )
            styled = df_display.style.background_gradient(
                cmap="RdYlGn_r",
                # subset=[prob_col + '_numeric'],
                subset=[prob_col],
                gmap=df_display['_numeric'],  # <-- KEY FIX
                vmin=0,
                vmax=100
            )
        else:
            styled = df_display.style

        st.dataframe(styled, height=height, column_config={"_numeric": None})

    # Bottom note
    st.divider()
    st.caption(
        "**Note:** Probabilities are shown as percentages with color gradients. "
        "Green indicates favorable odds, red indicates unfavorable odds for last place."
    )

def display_betting_odds_full_width(file):
    """
    Alternative version: Displays betting odds tables stacked vertically for better readability.

    Parameters:
    - file (str): Path to the Excel file containing betting odds sheets.
    """
    if not os.path.exists(file):
        st.info("⚠️ Betting odds not yet available for this league. Run `pipeline/create_betting_odds.py` to generate them.")
        return

    st.header('Betting Odds')
    st.write(
        "This section shows American betting odds for various playoff scenarios. "
        "Odds are calculated from 1,000 Monte Carlo simulations based on each team's "
        "scoring history (average score and standard deviation). "
        "Negative odds indicate favorites (bet that amount to win 100), "
        "while positive odds indicate underdogs (win that amount on 100 bet)."
    )

    try:
        # --- MAKE PLAYOFF ODDS ---
        st.subheader('Make Playoff Odds')
        df_playoff = load_sheet(file, "Make Playoff Odds")
    except Exception as e:
        st.warning(f"Could not load betting odds: {e}")
        return

    # Set Team index
    if 'Team' in df_playoff.columns:
        df_playoff = df_playoff.set_index('Team')

    # Copy BEFORE styling for display formatting (underscore removal)
    df_playoff_display = df_playoff.copy()
    df_playoff_display.columns = df_playoff_display.columns.str.replace('_', ' ')

    prob_col = 'Playoff_Probability'   # original column name
    prob_col_display = prob_col.replace('_', ' ')  # display name

    if prob_col in df_playoff.columns:
        
        # Create numeric helper but DO NOT show it
        df_playoff_display['_numeric'] = df_playoff[prob_col].str.rstrip('%').astype(float)

        # Apply gradient to the DISPLAY name column, but using _numeric for values
        df_playoff_styled = (
            df_playoff_display
            .style
            .background_gradient(
                cmap="RdYlGn",
                subset=[prob_col_display],
                gmap=df_playoff_display['_numeric']  # <-- KEY FIX
            )
            .hide(axis="columns", subset=['_numeric'])
        )

    else:
        df_playoff_styled = df_playoff_display.style

    st.dataframe(df_playoff_styled, width=650, column_config={'_numeric': None})
    
    st.divider()
    
    # --- FIRST PLACE ODDS ---
    st.subheader('First Place Odds')
    df_first = load_sheet(file, "First Place Odds")
    
    if 'Team' in df_first.columns:
        df_first = df_first.set_index('Team')
    
    df_first.columns = df_first.columns.str.replace('_', ' ')

    prob_col = 'Probability'

    if prob_col in df_first.columns:
        df_first_display = df_first.copy()
        df_first_display[prob_col + '_numeric'] = df_first[prob_col].str.rstrip('%').astype(float)
        
        df_first_styled = df_first_display.style.background_gradient(
            cmap="RdYlGn",
            # subset=[prob_col + '_numeric'],
            subset=[prob_col],
            gmap=df_first_display[prob_col + '_numeric'],  # <-- KEY FIX
            vmin=0,
            vmax=100
        )
    else:
        df_first_styled = df_first.style
    
    st.dataframe(df_first_styled, width=650, column_config={prob_col + '_numeric': None})
    
    st.divider()
    
    # --- LAST PLACE ODDS ---
    st.subheader('Last Place Odds')
    df_last = load_sheet(file, "Last Place Odds")
    
    if 'Team' in df_last.columns:
        df_last = df_last.set_index('Team')
    
    prob_col = 'Probability'
    if prob_col in df_last.columns:
        df_last_display = df_last.copy()
        df_last_display[prob_col + '_numeric'] = df_last[prob_col].str.rstrip('%').astype(float)
        
        df_last_styled = df_last_display.style.background_gradient(
            cmap="RdYlGn",
            # subset=[prob_col + '_numeric'],
            subset=[prob_col],
            gmap=df_last_display[prob_col + '_numeric'],  # <-- KEY FIX
            vmin=0,
            vmax=100
        )
    else:
        df_last_styled = df_last.style
    
    st.dataframe(df_last_styled, width=650, column_config={prob_col + '_numeric': None})
    
    # Add explanation at the bottom
    st.divider()
    st.caption(
        "**Note:** Probabilities are shown as percentages with color gradients. "
        "Green indicates favorable odds, red indicates unfavorable odds for last place."
    )

def display_lpi_by_week(file):
    """
    Displays the Louie Power Index (LPI) by week in Streamlit.

    Parameters:
    - file (str): Path to the Excel file.
    """
    st.header('Louie Power Index Each Week')
    
    # Read the LPI By Week sheet
    df = load_sheet(file, "LPI By Week")
    df.rename(columns={'Unnamed: 0': 'Teams'}, inplace=True)
    df.columns = df.columns.str.replace("_", " ")
    df_names = load_sheet(file, "Schedule Grid")
    # Display the styled DataFrame
    df_names.rename(columns={'Unnamed: 0': 'Teams'}, inplace=True)
    df_names = df_names.set_index("Teams")
    pd.options.mode.chained_assignment = None
    names = []
    for col in df_names.columns:
        if col != "Teams":
            names.append(col)
    height = table_height(len(names))
    # Display the DataFrame
    st.dataframe(df, height=height, hide_index=True)

    # Create a new DataFrame excluding "Change From Last Week"
    df_chart = df.drop(columns=["Change From Last Week"])

    # Prepare data for the ECharts line chart
    teams = df_chart["Teams"].tolist()
    weeks = df_chart.columns[1:]  # Exclude the "Teams" column
    series_data = []

    for _, row in df_chart.iterrows():
        series_data.append({
            "name": row["Teams"],
            "type": "line",
            # Remove the "stack" property to ensure lines are independent
            "data": row[1:].tolist()  # Exclude the "Teams" column
        })

    # ECharts options
    options = {
        "title": {"text": ""},
        "tooltip": {"trigger": "axis"},
        "legend": {"data": teams},
        "grid": {"left": "3%", "right": "4%", "bottom": "3%", "containLabel": True},
        "toolbox": {"feature": {"saveAsImage": {}}},
        "xAxis": {
            "type": "category",
            "boundaryGap": False,
            "data": weeks.tolist(),  # X-axis labels (Week 1, Week 2, ...)
        },
        "yAxis": {
            "type": "value",
        },
        "series": series_data
    }

    # Render the ECharts line chart
    st_echarts(options=options, height="450px")

def display_lpi(league_id, espn_s2, swid, file):
    """
    Reads the 'Louie Power Index' sheet from the given Excel file
    and returns the DataFrame.

    Parameters:
    - file (str): Path to the Excel file.

    Returns:
    - pd.DataFrame: The Louie Power Index DataFrame.
    """
    st.header('The Louie Power Index (LPI)')
    # st.write('The Louie Power Index compares Expected Wins and Strength of Schedule to produce a strength of schedule adjusted score.')
    # st.write('The LPI shows which direction teams should trend - high scores but worse records suggest improvement ahead. Low scores but better records indicate expected decline. Positive scores indicate winning against tough schedules. Negative scores mean losing with an easy schedule. Higher scores are better. Scores near zero are neutral.')
    df = load_sheet(file, "Louie Power Index")

    df = df.iloc[: , 1:]
    df.index += 1

    # Remove Owners column for specific league
    if league_id == 250835749 and "Owners" in df.columns:
        df = df.drop(columns=["Owners"])

    # Extract year from file name, e.g., '0755 Fantasy Football 2022.xlsx'
    base_name = os.path.basename(file)
    # Remove extension
    name_no_ext = base_name.rsplit('.', 1)[0]
    # Split by spaces and get the second to last part (the year)
    year_str = name_no_ext.split()[-1]
    year = int(year_str)

    # league = League(league_id=league_id, year=year, espn_s2=espn_s2, swid=swid)
    # owner_df = owner_df_creation(league)

    # # Map Team Name to Display Name
    # team_to_owner = dict(zip(owner_df["Team Name"], owner_df["Display Name"]))

    # # Insert Owners column next to Teams
    # if "Teams" in df.columns:
    #     owners = df["Teams"].map(team_to_owner)
    #     df.insert(1, "Owners", owners)
    # else:
    #     # If Teams is index, try to use index
    #     owners = df.index.map(team_to_owner)
    #     df.insert(0, "Owners", owners)

    df3 = df.style.background_gradient(subset=['Louie Power Index (LPI)'])
    # owner_names = owner_df["Display Name"].tolist()

    df_names = load_sheet(file, "Schedule Grid")
    # Display the styled DataFrame
    df_names.rename(columns={'Unnamed: 0': 'Teams'}, inplace=True)
    df_names = df_names.set_index("Teams")
    pd.options.mode.chained_assignment = None
    names = []
    for col in df_names.columns:
        if col != "Teams":
            names.append(col)
    height = table_height(len(names))

    st.dataframe(df3, height=height, width=700)

def display_draft_results(draft_file):
    if not os.path.exists(draft_file):
        return  # no draft data collected for this league-season

    df = load_csv(draft_file)
    st.header('Draft Results')
    st.write(
        "Every pick graded 30-100. The grade is 60% **value over slot** (how the player produced "
        "versus what that draft slot historically returns, fit from every league-season on file) "
        "and 40% **points above replacement** at their position. Grades are standardized within "
        "each season across all leagues, so a 90 means the same thing in any league or year. "
        "Sort by Draft Grade to find the steals, or by Total Pick to walk the draft in order."
    )
    df = df.drop(columns=['Owner ID'], errors='ignore')

    tab_board, tab_all, tab_team = st.tabs(['Draft board', 'All picks', 'By team'])

    with tab_board:
        labels, grades = draft_view.board_grid(df)
        if labels.empty:
            st.info('Not enough pick data to build a board.')
        else:
            st.caption(
                'Rounds down, teams across, in first-round draft order — so a run '
                'on one position shows up as a streak across a row. Cells are '
                "coloured by that pick's grade: green A, olive C, red F."
            )
            st.dataframe(
                labels.style.apply(lambda _: draft_view.band_colors(grades),
                                   axis=None),
                height=table_height(len(labels)), use_container_width=True)

            st.markdown('##### Steals and busts')
            steals, busts = draft_view.steals_and_busts(df, 5)
            a, b = st.columns(2)
            with a:
                st.caption('Best picks for where they went')
                st.dataframe(steals.style.background_gradient(
                    subset=['Draft Grade'], cmap='Greens').format(precision=1),
                    hide_index=True, use_container_width=True)
            with b:
                st.caption('Worst picks for where they went')
                st.dataframe(busts.style.background_gradient(
                    subset=['Draft Grade'], cmap='Reds_r').format(precision=1),
                    hide_index=True, use_container_width=True)

    with tab_all:
        c1, c2 = st.columns(2)
        teams = sorted(df['Team'].dropna().unique())
        positions = sorted(df['Position'].dropna().unique())
        pick_teams = c1.multiselect('Team', teams, placeholder='All teams')
        pick_pos = c2.multiselect('Position', positions, placeholder='All positions')
        view = df
        if pick_teams:
            view = view[view['Team'].isin(pick_teams)]
        if pick_pos:
            view = view[view['Position'].isin(pick_pos)]
        st.caption(f'{len(view)} picks. Sort any column; grade is coloured.')
        st.dataframe(
            view.style.background_gradient(subset=['Draft Grade'], cmap='RdYlGn')
                .format(precision=1, na_rep='—'),
            height=table_height(len(view), max_rows=20), hide_index=True,
            use_container_width=True)

    with tab_team:
        summary = draft_view.team_summary(df)
        st.caption(
            'Average pick grade is a mean of individual picks, so it clusters near '
            'the middle by construction — use it to rank within this draft, not as '
            "the team's standardized Draft Grade (that one is on the Lifetime "
            'Record section and the Draft Analysis page).'
        )
        st.dataframe(
            summary.style.background_gradient(subset=['Avg Pick Grade', 'Total Points'],
                                              cmap='RdYlGn').format(precision=1),
            height=table_height(len(summary)), hide_index=True,
            use_container_width=True)

def display_biggest_lpi_upsets(file):
    st.header('Biggest LPI Upsets')
    st.write("The season's most unlikely results: games won by the team with the worse Louie Power "
             "Index. The larger the LPI Difference, the bigger the upset.")
    df = load_sheet(file, "Biggest Upsets")
    df = df.iloc[: , 1:]
    df.index += 1
    df3 = df.style.background_gradient(subset=['LPI Difference'])
    
    st.dataframe(df3, height=table_height(len(df)), use_container_width=True)

def display_lifetime_record(file, league_id, espn_s2, swid, year_options):
    # Extract year from file name, e.g., '0755 Fantasy Football 2022.xlsx'
    base_name = os.path.basename(file)
    # Remove extension
    name_no_ext = base_name.rsplit('.', 1)[0]
    # Split by spaces and get the second to last part (the year)
    year_str = name_no_ext.split()[-1]
    year = int(year_str)

    owner_df = load_owner_df(league_id, year, espn_s2, swid)
    names = owner_df["Display Name"].tolist()
    # print(names)

    st.header('Lifetime Record')
    st.write('Select a team and see their record vs all other teams over every year and every game of that league')
 
    selected_team = st.selectbox("Select Team", names)
    def convert_to_int_list(original_list):
        """
        Converts all elements in a list to integers.

        Parameters:
        - original_list (list): A list of elements that can be converted to integers.

        Returns:
        - list: A new list with all elements as integers.
        """
        return [int(item) for item in original_list]

    # Convert to integers
    years = convert_to_int_list(year_options)
    print(years)
    lifetime_record_df, year_df, all_matchups_df = lifetime_record_owner(league_id, espn_s2, swid, years, selected_team)
    
    df4 = lifetime_record_df.style.background_gradient(subset=['Win Percentage'])
    df_names = load_sheet(file, "Schedule Grid")
    # Display the styled DataFrame
    df_names.rename(columns={'Unnamed: 0': 'Teams'}, inplace=True)
    df_names = df_names.set_index("Teams")
    pd.options.mode.chained_assignment = None
    names = []
    for col in df_names.columns:
        if col != "Teams":
            names.append(col)
    height = table_height(len(names))
    st.dataframe(df4, height=height, hide_index=True)

    st.write("Here is this team's record by year:")
    # Draft Grade and Transaction Grade are the two halves of a season: how it was
    # drafted and how it was managed after. Both curve inside their own
    # league-season, so 75 is average either way and they are directly comparable.
    grade_cols = [c for c in ('Draft Grade', 'Transaction Grade')
                  if c in year_df.columns and year_df[c].notna().any()]
    styled_years = year_df.style
    if grade_cols:
        styled_years = styled_years.background_gradient(subset=grade_cols,
                                                        cmap='RdYlGn')
    st.dataframe(styled_years.format(precision=1, na_rep='—'),
                 height=table_height(len(year_df)), hide_index=True,
                 use_container_width=True)
    if 'Transaction Grade' in year_df.columns and year_df['Transaction Grade'].isna().any():
        st.caption(
            'Blank **Transaction Grade** means that season has no weekly roster '
            'snapshots yet — run `python pipeline/backfill_transactions.py`.'
        )

# st.header('Upset Factor of Previous Week')
# st.write('This simply compares both the Expected Win total against the Strength of Schedule total to see which teams are best')
# df = load_sheet(file, "Louie Power Index")
# df = df.iloc[: , 1:]
# df.index += 1
# df3 = df.style.background_gradient(subset=['Louie Power Index (LPI)'])
# st.dataframe(df3)


def display_trades(league_name, year):
    """Trades and roster value tracked week by week for one league-season.

    Reads the weekly roster snapshots written by the weekly update, so it extends
    itself every run - no separate refresh. A league-season that has never been
    pulled shows how to pull it rather than an empty section.
    """
    from ffapp.espn import transactions as tx
    from ffapp.metrics import transaction_analysis as ta

    rosters, moves = tx.load_season(league_name, int(year))
    if rosters.empty:
        return  # nothing pulled for this league-season; stay quiet on old years

    st.header('Trades & Roster Value')
    st.write(
        "Every trade tracked week by week. Value is **SPAR** \u2014 started points "
        "above replacement \u2014 so a player only earns for the team that acquired "
        "them, and only in weeks they were actually started. The margin moves as "
        "the season does: a trade that looks settled in October can turn over."
    )

    weekly = ta.weekly_spar(rosters)
    board = ta.trade_scoreboard(rosters, moves, weekly)
    timeline = ta.trade_timeline(rosters, moves, weekly)

    last_week = int(weekly['Week'].max()) if len(weekly) else 0
    st.caption(f'Through week {last_week}. Updates when the weekly pipeline runs.')

    if board.empty:
        st.info(
            'No confirmed trades in this league-season yet. A trade is only '
            'identifiable from weekly snapshots when both sides move in the same '
            'week \u2014 a one-way move is indistinguishable from a drop and a claim.'
        )
    else:
        st.markdown('##### Trade scoreboard')
        show = board.drop(columns=['Source'], errors='ignore')
        st.dataframe(
            show.style.background_gradient(subset=['Margin'], cmap='Oranges')
                .format(precision=1),
            height=table_height(len(show)), hide_index=True,
            use_container_width=True)
        st.caption('**Leading** is who is ahead so far, not a final verdict \u2014 '
                   'the margin is still moving.')

        st.markdown('##### Week by week')
        pick = st.selectbox('Trade', board['Trade'].tolist(),
                            key=f'trade_pick_{league_name}_{year}')
        one = timeline[timeline['Trade'] == pick]
        if one.empty:
            st.info('No weekly data for that trade.')
        else:
            row = board[board['Trade'] == pick].iloc[0]
            a, b = row['Team A'], row['Team B']
            c1, c2, c3 = st.columns(3)
            c1.metric(f'{a} received', f"{row['A Value']:.1f}",
                      help=row['A Received'])
            c2.metric(f'{b} received', f"{row['B Value']:.1f}",
                      help=row['B Received'])
            c3.metric('Margin', f"{row['Margin']:.1f}",
                      delta=f"{row['Leading']} ahead"
                      if row['Leading'] != 'level' else 'level',
                      delta_color='off')

            chart = one.set_index('Week')[['A Cumulative', 'B Cumulative']]
            chart.columns = [a, b]
            st.line_chart(chart)
            st.caption('Cumulative SPAR each side has earned from the players it '
                       'received, from the week of the trade onward.')

            st.markdown('###### Margin over time')
            st.caption(f'Positive favours **{a}**, negative favours **{b}**. '
                       'Crossing zero means the trade flipped.')
            st.bar_chart(one.set_index('Week')[['Margin']])

            with st.expander('Every week of this trade'):
                cols = ['Week', 'A Cumulative', 'B Cumulative', 'Margin', 'Leader']
                st.dataframe(one[cols].style.format(precision=1),
                             height=table_height(len(one), max_rows=20),
                             hide_index=True, use_container_width=True)

    # ---------------------------------------------------- all roster value
    st.markdown('##### Value added from the wire and trades')
    team_tl = ta.team_spar_timeline(rosters, moves, weekly)
    if team_tl.empty:
        st.info('No acquisitions scored yet this season.')
    else:
        st.caption(
            'Running SPAR from every player each team **acquired**, counted from '
            'the week they arrived. This is value added after the draft, not total '
            'scoring \u2014 a team that drafted well can sit low here quite happily.'
        )
        st.line_chart(team_tl)

        latest = (team_tl.iloc[-1].sort_values(ascending=False)
                  .rename('SPAR').reset_index())
        latest.columns = ['Team', 'SPAR']
        st.dataframe(
            latest.style.background_gradient(subset=['SPAR'], cmap='RdYlGn')
                  .format(precision=1),
            height=table_height(len(latest)), hide_index=True,
            use_container_width=True)
