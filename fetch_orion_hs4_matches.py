#!/usr/bin/env python3
"""
Fetch All Matches and Scoresheets for Orion HS 4
Authenticates to Nevobo DWF (prompting for username and password),
fetches all matches for Orion HS 4 (ckl8h2x-hs-4), fetches the scoresheet
for each match where one is available, and saves both to JSON files.
"""

import argparse
import json
import sys
from typing import Any, Dict

from main import get_credentials
from match_analysis import _pick_official_scoresheet
from nevobo_client import (
    NevoboAuthenticationError,
    NevoboClient,
    NevoboGraphQLError,
)

ORION_HS4_TEAM_ID = "ckl8h2x-hs-4"
DEFAULT_OUTPUT_FILE = "orion_hs4_matches.json"
DEFAULT_SCORESHEETS_OUTPUT_FILE = "orion_hs4_scoresheets.json"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Authenticate to Nevobo DWF and save all matches and scoresheets for Orion HS 4 to JSON files."
    )
    parser.add_argument("-u", "--username", help="Nevobo username / email")
    parser.add_argument("-p", "--password", help="Nevobo password")
    parser.add_argument(
        "-o",
        "--output",
        default=DEFAULT_OUTPUT_FILE,
        help=f"Output JSON file path for matches (default: {DEFAULT_OUTPUT_FILE})",
    )
    parser.add_argument(
        "--scoresheets-output",
        default=DEFAULT_SCORESHEETS_OUTPUT_FILE,
        help=f"Output JSON file path for scoresheets (default: {DEFAULT_SCORESHEETS_OUTPUT_FILE})",
    )
    parser.add_argument(
        "--use-cached",
        action="store_true",
        help="Attempt to use cached session from .dwf_session.json if still valid",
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

    args = parser.parse_args()

    client = NevoboClient()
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

    print(f"\nFetching all matches for Orion HS 4 (ID: {ORION_HS4_TEAM_ID})...")
    try:
        matches = client.fetch_team_results(
            team_id=ORION_HS4_TEAM_ID,
            include_upcoming=not args.results_only,
        )
    except NevoboGraphQLError as e:
        print(f"\n[ERROR] GraphQL query failed: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] Unexpected error fetching matches: {e}", file=sys.stderr)
        sys.exit(1)

    scoresheets_by_match: Dict[str, Any] = {}
    matches_with_scoresheet = [
        (m, _pick_official_scoresheet(m.get("scoresheets") or []))
        for m in matches
    ]
    available = [(m, s) for m, s in matches_with_scoresheet if s and s.get("id")]

    print(f"\nFetching scoresheets for {len(available)} match(es)...")
    for idx, (match, sheet_ref) in enumerate(available, 1):
        match_id = match.get("id")
        ref = match.get("reference") or (match_id[:8] if match_id else "?")
        scoresheet_id = sheet_ref["id"]
        print(f"  [{idx}/{len(available)}] Fetching scoresheet for {ref} ({scoresheet_id})...")
        try:
            scoresheet = client.fetch_scoresheet(scoresheet_id)
            if scoresheet:
                scoresheets_by_match[match_id] = scoresheet
            else:
                print(f"    [!] Empty scoresheet returned for {ref}")
        except NevoboGraphQLError as e:
            print(f"    [!] Could not fetch scoresheet for {ref}: {e}", file=sys.stderr)
        except Exception as e:
            print(f"    [!] Unexpected error fetching scoresheet for {ref}: {e}", file=sys.stderr)

    with open(args.scoresheets_output, "w", encoding="utf-8") as f:
        json.dump(scoresheets_by_match, f, indent=2)

    print(f"[✓] Saved {len(scoresheets_by_match)} scoresheets to {args.scoresheets_output}")

    # Keep a roster on matches without a fetched scoresheet so Wrapped can
    # credit any known match-level point score to players marked as having played.
    missing_sheet_matches = [
        match for match in matches
        if match.get("status") == "FINISHED"
        and match.get("id") not in scoresheets_by_match
    ]
    print(f"\nFetching match rosters for {len(missing_sheet_matches)} match(es) without scoresheets...")
    for idx, match in enumerate(missing_sheet_matches, 1):
        match_id = match.get("id")
        if not match_id:
            continue
        ref = match.get("reference") or match_id[:8]
        try:
            match["matchDetail"] = client.fetch_match_detail(match_id)
            print(f"  [{idx}/{len(missing_sheet_matches)}] Saved roster for {ref}.")
        except NevoboGraphQLError as e:
            print(f"  [!] Could not fetch match roster for {ref}: {e}", file=sys.stderr)
        except Exception as e:
            print(f"  [!] Unexpected error fetching roster for {ref}: {e}", file=sys.stderr)

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(matches, f, indent=2)
    print(f"[✓] Saved {len(matches)} matches to {args.output}")


if __name__ == "__main__":
    main()
