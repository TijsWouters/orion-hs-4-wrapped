"""
Match Analysis Helper
Utilities to parse, filter, analyze, and format Nevobo volleyball match data and team lists.
Includes rotation analysis that computes per-rotation win rates from scoresheet log entries.
"""

import re
import unicodedata
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from nevobo_client import strip_club_name


def sort_teams(teams: List[Dict[str, Any]], club_names: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Sorts teams naturally by their short display name (e.g. HS 1 before HS 10)."""
    all_names = [t.get("name", "") for t in teams]

    def natural_sort_key(team: Dict[str, Any]):
        short = strip_club_name(team.get("name", ""), club_names, all_names)
        return [int(c) if c.isdigit() else c.lower() for c in re.split(r"(\d+)", short)]

    return sorted(teams, key=natural_sort_key)


def parse_match_date(timestamp_str: Optional[str]) -> str:
    """Formats an ISO timestamp to human-readable date and time."""
    if not timestamp_str:
        return "Unknown"
    try:
        dt = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M")
    except Exception:
        return timestamp_str


def get_teams(match: Dict[str, Any]) -> tuple[str, str]:
    """Returns (home_team_name, away_team_name)."""
    teams = match.get("teams") or []
    home = teams[0].get("name", "Unknown Home") if len(teams) > 0 else "Unknown Home"
    away = teams[1].get("name", "Unknown Away") if len(teams) > 1 else "Unknown Away"
    return home, away


def get_short_team_name(
    team: Dict[str, Any], club_names: Optional[List[str]] = None, all_names: Optional[List[str]] = None
) -> str:
    """Returns the team name with club prefix removed (e.g. 'HS 5')."""
    full_name = team.get("name", "")
    return strip_club_name(full_name, club_names=club_names, all_team_names=all_names)


def format_match_row(match: Dict[str, Any]) -> str:
    """Formats a single match into a readable one-line summary."""
    ref = match.get("reference") or match.get("id", "")[:8]
    date_str = parse_match_date(match.get("timestamp"))
    home, away = get_teams(match)
    status = match.get("status", "UNKNOWN")
    result = match.get("result")

    if result and isinstance(result, list) and len(result) == 2:
        score_str = f"{result[0]} - {result[1]}"
    else:
        score_str = status

    loc = match.get("location") or {}
    loc_str = f"{loc.get('name', '')} ({loc.get('city', '')})".strip(" ()")
    court = match.get("court")
    court_str = f" [Court {court}]" if court else ""

    return f"[{ref}] {date_str} | {home:26} vs {away:26} | {score_str:7} | {loc_str}{court_str}"


def display_teams_list(teams: List[Dict[str, Any]], club_names: Optional[List[str]] = None) -> None:
    """Prints a neat multi-column grid of available teams with club name excluded."""
    all_names = [t.get("name", "") for t in teams]
    print("\n" + "=" * 80)
    print("                      AVAILABLE TEAMS")
    print("=" * 80)

    items = []
    for i, t in enumerate(teams, 1):
        short = get_short_team_name(t, club_names, all_names)
        items.append(f"[{i:2d}] {short}")

    # Display in 4 columns
    cols = 4
    for r in range(0, len(items), cols):
        row_items = items[r:r + cols]
        print("  ".join(f"{item:<18}" for item in row_items))

    print("=" * 80 + "\n")


def resolve_team_choice(
    teams: List[Dict[str, Any]], user_input: str, club_names: Optional[List[str]] = None
) -> Optional[Dict[str, Any]]:
    """
    Resolves user input to a team.
    Supports:
    - 1-based index number (e.g. '14')
    - Short team name (e.g. 'HS 5', 'hs 5', 'hs5')
    - Full team name (e.g. 'Rensa Family Orion HS 5')
    - Team ID (e.g. 'ckl8h2x-hs-5')
    """
    clean_in = user_input.strip()
    if not clean_in:
        return None

    # 1. Try 1-based index
    if clean_in.isdigit():
        idx = int(clean_in) - 1
        if 0 <= idx < len(teams):
            return teams[idx]

    # Normalize for string comparison
    norm_in = clean_in.lower().replace(" ", "").replace("-", "")
    all_names = [t.get("name", "") for t in teams]

    # 2. Exact or normalized match against short name
    for t in teams:
        short = get_short_team_name(t, club_names, all_names)
        if norm_in == short.lower().replace(" ", "").replace("-", ""):
            return t

    # 3. Match against team ID
    for t in teams:
        tid = t.get("id", "").lower()
        if norm_in == tid.replace("-", "") or norm_in in tid:
            return t

    # 4. Substring match against full name
    for t in teams:
        full = t.get("name", "").lower()
        if norm_in in full.replace(" ", ""):
            return t

    return None


def print_matches_table(matches: List[Dict[str, Any]], title: str = "Matches List") -> None:
    """Prints a formatted ASCII table of matches."""
    print("\n" + "=" * 105)
    print(f" {title.upper()} ({len(matches)} matches)")
    print("=" * 105)
    header = f"{'Ref':<8} {'Date/Time':<17} {'Home Team':<26} {'Away Team':<26} {'Result':<9} {'Location / Court'}"
    print(header)
    print("-" * 105)

    for m in matches:
        ref = (m.get("reference") or m.get("id", "")[:8])[:7]
        date_str = parse_match_date(m.get("timestamp"))[:16]
        home, away = get_teams(m)
        result = m.get("result")
        if result and isinstance(result, list) and len(result) == 2:
            score = f"{result[0]} - {result[1]}"
        else:
            score = m.get("status", "")[:8]

        loc = m.get("location") or {}
        loc_name = loc.get("name") or ""
        city = loc.get("city") or ""
        loc_str = f"{loc_name}, {city}" if (loc_name and city) else (loc_name or city)
        court = m.get("court")
        if court:
            loc_str += f" (C{court})"

        print(f"{ref:<8} {date_str:<17} {home[:25]:<26} {away[:25]:<26} {score:<9} {loc_str[:30]}")

    print("=" * 105 + "\n")


def analyze_team(matches: List[Dict[str, Any]], team_query: str) -> Dict[str, Any]:
    """Calculates statistics for matches involving team_query."""
    query_lower = team_query.lower()
    team_matches = []

    wins = 0
    losses = 0
    sets_won = 0
    sets_lost = 0
    upcoming = 0

    for m in matches:
        home, away = get_teams(m)
        is_home = query_lower in home.lower()
        is_away = query_lower in away.lower()

        if not (is_home or is_away):
            continue

        team_matches.append(m)
        res = m.get("result")
        if res and isinstance(res, list) and len(res) == 2:
            team_score = res[0] if is_home else res[1]
            opp_score = res[1] if is_home else res[0]
            sets_won += team_score
            sets_lost += opp_score
            if team_score > opp_score:
                wins += 1
            else:
                losses += 1
        elif m.get("status") == "PLANNED":
            upcoming += 1

    return {
        "team_query": team_query,
        "total_matches": len(team_matches),
        "played": wins + losses,
        "wins": wins,
        "losses": losses,
        "sets_won": sets_won,
        "sets_lost": sets_lost,
        "upcoming": upcoming,
        "matches": team_matches,
    }


# ---------------------------------------------------------------------------
# Rotation analysis
# ---------------------------------------------------------------------------

def _pick_official_scoresheet(scoresheets: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Selects the official scoresheet reference from a match's scoresheets list.
    Only non-demo, non-aborted scoresheets with status == 'CLOSED' are used.
    """
    if not scoresheets:
        return None

    closed = [
        s for s in scoresheets
        if not s.get("isDemo") and not s.get("isAborted") and s.get("status") == "CLOSED"
    ]
    if closed:
        return max(closed, key=lambda s: s.get("createdAt") or "")

    return None


def _find_team_index_in_match(match_detail: Dict[str, Any], club_code: str) -> int:
    """
    Returns the team index (0 or 1) for the team matching club_code in the match.
    Returns -1 if not found.
    """
    teams = match_detail.get("teams") or []
    for i, t in enumerate(teams):
        if t.get("clubCode") == club_code:
            return i
    return -1


def _build_player_map(match_detail: Dict[str, Any], team_index: int) -> Dict[str, str]:
    """
    Builds a dict mapping player ID to display name ("# <number> <full name>")
    from the match detail for the specified team index.
    """
    player_map: Dict[str, str] = {}
    teams = match_detail.get("teams") or []
    if team_index < 0 or team_index >= len(teams):
        return player_map
    players = teams[team_index].get("players") or []
    for p in players:
        pid = p.get("id")
        if not pid:
            continue
        number = p.get("number", "?")
        person = p.get("person") or {}
        first = (person.get("first") or "").strip()
        last = (person.get("last") or "").strip()
        full_name = f"{first} {last}".strip() or person.get("name") or pid[:6]
        player_map[pid] = f"#{number} {full_name}"
    return player_map


def _normalize_player_identity(name: str) -> str:
    """Build a stable, case- and accent-insensitive identity key from a name."""
    normalized = unicodedata.normalize("NFKD", name.casefold())
    without_marks = "".join(char for char in normalized if not unicodedata.combining(char))
    return " ".join(without_marks.split())


def _build_player_identity_map(
    match_detail: Dict[str, Any], team_index: int
) -> Dict[str, str]:
    """Map match-specific roster player IDs to stable full-name identity keys."""
    teams = match_detail.get("teams") or []
    if team_index < 0 or team_index >= len(teams):
        return {}

    identity_by_player_id: Dict[str, str] = {}
    for player in teams[team_index].get("players") or []:
        player_id = player.get("id")
        if not player_id:
            continue
        person = player.get("person") or {}
        first = (person.get("first") or "").strip()
        last = (person.get("last") or "").strip()
        full_name = f"{first} {last}".strip() or person.get("name") or last or first
        if full_name:
            identity_by_player_id[player_id] = f"name:{_normalize_player_identity(full_name)}"
        else:
            # Some manually entered players may not have a name. Their person
            # ID is more likely to remain stable than the match-specific player ID.
            person_id = person.get("id")
            identity_by_player_id[player_id] = f"person:{person_id}" if person_id else f"id:{player_id}"
    return identity_by_player_id


def _replay_set_rotation_events(
    set_data: Dict[str, Any],
    team_index: int,
    team_id: str,
) -> List[Tuple[Tuple[str, ...], bool, Optional[bool]]]:
    """
    Replays the log entries of a single set to compute, at each scoring rally,
    the current rotation (as a tuple of 6 player IDs) and whether our team scored.

    Returns (rotation_tuple, we_scored, we_were_serving) for each non-reverted
    SET_SCORE_POINT entry. Serving status is None when the set has no known
    serve order.

    The rotation tuple uses the player IDs as they appear in currentLineUp
    (position 0 = our team's position 1). It is the actual server only when
    our team was serving at the start of the rally.
    """
    start_lineup = set_data.get("startLineUp")
    if not start_lineup or len(start_lineup) <= team_index:
        return []

    # Initialize our team's rotation from startLineUp (list of 6 player IDs)
    rotation: List[str] = list(start_lineup[team_index])
    if len(rotation) != 6:
        return []

    log_entries = set_data.get("logEntries") or []
    serve_order = set_data.get("serveOrder") or []
    current_serve_team_id = serve_order[0] if serve_order else None

    results: List[Tuple[Tuple[str, ...], bool, Optional[bool]]] = []
    reverted_ids = {e.get("id") for e in log_entries if e.get("isReverted")}

    for entry in log_entries:
        if entry.get("isReverted"):
            continue
        if entry.get("id") in reverted_ids and not entry.get("isReverted"):
            # Skip entries that have been reverted by another entry
            # (reverted entries themselves are skipped above)
            pass
        if entry.get("type") != "SET_SCORE_POINT":
            continue

        scoring_team_id = entry.get("teamId")
        we_scored = scoring_team_id == team_id
        we_were_serving = (
            current_serve_team_id == team_id
            if current_serve_team_id is not None else None
        )

        # Record the rotation BEFORE the rotation that happens because of this point
        results.append((tuple(rotation), we_scored, we_were_serving))

        # Update rotation: volleyball rotation rules
        if scoring_team_id == team_id:
            # Rotate only when winning the serve back from the receiving side.
            # A team does not rotate when it scores while already serving.
            if current_serve_team_id != team_id:
                rotation = [rotation[-1]] + rotation[:-1]
            current_serve_team_id = team_id
        else:
            # Opponent scored; if opponent was already serving, serve stays with them
            if current_serve_team_id != team_id:
                # Opponent keeps serve, no rotation for us
                pass
            else:
                # Side-out for opponent; they rotate, we don't
                pass
            current_serve_team_id = scoring_team_id

    return results


def _replay_set_rotations(
    set_data: Dict[str, Any],
    team_index: int,
    team_id: str,
) -> List[Tuple[Tuple[str, ...], bool]]:
    """Compatibility wrapper returning rotation and scoring outcome per rally."""
    return [
        (rotation, we_scored)
        for rotation, we_scored, _we_were_serving
        in _replay_set_rotation_events(set_data, team_index, team_id)
    ]


def analyze_rotations(
    finished_matches: List[Dict[str, Any]],
    club_code: str,
    client: Any,
    verbose: bool = True,
) -> List[Dict[str, Any]]:
    """
    For each finished match, fetches the official scoresheet and replays every
    set's log entries to compute rotation-level win statistics.

    Args:
        finished_matches: List of match dicts with status == 'FINISHED'.
        club_code:        The club code (e.g. 'ckl8h2x') for the team being analysed.
        client:           A NevoboClient instance used to fetch match and scoresheet data.
        verbose:          Whether to print progress messages.

    Returns:
        A sorted list of rotation stat dicts (best → worst) with keys:
          rotation_key   – tuple of 6 player IDs (position 0 = server)
          player_ids     – same as above as a list
          points_played  – total rally points played in this rotation across all matches
          points_won     – points won by our team while in this rotation
          win_pct        – raw win percentage
          norm_score     – sum of (rotation_win% / match_avg_win%) per set appearance
          matches_seen   – number of matches this rotation appeared in
    """
    # rotation_key → rally totals and normalized score contributions.
    rotation_stats: Dict[Tuple[str, ...], Dict[str, Any]] = defaultdict(
        lambda: {
            "points_played": 0,
            "points_won": 0,
            "serve_points_played": 0,
            "serve_points_won": 0,
            "receive_points_played": 0,
            "receive_points_won": 0,
            "norm_score_sum": 0.0,
            "norm_score_weighted_sum": 0.0,
            "set_appearances": 0,
            "matches_seen": 0,
        }
    )
    # Maps stable player identity keys to display names across all matches.
    global_player_map: Dict[str, str] = {}

    for match_idx, match in enumerate(finished_matches):
        match_id = match.get("id")
        scoresheets_ref = match.get("scoresheets") or []
        ref = match.get("reference") or match_id[:8] if match_id else "?"

        # Pick the best scoresheet reference
        sheet_ref = _pick_official_scoresheet(scoresheets_ref)
        if not sheet_ref:
            if verbose:
                print(f"  [skip] {ref}: no official scoresheet found.")
            continue

        if verbose:
            total = len(finished_matches)
            print(f"  [{match_idx+1}/{total}] Fetching details for match {ref}...")

        # Fetch full match detail for player roster + team identification
        try:
            match_detail = client.fetch_match_detail(match_id)
        except Exception as exc:
            if verbose:
                print(f"    [!] Could not fetch match detail for {ref}: {exc}")
            continue

        team_index = _find_team_index_in_match(match_detail, club_code)
        if team_index < 0:
            if verbose:
                print(f"    [!] Our club ({club_code}) not found in match {ref}, skipping.")
            continue

        teams = match_detail.get("teams") or []
        our_team_id = teams[team_index].get("id") if team_index < len(teams) else None
        if not our_team_id:
            if verbose:
                print(f"    [!] Could not determine team ID for {ref}, skipping.")
            continue

        # Build player name map from this match
        player_map = _build_player_map(match_detail, team_index)
        identity_by_player_id = _build_player_identity_map(match_detail, team_index)
        for player_id, identity in identity_by_player_id.items():
            global_player_map[identity] = player_map.get(player_id, identity)

        # Fetch the full scoresheet
        scoresheet_id = sheet_ref.get("id")
        try:
            scoresheet = client.fetch_scoresheet(scoresheet_id)
        except Exception as exc:
            if verbose:
                print(f"    [!] Could not fetch scoresheet for {ref}: {exc}")
            continue

        if not scoresheet:
            if verbose:
                print(f"    [!] Empty scoresheet for {ref}, skipping.")
            continue

        sets = scoresheet.get("sets") or []

        # Accumulate per-set rally data, then compute normalised score per match
        # match_total_won and match_total_played are needed for normalisation
        match_total_won = 0
        match_total_played = 0
        # Collect per-set results before updating global stats so we can normalise
        per_set_results: List[List[Tuple[Tuple[str, ...], bool, Optional[bool]]]] = []

        for set_data in sets:
            raw_set_results = _replay_set_rotation_events(set_data, team_index, our_team_id)
            set_results = [
                (
                    tuple(
                        identity_by_player_id.get(player_id, f"id:{player_id}")
                        for player_id in rotation
                    ),
                    we_scored,
                    we_were_serving,
                )
                for rotation, we_scored, we_were_serving in raw_set_results
            ]
            per_set_results.append(set_results)
            for (_rot, we_scored, _we_were_serving) in set_results:
                match_total_played += 1
                if we_scored:
                    match_total_won += 1

        if match_total_played == 0:
            if verbose:
                print(f"    [!] No scoreable rallies found in scoresheet for {ref}, skipping.")
            continue

        match_avg_win_rate = match_total_won / match_total_played

        # For each rotation that appeared in this match, compute normalised score
        # and update global stats
        rotations_in_match: set = set()
        for set_results in per_set_results:
            if not set_results:
                continue
            # Aggregate per-rotation stats within this set
            set_rotation_played: Dict[Tuple[str, ...], int] = defaultdict(int)
            set_rotation_won: Dict[Tuple[str, ...], int] = defaultdict(int)
            set_serve_played: Dict[Tuple[str, ...], int] = defaultdict(int)
            set_serve_won: Dict[Tuple[str, ...], int] = defaultdict(int)
            set_receive_played: Dict[Tuple[str, ...], int] = defaultdict(int)
            set_receive_won: Dict[Tuple[str, ...], int] = defaultdict(int)
            for rot, we_scored, we_were_serving in set_results:
                set_rotation_played[rot] += 1
                if we_scored:
                    set_rotation_won[rot] += 1
                if we_were_serving:
                    set_serve_played[rot] += 1
                    if we_scored:
                        set_serve_won[rot] += 1
                elif we_were_serving is False:
                    set_receive_played[rot] += 1
                    if we_scored:
                        set_receive_won[rot] += 1

            for rot, played in set_rotation_played.items():
                won = set_rotation_won[rot]
                rot_win_rate = won / played if played > 0 else 0.0
                # If the team won no rallies, every rotation matched the
                # match-wide 0% rate, so treat its relative score as 1.0.
                norm_contribution = (
                    rot_win_rate / match_avg_win_rate
                    if match_avg_win_rate > 0 else 1.0
                )
                rotation_stats[rot]["norm_score_sum"] += norm_contribution
                rotation_stats[rot]["norm_score_weighted_sum"] += norm_contribution * played
                rotation_stats[rot]["set_appearances"] += 1
                rotation_stats[rot]["points_played"] += played
                rotation_stats[rot]["points_won"] += won
                rotation_stats[rot]["serve_points_played"] += set_serve_played[rot]
                rotation_stats[rot]["serve_points_won"] += set_serve_won[rot]
                rotation_stats[rot]["receive_points_played"] += set_receive_played[rot]
                rotation_stats[rot]["receive_points_won"] += set_receive_won[rot]
                rotations_in_match.add(rot)

        for rot in rotations_in_match:
            rotation_stats[rot]["matches_seen"] += 1

    # Build output list
    output = []
    for rot_key, stats in rotation_stats.items():
        played = stats["points_played"]
        won = stats["points_won"]
        win_pct = (won / played * 100) if played > 0 else 0.0
        output.append({
            "rotation_key": rot_key,
            "player_ids": list(rot_key),
            "points_played": played,
            "points_won": won,
            "serve_points_played": stats["serve_points_played"],
            "serve_points_won": stats["serve_points_won"],
            "receive_points_played": stats["receive_points_played"],
            "receive_points_won": stats["receive_points_won"],
            "win_pct": win_pct,
            "norm_score": stats["norm_score_sum"],
            "norm_score_weighted_sum": stats["norm_score_weighted_sum"],
            "set_appearances": stats["set_appearances"],
            "matches_seen": stats["matches_seen"],
        })

    # Sort by normalised score descending (best rotation first)
    output.sort(key=lambda x: x["norm_score"], reverse=True)
    return output, global_player_map


def print_rotation_analysis(
    rotations: List[Dict[str, Any]],
    player_map: Dict[str, str],
    team_name: str = "",
) -> None:
    """
    Prints a ranked table of rotation performance.

    Each rotation is shown with:
    - Rank and rotation indicator (server in position 1)
    - Player names/numbers (position 1 → 6, i.e. server first)
    - Points played and won
    - Raw win %
    - Normalised score (sum of rot_win% / match_avg_win% across sets)
    """
    if not rotations:
        print("\n[!] No rotation data available.")
        return

    title = f"ROTATION ANALYSIS{f' - {team_name}' if team_name else ''}"
    print("\n" + "=" * 110)
    print(f" {title}")
    print(f" Rotations are ordered best → worst by normalised win rate.")
    print(f" Position 1 is listed first; it is our server only on our serve rallies.")
    print("=" * 110)

    # Header
    print(
        f"{'Rank':<5} {'Rotation (pos1 → pos6)':<52} {'Played':>7} {'Won':>5}"
        f" {'Win%':>6} {'Norm.Score':>11} {'Matches':>8}"
    )
    print("-" * 110)

    n = len(rotations)
    if n > 20:
        display_indices = list(range(10)) + list(range(n - 10, n))
    else:
        display_indices = list(range(n))

    for display_index in display_indices:
        if n > 20 and display_index == n - 10:
            print(f"       ... {n - 20} middle rotations omitted ...")
        rank = display_index + 1
        r = rotations[display_index]
        player_names = [player_map.get(pid, pid[:8]) for pid in r["player_ids"]]
        # Abbreviate to fit: show comma-joined names
        rotation_str = " | ".join(f"{n:>10}" for n in player_names[:6])

        # Highlight best 3 and worst 3
        if rank <= 3:
            indicator = "▲"  # best
        elif rank >= n - 2:
            indicator = "▼"  # worst
        else:
            indicator = " "

        print(
            f"{indicator}{rank:<4} {rotation_str:<52} {r['points_played']:>7} {r['points_won']:>5}"
            f" {r['win_pct']:>5.1f}% {r['norm_score']:>11.3f} {r['matches_seen']:>8}"
        )
        # Print player names on second line for readability
        names_line = "  |  ".join(f"{player_map.get(pid, pid[:8])}" for pid in r["player_ids"])
        print(f"       Lineup: {names_line}")
        print()

    print("=" * 110)
    print(f" ▲ = top 3 rotations   ▼ = bottom 3 rotations")
    print("=" * 110)

    # Rank each player by the average normalized score of the rallies played
    # in their rotations, so longer rotation samples contribute proportionally.
    player_stats: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {
            "points_played": 0,
            "points_won": 0,
            "norm_score_weighted_sum": 0.0,
            "rotations": 0,
        }
    )
    for rotation in rotations:
        for player_id in set(rotation["player_ids"]):
            player_stats[player_id]["points_played"] += rotation["points_played"]
            player_stats[player_id]["points_won"] += rotation["points_won"]
            player_stats[player_id]["norm_score_weighted_sum"] += rotation[
                "norm_score_weighted_sum"
            ]
            player_stats[player_id]["rotations"] += 1

    ranked_players = sorted(
        player_stats.items(),
        key=lambda item: (
            item[1]["norm_score_weighted_sum"] / item[1]["points_played"]
            if item[1]["points_played"] else 0.0,
            item[1]["points_played"],
        ),
        reverse=True,
    )

    print(f"\nPLAYER RANKING{f' - {team_name}' if team_name else ''}")
    print("Ranked by point-weighted normalized score across rallies in each player's rotations.")
    print(f"{'Rank':<6} {'Player':<30} {'Avg Norm.Score':>15} {'Played':>8} {'Won':>7} {'Rotations':>11}")
    print("-" * 82)
    for rank, (player_id, stats) in enumerate(ranked_players, 1):
        played = stats["points_played"]
        won = stats["points_won"]
        avg_norm_score = (
            stats["norm_score_weighted_sum"] / played
            if played else 0.0
        )
        player_name = player_map.get(player_id, player_id[:8])
        print(
            f"{rank:<6} {player_name:<30} {avg_norm_score:>15.3f} "
            f"{played:>8} {won:>7} {stats['rotations']:>11}"
        )
    print()

    # In a rotation, position 1 (index 0) is the server. The replay only adds
    # serve points when our team was serving at the start of that rally.
    serve_stats: Dict[str, Dict[str, int]] = defaultdict(
        lambda: {"points_played": 0, "points_won": 0}
    )
    for rotation in rotations:
        if not rotation["player_ids"]:
            continue
        if rotation["serve_points_played"] == 0:
            continue
        server_id = rotation["player_ids"][0]
        serve_stats[server_id]["points_played"] += rotation["serve_points_played"]
        serve_stats[server_id]["points_won"] += rotation["serve_points_won"]

    ranked_servers = sorted(
        serve_stats.items(),
        key=lambda item: (
            item[1]["points_won"] / item[1]["points_played"]
            if item[1]["points_played"] else 0.0,
            item[1]["points_played"],
        ),
        reverse=True,
    )
    print(f"SERVE ANALYSIS{f' - {team_name}' if team_name else ''}")
    print("Counts rally outcomes only when our team was serving; server is position 1.")
    print(f"{'Rank':<6} {'Server':<30} {'Served':>8} {'Points Won':>12} {'Win%':>8}")
    print("-" * 68)
    for rank, (player_id, stats) in enumerate(ranked_servers, 1):
        played = stats["points_played"]
        won = stats["points_won"]
        win_pct = won / played * 100 if played else 0.0
        print(
            f"{rank:<6} {player_map.get(player_id, player_id[:8]):<30} "
            f"{played:>8} {won:>12} {win_pct:>7.1f}%"
        )
    print()

    def print_rotation_mode_table(
        title: str,
        played_field: str,
        won_field: str,
    ) -> None:
        eligible = [r for r in rotations if r[played_field] > 0]
        if not eligible:
            print(f"{title}: no eligible rotation data.\n")
            return

        ranked = sorted(
            eligible,
            key=lambda r: (
                r[won_field] / r[played_field],
                r[played_field],
            ),
            reverse=True,
        )
        print(title)
        if len(ranked) <= 20:
            print(
                f"Ranked by points won while in this mode; all {len(ranked)} "
                "eligible rotations shown (top and bottom 10 may overlap)."
            )
            sections = [("", list(enumerate(ranked, 1)))]
        else:
            print("Ranked by points won while in this mode; showing top 10 and bottom 10.")
            sections = [
                ("TOP 10", list(enumerate(ranked[:10], 1))),
                ("BOTTOM 10", list(enumerate(ranked[-10:], len(ranked) - 9))),
            ]

        for section, rows in sections:
            if section:
                print(f"\n{section}")
            print(f"{'Rank':<6} {'Played':>7} {'Won':>6} {'Win%':>7}  Rotation (pos1 → pos6)")
            for rank, rotation in rows:
                played = rotation[played_field]
                won = rotation[won_field]
                win_pct = won / played * 100
                lineup = " | ".join(
                    player_map.get(pid, pid[:8]) for pid in rotation["player_ids"]
                )
                print(f"{rank:<6} {played:>7} {won:>6} {win_pct:>6.1f}%  {lineup}")
        print()

    print_rotation_mode_table(
        f"SERVING ROTATIONS{f' - {team_name}' if team_name else ''}",
        "serve_points_played",
        "serve_points_won",
    )
    print_rotation_mode_table(
        f"RECEIVING ROTATIONS{f' - {team_name}' if team_name else ''}",
        "receive_points_played",
        "receive_points_won",
    )

    # Group rotations with the same six players regardless of court order.
    # The normalized score is weighted by rallies played in each rotation.
    lineup_stats: Dict[Tuple[str, ...], Dict[str, Any]] = defaultdict(
        lambda: {
            "points_played": 0,
            "points_won": 0,
            "norm_score_weighted_sum": 0.0,
            "rotation_count": 0,
        }
    )
    for rotation in rotations:
        lineup_key = tuple(sorted(set(rotation["player_ids"])))
        lineup_stats[lineup_key]["points_played"] += rotation["points_played"]
        lineup_stats[lineup_key]["points_won"] += rotation["points_won"]
        lineup_stats[lineup_key]["norm_score_weighted_sum"] += rotation[
            "norm_score_weighted_sum"
        ]
        lineup_stats[lineup_key]["rotation_count"] += 1

    ranked_lineups = sorted(
        lineup_stats.items(),
        key=lambda item: (
            item[1]["norm_score_weighted_sum"] / item[1]["points_played"]
            if item[1]["points_played"] else 0.0,
            item[1]["points_played"],
        ),
        reverse=True,
    )
    print(f"LINEUP COMBINATIONS{f' - {team_name}' if team_name else ''}")
    print("Same six players are grouped regardless of rotation order; score is weighted by rallies played.")
    print(f"{'Rank':<6} {'Weighted Norm':>14} {'Played':>8} {'Won':>7} {'Win%':>7} {'Rotations':>10}  Lineup")
    print("-" * 110)
    for rank, (lineup_key, stats) in enumerate(ranked_lineups[:10], 1):
        played = stats["points_played"]
        won = stats["points_won"]
        norm_score = stats["norm_score_weighted_sum"] / played if played else 0.0
        win_pct = won / played * 100 if played else 0.0
        lineup_names = sorted(
            (player_map.get(pid, pid[:8]) for pid in lineup_key),
            key=str.casefold,
        )
        print(
            f"{rank:<6} {norm_score:>14.3f} {played:>8} {won:>7} "
            f"{win_pct:>6.1f}% {stats['rotation_count']:>10}  {' | '.join(lineup_names)}"
        )
    print()
