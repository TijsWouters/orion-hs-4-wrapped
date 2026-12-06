#!/usr/bin/env python3
"""
Nevobo DWF Volleyball Analysis Tool
Authenticates to Nevobo DWF, retrieves accessible teams, prompts the user to select
a team (with club name stripped), fetches all results for that team via GraphQL,
and performs rotation analysis across all finished matches.
"""

import argparse
import getpass
import json
import os
import sys
from typing import Any, Dict, List, Optional

from nevobo_client import (
    NevoboClient,
    NevoboAuthenticationError,
    NevoboGraphQLError,
)
from match_analysis import (
    display_teams_list,
    resolve_team_choice,
    get_short_team_name,
    print_matches_table,
    analyze_team,
    sort_teams,
    analyze_rotations,
    print_rotation_analysis,
)


def get_credentials(args: argparse.Namespace) -> tuple[str, str]:
    """Retrieves credentials from CLI args, environment variables, or interactive prompt."""
    username = args.username or os.environ.get("NEVOBO_USERNAME")
    password = args.password or os.environ.get("NEVOBO_PASSWORD")

    if not username:
        try:
            username = input("Enter Nevobo username (or email): ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nAborted.")
            sys.exit(1)

    if not password:
        try:
            password = getpass.getpass("Enter Nevobo password: ")
        except (KeyboardInterrupt, EOFError):
            print("\nAborted.")
            sys.exit(1)

    if not username or not password:
        print("Error: Both username and password are required.", file=sys.stderr)
        sys.exit(1)

    return username, password


def select_team_interactive(
    teams: List[Dict[str, Any]],
    preselected: Optional[str] = None,
    club_names: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Shows available teams with club name excluded and prompts user to pick one.
    If preselected is provided and valid, uses it directly.
    """
    teams = sort_teams(teams, club_names)
    if preselected:
        matched = resolve_team_choice(teams, preselected, club_names)
        if matched:
            short = get_short_team_name(matched, club_names)
            print(f"[✓] Selected team via argument: {short} ({matched.get('name')})")
            return matched
        print(f"[!] Team '{preselected}' not found. Please choose from the list below:")

    display_teams_list(teams, club_names)

    while True:
        try:
            user_choice = input(f"Which team do you want to analyze? [1-{len(teams)} or team name]: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nAborted.")
            sys.exit(1)

        matched = resolve_team_choice(teams, user_choice, club_names)
        if matched:
            short = get_short_team_name(matched, club_names)
            print(f"\n[✓] Selected: {short} ({matched.get('name')})")
            return matched

        print(f"[X] Invalid choice '{user_choice}'. Please enter a valid number (1-{len(teams)}) or team name.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Nevobo DWF Volleyball Tool: Authenticate, select a team, and fetch all results."
    )
    parser.add_argument("-u", "--username", help="Nevobo username / email")
    parser.add_argument("-p", "--password", help="Nevobo password")
    parser.add_argument("-t", "--team", help="Preselect team to analyze (e.g. 'HS 5' or '14')")
    parser.add_argument(
        "-o",
        "--save-json",
        default="results.json",
        help="Path to save raw GraphQL results (default: results.json)",
    )
    parser.add_argument(
        "--use-cached",
        action="store_true",
        help="Attempt to use cached session from .dwf_session.json if still valid",
    )
    parser.add_argument(
        "--use-cache",
        action="store_true",
        help="Reuse cached GraphQL responses from .dwf_api_cache.json",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Do not save session cookies to .dwf_session.json",
    )
    parser.add_argument(
        "--results-only",
        action="store_true",
        help="Fetch only completed results (exclude future planned matches)",
    )
    parser.add_argument(
        "--rotation-analysis",
        action="store_true",
        help="Fetch scoresheets for all finished matches and analyse per-rotation win rates",
    )
    parser.add_argument(
        "--no-rotation-analysis",
        action="store_true",
        help="Skip rotation analysis even when finished matches are available",
    )

    args = parser.parse_args()

    print("=" * 65)
    print("           Nevobo DWF Volleyball Analysis Tool")
    print("=" * 65)

    client = NevoboClient(use_cache=args.use_cache)
    session_loaded = False

    if args.use_cached:
        if client.load_session():
            print("[✓] Using active cached session from .dwf_session.json")
            session_loaded = True
        else:
            print("[i] Cached session not found or expired. Logging in with credentials...")

    if not session_loaded:
        username, password = get_credentials(args)
        try:
            client.login(username=username, password=password, verbose=True)
            if not args.no_cache:
                client.save_session()
        except NevoboAuthenticationError as e:
            print(f"\n[ERROR] Authentication failed: {e}", file=sys.stderr)
            sys.exit(1)
        except Exception as e:
            print(f"\n[ERROR] Unexpected error during login: {e}", file=sys.stderr)
            sys.exit(1)

    # Show authenticated user details
    if client.user_info:
        name = client.user_info.get("name", "Unknown")
        rel_code = client.user_info.get("relation_code", "-")
        memberships = client.user_info.get("memberships") or []
        club_info = ""
        if memberships:
            m = memberships[0]
            club_info = f" | Club: {m.get('vereniging')} ({m.get('vestigingsplaats')})"
        print(f"\nAuthenticated user: {name} (Relatiecode: {rel_code}){club_info}")

    club_names = client.get_club_names()

    # Step: Fetch accessible teams via GraphQL (findAllTeams)
    print("\nFetching accessible teams via GraphQL (findAllTeams)...")
    try:
        teams = client.fetch_teams()
    except NevoboGraphQLError as e:
        print(f"\n[ERROR] Failed to fetch teams: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] Unexpected error fetching teams: {e}", file=sys.stderr)
        sys.exit(1)

    if not teams:
        print("[!] No teams found for this account.", file=sys.stderr)
        sys.exit(1)

    print(f"[✓] Retrieved {len(teams)} teams.")

    # Prompt user to choose team (with club name stripped)
    selected_team = select_team_interactive(
        teams=teams,
        preselected=args.team,
        club_names=club_names,
    )

    team_id = selected_team["id"]
    team_name = selected_team.get("name", team_id)
    short_name = get_short_team_name(selected_team, club_names)

    # Step: Fetch all results for the selected team
    print(f"\nFetching all results for team '{short_name}' (ID: {team_id})...")
    try:
        include_upcoming = not args.results_only
        matches = client.fetch_team_results(team_id=team_id, include_upcoming=include_upcoming)
    except NevoboGraphQLError as e:
        print(f"\n[ERROR] GraphQL team results query failed: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] Unexpected error fetching team results: {e}", file=sys.stderr)
        sys.exit(1)

    past_results = [m for m in matches if m.get("status") == "FINISHED" and m.get("result")]
    upcoming_matches = [m for m in matches if m.get("status") != "FINISHED"]

    print(f"[✓] Success! Retrieved {len(matches)} total matches ({len(past_results)} past results, {len(upcoming_matches)} planned).")

    # Save to JSON
    if args.save_json:
        try:
            with open(args.save_json, "w", encoding="utf-8") as f:
                json.dump(matches, f, indent=2)
            print(f"[✓] Full team match data saved to: {args.save_json}")
        except Exception as e:
            print(f"[!] Warning: Could not save to {args.save_json}: {e}")

    # Analyze team results
    stats = analyze_team(matches, team_name)
    print(f"\n" + "-" * 45)
    print(f"        TEAM PERFORMANCE: {short_name.upper()}")
    print("-" * 45)
    print(f"Total Matches:    {stats['total_matches']}")
    print(f"Matches Played:   {stats['played']}")
    print(f"Wins:             {stats['wins']}")
    print(f"Losses:           {stats['losses']}")
    if stats["played"] > 0:
        win_rate = (stats["wins"] / stats["played"]) * 100
        print(f"Win Rate:         {win_rate:.1f}%")
    print(f"Sets Won:         {stats['sets_won']}")
    print(f"Sets Lost:        {stats['sets_lost']}")
    if stats["sets_lost"] > 0:
        set_ratio = stats["sets_won"] / stats["sets_lost"]
        print(f"Set Ratio:        {set_ratio:.2f}")
    print(f"Upcoming Matches: {stats['upcoming']}")

    # Print match tables
    print_matches_table(matches, title=f"All Matches & Results for {short_name}")

    # Rotation analysis: triggered by --rotation-analysis flag or automatically if
    # there are finished matches and --no-rotation-analysis is not set.
    run_rotation = args.rotation_analysis or (
        not args.no_rotation_analysis and len(past_results) > 0
    )

    if run_rotation and past_results:
        club_code = selected_team.get("clubCode", "")
        if not club_code:
            # Derive from team ID (e.g. 'ckl8h2x-hs-5' → 'ckl8h2x')
            tid = selected_team.get("id", "")
            club_code = tid.split("-")[0] if "-" in tid else tid

        print(f"\nRunning rotation analysis for {short_name}...")
        print(f"This will fetch match and scoresheet data for {len(past_results)} finished match(es).")
        print("Please wait — this may take a moment...\n")

        try:
            rotations, player_map = analyze_rotations(
                finished_matches=past_results,
                club_code=club_code,
                client=client,
                verbose=True,
            )
            print_rotation_analysis(rotations, player_map, team_name=short_name)
        except NevoboGraphQLError as e:
            print(f"\n[ERROR] Rotation analysis failed (GraphQL): {e}", file=sys.stderr)
        except Exception as e:
            print(f"\n[ERROR] Unexpected error during rotation analysis: {e}", file=sys.stderr)
    elif not past_results:
        print("\n[i] No finished matches with results found; rotation analysis skipped.")


if __name__ == "__main__":
    main()
