#!/usr/bin/env python3
"""
Compute Spotify-Wrapped-style team statistics from Nevobo DWF matches and scoresheets,
and write the results to a JSON file (default: wrapped_stats.json).
"""

import argparse
import json
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_TEAM_ID = "ckl8h2x-hs-4"
DEFAULT_MATCHES_FILE = "orion_hs4_matches.json"
DEFAULT_SCORESHEETS_FILE = "orion_hs4_scoresheets.json"
DEFAULT_OUTPUT_FILE = "wrapped_stats.json"

# Approximate city-center coordinates for the current Eastern Netherlands season.
# Match references contain venue names and cities, but not venue coordinates.
CITY_COORDINATES = {
    "aalten": (51.925, 6.580),
    "doetinchem": (51.965, 6.288),
    "eefde": (52.166, 6.223),
    "groenlo": (52.043, 6.620),
    "lochem": (52.161, 6.411),
    "winterswijk": (51.972, 6.720),
}


def _parse_iso_timestamp(ts: Optional[str]) -> Optional[datetime]:
    """Parse an ISO-8601 timestamp string into a timezone-aware datetime."""
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def _format_duration(seconds: float) -> str:
    """Format a duration in seconds as e.g. '1h 12m 05s' or '18m 42s'."""
    total_sec = max(0, int(round(seconds)))
    hours, rem = divmod(total_sec, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}h {minutes:02d}m {secs:02d}s"
    return f"{minutes}m {secs:02d}s"


def _load_player_metadata_from_scoresheets(
    scoresheets_by_match: Dict[str, Dict[str, Any]],
    team_id: str,
    matches: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Dict[str, Any]]:
    """
    Extract player metadata (name, first, last, pasfoto picture, numbers) from
    scoresheet['match']['teams'] in the scoresheets JSON.
    """
    players_by_id: Dict[str, Dict[str, Any]] = {}
    match_objects = []
    for scoresheet in scoresheets_by_match.values():
        if isinstance(scoresheet, dict) and isinstance(scoresheet.get("match"), dict):
            match_objects.append(scoresheet["match"])
    for match in matches or []:
        detail = match.get("matchDetail")
        if isinstance(detail, dict):
            match_objects.append(detail)

    for match_obj in match_objects:
        if not isinstance(match_obj, dict):
            continue
        for team in match_obj.get("teams") or []:
            if team.get("id") != team_id:
                continue
            for p in team.get("players") or []:
                pid = p.get("id")
                if not pid:
                    continue
                person = p.get("person") or {}
                full_name = person.get("name") or " ".join(
                    part for part in (person.get("first"), person.get("last")) if part
                )
                entry = players_by_id.setdefault(
                    pid,
                    {
                        "id": pid,
                        "name": full_name or pid[:8],
                        "first": person.get("first"),
                        "last": person.get("last"),
                        "pasfoto": person.get("picture"),
                        "numbers": set(),
                        "is_libero": bool(p.get("isLibero")),
                        "has_played": p.get("hasPlayed"),
                    },
                )
                if person.get("name") and entry["name"] == pid[:8]:
                    entry["name"] = person["name"]
                if not entry.get("pasfoto") and person.get("picture"):
                    entry["pasfoto"] = person["picture"]
                if p.get("isLibero"):
                    entry["is_libero"] = True
                if p.get("hasPlayed") is not None:
                    entry["has_played"] = p.get("hasPlayed")
                num = p.get("number")
                if num is not None:
                    entry["numbers"].add(num)

    return players_by_id


def _format_score(our_pts: int, opp_pts: int) -> str:
    """Format a score from our team's perspective as 'our-opp'."""
    return f"{our_pts}-{opp_pts}"


def _get_player_key(pid: str, player_meta: Dict[str, Dict[str, Any]]) -> str:
    """
    Return a canonical key for a player.
    Because Nevobo assigns a new Player UUID per match, players with a known name
    are grouped by normalized full name; unknown players fall back to their UUID.
    """
    meta = player_meta.get(pid, {})
    name = meta.get("name")
    if name and name != pid[:8]:
        return f"name:{' '.join(name.split()).lower()}"
    return f"id:{pid}"


def _build_canonical_player_meta(
    player_meta: Dict[str, Dict[str, Any]],
) -> Dict[str, Dict[str, Any]]:
    """Merge per-match player metadata entries that share the same player name."""
    merged: Dict[str, Dict[str, Any]] = {}
    for pid, meta in player_meta.items():
        pkey = _get_player_key(pid, player_meta)
        entry = merged.setdefault(
            pkey,
            {
                "id": meta.get("id") or pid,
                "ids": [],
                "name": meta.get("name") or pid[:8],
                "pasfoto": meta.get("pasfoto"),
                "numbers": set(),
                "is_libero": bool(meta.get("is_libero")),
            },
        )
        if pid not in entry["ids"]:
            entry["ids"].append(pid)
        if not entry.get("pasfoto") and meta.get("pasfoto"):
            entry["pasfoto"] = meta.get("pasfoto")
        if meta.get("is_libero"):
            entry["is_libero"] = True
        for num in meta.get("numbers") or ():
            entry["numbers"].add(num)
    return merged


def _build_player_summary(
    pid: str,
    player_meta: Dict[str, Dict[str, Any]],
    canonical_meta: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """Return a JSON-serializable summary dict for a player."""
    pkey = _get_player_key(pid, player_meta)
    meta = canonical_meta.get(pkey, player_meta.get(pid, {}))
    return {
        "id": meta.get("id") or pid,
        "name": meta.get("name") or pid[:8],
        "pasfoto": meta.get("pasfoto"),
    }


def _get_match_detail(
    match: Dict[str, Any], scoresheet: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Return the best available roster-bearing match object."""
    detail = match.get("matchDetail")
    if isinstance(detail, dict):
        return detail
    detail = (scoresheet or {}).get("match")
    return detail if isinstance(detail, dict) else {}


def _get_played_player_ids(match_detail: Dict[str, Any], team_id: str) -> List[str]:
    """Return roster IDs marked as having appeared in this match."""
    team = next(
        (t for t in match_detail.get("teams") or [] if t.get("id") == team_id),
        None,
    )
    if not team:
        return []
    played_ids = []
    for player in team.get("players") or []:
        player_id = player.get("id")
        played = player.get("hasPlayed")
        if player_id and played not in (None, "NONE", False):
            played_ids.append(player_id)
    return played_ids


def _get_reference_set_score(match: Dict[str, Any]) -> Optional[Tuple[int, int, Optional[int]]]:
    """Get a known final set score from a scoresheet reference when the sheet is absent."""
    closed_refs = [
        sheet for sheet in match.get("scoresheets") or []
        if not sheet.get("isDemo")
        and not sheet.get("isAborted")
        and sheet.get("status") == "CLOSED"
    ]
    if not closed_refs:
        return None
    ref = max(closed_refs, key=lambda sheet: sheet.get("createdAt") or "")
    points = ref.get("currentSetScore")
    if (
        not isinstance(points, list)
        or len(points) < 2
        or not all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in points[:2])
    ):
        return None
    set_number = ref.get("currentSet")
    return int(points[0]), int(points[1]), int(set_number) if isinstance(set_number, (int, float)) else None


def _build_played_locations(matches: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Group played matches by city and attach approximate city-center coordinates."""
    grouped: Dict[str, Dict[str, Any]] = {}
    for match in matches:
        location = match.get("location") or {}
        city = (location.get("city") or "").strip()
        if not city:
            continue
        key = " ".join(city.casefold().split())
        entry = grouped.setdefault(
            key,
            {
                "city": city,
                "latitude": None,
                "longitude": None,
                "match_count": 0,
                "venues": [],
            },
        )
        entry["match_count"] += 1
        venue = (location.get("name") or "").strip()
        if venue and venue not in entry["venues"]:
            entry["venues"].append(venue)
        coordinates = CITY_COORDINATES.get(key)
        if coordinates:
            entry["latitude"], entry["longitude"] = coordinates
    return sorted(grouped.values(), key=lambda item: (-item["match_count"], item["city"].casefold()))


def compute_wrapped_stats(
    matches: List[Dict[str, Any]],
    scoresheets_by_match: Dict[str, Dict[str, Any]],
    team_id: str = DEFAULT_TEAM_ID,
    player_meta: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Compute all Wrapped statistics from matches and their scoresheets.
    """
    source_player_meta = _load_player_metadata_from_scoresheets(
        scoresheets_by_match, team_id, matches
    )
    if player_meta is None:
        player_meta = source_player_meta
    else:
        player_meta = {pid: dict(meta) for pid, meta in player_meta.items()}
        for pid, source in source_player_meta.items():
            if pid not in player_meta:
                player_meta[pid] = source
                continue
            target = player_meta[pid]
            for key in ("name", "first", "last", "pasfoto", "is_libero", "has_played"):
                if target.get(key) in (None, "") and source.get(key) not in (None, ""):
                    target[key] = source[key]
            target["numbers"] = set(target.get("numbers") or ()) | set(source.get("numbers") or ())

    canonical_meta = _build_canonical_player_meta(player_meta)
    matches_by_id = {m["id"]: m for m in matches if m.get("id")}

    # 1. Team info + logo
    team_info: Dict[str, Any] = {"id": team_id, "name": team_id, "clubCode": None, "logo": None}
    for m in matches:
        for t in m.get("teams") or []:
            if t.get("id") == team_id:
                team_info = {
                    "id": t.get("id"),
                    "name": t.get("name"),
                    "clubCode": t.get("clubCode"),
                    "logo": t.get("logo"),
                }
                break
        if team_info.get("logo"):
            break

    # Accumulators
    total_points_played = 0
    total_points_won = 0
    total_points_lost = 0
    total_court_time_seconds = 0.0
    match_durations: List[Dict[str, Any]] = []
    match_rally_point_counts: Dict[str, int] = defaultdict(int)

    player_points_played: Dict[str, int] = defaultdict(int)
    player_sets_played: Dict[str, int] = defaultdict(int)
    player_matches_played: Dict[str, set] = defaultdict(set)
    player_serves_total: Dict[str, int] = defaultdict(int)
    player_serves_won: Dict[str, int] = defaultdict(int)
    rally_point_matches: set = set()
    fallback_point_matches: set = set()
    fallback_point_sets = 0
    point_score_fallbacks: List[Dict[str, Any]] = []
    finished_team_matches = []
    match_wins = 0
    match_losses = 0
    sets_won = 0
    sets_lost = 0

    for match in matches:
        teams = match.get("teams") or []
        our_idx = next((i for i, t in enumerate(teams) if t.get("id") == team_id), -1)
        result = match.get("result")
        is_finished = match.get("status") == "FINISHED" or (
            match.get("status") is None and isinstance(result, list) and len(result) == 2
        )
        if not is_finished or our_idx < 0 or len(teams) < 2:
            continue
        finished_team_matches.append(match)
        if isinstance(result, list) and len(result) >= 2:
            our_sets = result[our_idx]
            opp_sets = result[1 - our_idx]
            if isinstance(our_sets, (int, float)) and isinstance(opp_sets, (int, float)):
                sets_won += int(our_sets)
                sets_lost += int(opp_sets)
                if our_sets > opp_sets:
                    match_wins += 1
                else:
                    match_losses += 1

    serve_streaks: List[Dict[str, Any]] = []
    losing_streaks: List[Dict[str, Any]] = []
    set_summaries: List[Dict[str, Any]] = []
    opponent_images: List[str] = []
    seen_opponent_images: set = set()

    for match_id, scoresheet in scoresheets_by_match.items():
        match = matches_by_id.get(match_id)
        if not match:
            continue

        teams = match.get("teams") or []
        our_idx = next((i for i, t in enumerate(teams) if t.get("id") == team_id), -1)
        if our_idx < 0 or len(teams) < 2:
            continue
        opp_idx = 1 - our_idx
        opponent_name = teams[opp_idx].get("name", "Unknown")
        match_ref = match.get("reference") or match_id[:8]
        match_date = match.get("timestamp")

        match_first_point_ts: Optional[datetime] = None
        match_last_point_ts: Optional[datetime] = None

        # Include liberos who played in this match (they are not in startLineUp/substitutions)
        match_detail = _get_match_detail(match, scoresheet)
        for team in match_detail.get("teams") or []:
            if team.get("id") != team_id:
                for opp_person_holder in (team.get("players") or []) + (team.get("teamOfficials") or []):
                    pic = (opp_person_holder.get("person") or {}).get("picture")
                    if pic and pic not in seen_opponent_images:
                        seen_opponent_images.add(pic)
                        opponent_images.append(pic)
                continue
            for p in team.get("players") or []:
                pid = p.get("id")
                if pid and p.get("isLibero") and p.get("hasPlayed") not in (None, "NONE"):
                    pkey = _get_player_key(pid, player_meta)
                    player_matches_played[pkey].add(match_id)
                    player_sets_played.setdefault(pkey, 0)

        for set_num, set_data in enumerate(scoresheet.get("sets") or [], start=1):
            log_entries = set_data.get("logEntries") or []
            point_entries = [
                e for e in log_entries
                if not e.get("isReverted") and e.get("type") == "SET_SCORE_POINT"
            ]
            if not point_entries:
                final_pts = set_data.get("points") or []
                if (
                    len(final_pts) >= 2
                    and all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in final_pts[:2])
                ):
                    our_pts = int(final_pts[our_idx])
                    opp_pts = int(final_pts[opp_idx])
                    points_in_set = our_pts + opp_pts
                    if points_in_set > 0:
                        total_points_played += points_in_set
                        total_points_won += our_pts
                        total_points_lost += opp_pts
                        fallback_point_matches.add(match_id)
                        fallback_point_sets += 1
                        point_score_fallbacks.append({
                            "match_id": match_id,
                            "match_reference": match_ref,
                            "set_number": set_num,
                            "score": _format_score(our_pts, opp_pts),
                            "source": "scoresheet_set_score",
                        })
                        for pid in _get_played_player_ids(match_detail, team_id):
                            pkey = _get_player_key(pid, player_meta)
                            player_points_played[pkey] += points_in_set
                            player_matches_played[pkey].add(match_id)
                continue

            start_lineup = set_data.get("startLineUp") or []
            if len(start_lineup) <= our_idx:
                for entry in point_entries:
                    if entry.get("teamId") == team_id:
                        total_points_won += 1
                    else:
                        total_points_lost += 1
                    total_points_played += 1
                    match_rally_point_counts[match_id] += 1
                    rally_point_matches.add(match_id)
                    for pid in _get_played_player_ids(match_detail, team_id):
                        pkey = _get_player_key(pid, player_meta)
                        player_points_played[pkey] += 1
                        player_matches_played[pkey].add(match_id)
                continue

            on_court = list(start_lineup[our_idx])
            if not on_court:
                for entry in point_entries:
                    if entry.get("teamId") == team_id:
                        total_points_won += 1
                    else:
                        total_points_lost += 1
                    total_points_played += 1
                    match_rally_point_counts[match_id] += 1
                    rally_point_matches.add(match_id)
                    for pid in _get_played_player_ids(match_detail, team_id):
                        pkey = _get_player_key(pid, player_meta)
                        player_points_played[pkey] += 1
                        player_matches_played[pkey].add(match_id)
                continue

            # Track players who started this set
            set_participants = set(on_court)

            set_first_ts: Optional[datetime] = None
            set_last_ts: Optional[datetime] = None

            # Streak & comeback/choke trackers for this set
            cur_serve_player: Optional[str] = None
            cur_serve_streak = 0
            cur_serve_from: Optional[Tuple[int, int]] = None
            cur_serve_to: Optional[Tuple[int, int]] = None

            cur_lose_streak = 0
            cur_lose_from: Optional[Tuple[int, int]] = None
            cur_lose_to: Optional[Tuple[int, int]] = None

            max_deficit = 0
            max_deficit_score: Optional[Tuple[int, int]] = None
            max_lead = 0
            max_lead_score: Optional[Tuple[int, int]] = None

            # Replay all non-reverted log entries in chronological order
            for entry in log_entries:
                if entry.get("isReverted"):
                    continue

                etype = entry.get("type")

                if etype == "SET_SUBSTITUTION":
                    raw = entry.get("serializedEvent")
                    if raw:
                        try:
                            ev = json.loads(raw)
                        except ValueError:
                            ev = {}
                        p_in = ev.get("playerInId")
                        p_out = ev.get("playerOutId")
                        if p_out in on_court and p_in:
                            idx = on_court.index(p_out)
                            on_court[idx] = p_in
                            set_participants.add(p_in)
                    continue

                if etype != "SET_SCORE_POINT":
                    continue

                pts = entry.get("points") or [0, 0]
                if len(pts) < 2:
                    continue

                our_pts = pts[our_idx]
                opp_pts = pts[opp_idx]
                scoring_team_id = entry.get("teamId")
                we_scored = scoring_team_id == team_id

                our_before = our_pts - 1 if we_scored else our_pts
                opp_before = opp_pts if we_scored else opp_pts - 1

                # Timestamps
                ts = _parse_iso_timestamp(entry.get("timestamp"))
                if ts:
                    if set_first_ts is None or ts < set_first_ts:
                        set_first_ts = ts
                    if set_last_ts is None or ts > set_last_ts:
                        set_last_ts = ts
                    if match_first_point_ts is None or ts < match_first_point_ts:
                        match_first_point_ts = ts
                    if match_last_point_ts is None or ts > match_last_point_ts:
                        match_last_point_ts = ts

                # Global & player point counts
                total_points_played += 1
                match_rally_point_counts[match_id] += 1
                if we_scored:
                    total_points_won += 1
                else:
                    total_points_lost += 1
                rally_point_matches.add(match_id)

                for pid in on_court:
                    player_points_played[_get_player_key(pid, player_meta)] += 1

                # Track max deficit & max lead during the set
                deficit = opp_pts - our_pts
                if deficit > max_deficit:
                    max_deficit = deficit
                    max_deficit_score = (our_pts, opp_pts)

                lead = our_pts - opp_pts
                if lead > max_lead:
                    max_lead = lead
                    max_lead_score = (our_pts, opp_pts)

                # Serve streak & serve win-% tracking (for our team's servers)
                server_id = entry.get("servingPlayerId")
                server_is_ours = server_id in set_participants or server_id in player_meta
                if server_id and server_is_ours:
                    server_key = _get_player_key(server_id, player_meta)
                    player_serves_total[server_key] += 1
                    if we_scored:
                        player_serves_won[server_key] += 1
                if we_scored and server_id and server_is_ours:
                    if cur_serve_player == server_id:
                        cur_serve_streak += 1
                        cur_serve_to = (our_pts, opp_pts)
                    else:
                        if cur_serve_player and cur_serve_streak > 0:
                            serve_streaks.append({
                                "player": _build_player_summary(cur_serve_player, player_meta, canonical_meta),
                                "streak": cur_serve_streak,
                                "match_id": match_id,
                                "match_reference": match_ref,
                                "opponent": opponent_name,
                                "date": match_date,
                                "set_number": set_num,
                                "score_from": _format_score(*cur_serve_from),
                                "score_to": _format_score(*cur_serve_to),
                            })
                        cur_serve_player = server_id
                        cur_serve_streak = 1
                        cur_serve_from = (our_before, opp_before)
                        cur_serve_to = (our_pts, opp_pts)
                else:
                    if cur_serve_player and cur_serve_streak > 0:
                        serve_streaks.append({
                            "player": _build_player_summary(cur_serve_player, player_meta, canonical_meta),
                            "streak": cur_serve_streak,
                            "match_id": match_id,
                            "match_reference": match_ref,
                            "opponent": opponent_name,
                            "date": match_date,
                            "set_number": set_num,
                            "score_from": _format_score(*cur_serve_from),
                            "score_to": _format_score(*cur_serve_to),
                        })
                    cur_serve_player = None
                    cur_serve_streak = 0
                    cur_serve_from = None
                    cur_serve_to = None

                # Losing streak tracking
                if not we_scored:
                    if cur_lose_streak == 0:
                        cur_lose_from = (our_before, opp_before)
                    cur_lose_streak += 1
                    cur_lose_to = (our_pts, opp_pts)
                else:
                    if cur_lose_streak > 0:
                        losing_streaks.append({
                            "streak": cur_lose_streak,
                            "match_id": match_id,
                            "match_reference": match_ref,
                            "opponent": opponent_name,
                            "date": match_date,
                            "set_number": set_num,
                            "score_from": _format_score(*cur_lose_from),
                            "score_to": _format_score(*cur_lose_to),
                        })
                    cur_lose_streak = 0
                    cur_lose_from = None
                    cur_lose_to = None

            # Flush any open streaks at end of set
            if cur_serve_player and cur_serve_streak > 0:
                serve_streaks.append({
                    "player": _build_player_summary(cur_serve_player, player_meta, canonical_meta),
                    "streak": cur_serve_streak,
                    "match_id": match_id,
                    "match_reference": match_ref,
                    "opponent": opponent_name,
                    "date": match_date,
                    "set_number": set_num,
                    "score_from": _format_score(*cur_serve_from),
                    "score_to": _format_score(*cur_serve_to),
                })

            if cur_lose_streak > 0:
                losing_streaks.append({
                    "streak": cur_lose_streak,
                    "match_id": match_id,
                    "match_reference": match_ref,
                    "opponent": opponent_name,
                    "date": match_date,
                    "set_number": set_num,
                    "score_from": _format_score(*cur_lose_from),
                    "score_to": _format_score(*cur_lose_to),
                })

            for pkey in {_get_player_key(pid, player_meta) for pid in set_participants}:
                player_sets_played[pkey] += 1
                player_matches_played[pkey].add(match_id)

            final_pts = set_data.get("points") or [0, 0]
            our_final = final_pts[our_idx]
            opp_final = final_pts[opp_idx]
            duration_sec = (
                (set_last_ts - set_first_ts).total_seconds()
                if set_first_ts and set_last_ts
                else None
            )
            set_points_played = our_final + opp_final
            set_points_per_minute = (
                round(set_points_played / (duration_sec / 60), 2)
                if duration_sec and duration_sec > 0 else None
            )

            set_players_by_key: Dict[str, Dict[str, Any]] = {}
            for pid in set_participants:
                pkey = _get_player_key(pid, player_meta)
                if pkey not in set_players_by_key:
                    set_players_by_key[pkey] = _build_player_summary(pid, player_meta, canonical_meta)
            set_players = sorted(set_players_by_key.values(), key=lambda x: x["name"])

            set_summaries.append({
                "match_id": match_id,
                "match_reference": match_ref,
                "opponent": opponent_name,
                "date": match_date,
                "set_number": set_num,
                "our_points": our_final,
                "opponent_points": opp_final,
                "point_diff": our_final - opp_final,
                "score": _format_score(our_final, opp_final),
                "won": our_final > opp_final,
                "players": set_players,
                "max_deficit": max_deficit,
                "max_deficit_score": _format_score(*max_deficit_score) if max_deficit_score else None,
                "max_lead": max_lead,
                "max_lead_score": _format_score(*max_lead_score) if max_lead_score else None,
                "duration_seconds": round(duration_sec, 1) if duration_sec is not None else None,
                "duration_formatted": _format_duration(duration_sec) if duration_sec is not None else None,
                "points_played": set_points_played,
                "points_per_minute": set_points_per_minute,
            })

        if match_first_point_ts and match_last_point_ts:
            match_sec = (match_last_point_ts - match_first_point_ts).total_seconds()
            total_court_time_seconds += match_sec
            match_result = match.get("result") or []
            match_score = (
                _format_score(int(match_result[our_idx]), int(match_result[opp_idx]))
                if len(match_result) >= 2 else None
            )
            match_durations.append({
                "match_id": match_id,
                "match_reference": match_ref,
                "opponent": opponent_name,
                "date": match_date,
                "score": match_score,
                "duration_seconds": round(match_sec, 1),
                "duration_formatted": _format_duration(match_sec),
                "duration_source": "scoresheet_timestamps",
            })

    # Estimate played time for finished matches without usable scoresheet timings
    # using the average measured duration from the other matches.
    measured_match_ids = {match["match_id"] for match in match_durations}
    matches_without_timing = [
        match for match in finished_team_matches
        if match.get("id") and match.get("id") not in measured_match_ids
    ]
    estimated_match_durations: List[Dict[str, Any]] = []
    average_match_seconds = (
        total_court_time_seconds / len(match_durations)
        if match_durations else 0.0
    )
    if average_match_seconds > 0:
        for match in matches_without_timing:
            teams = match.get("teams") or []
            our_idx = next((i for i, t in enumerate(teams) if t.get("id") == team_id), -1)
            if our_idx < 0 or len(teams) < 2:
                continue
            result = match.get("result") or []
            match_score = (
                _format_score(int(result[our_idx]), int(result[1 - our_idx]))
                if len(result) >= 2 else None
            )
            estimated_match_durations.append({
                "match_id": match.get("id"),
                "match_reference": match.get("reference") or match.get("id", "")[:8],
                "opponent": teams[1 - our_idx].get("name", "Unknown"),
                "date": match.get("timestamp"),
                "score": match_score,
                "duration_seconds": round(average_match_seconds, 1),
                "duration_formatted": _format_duration(average_match_seconds),
                "duration_source": "average_estimate",
            })
        total_court_time_seconds += average_match_seconds * len(estimated_match_durations)
    all_match_time_records = sorted(
        [*match_durations, *estimated_match_durations],
        key=lambda match: match.get("date") or "",
    )

    # A match reference may still contain the final set score when its full
    # scoresheet could not be fetched. This is only one known set, so include
    # those points as a partial fallback and credit them to every roster player
    # marked as having played in the match.
    for match in finished_team_matches:
        match_id = match.get("id")
        if not match_id or match_id in rally_point_matches or match_id in fallback_point_matches:
            continue
        teams = match.get("teams") or []
        our_idx = next((i for i, t in enumerate(teams) if t.get("id") == team_id), -1)
        if our_idx < 0 or len(teams) < 2:
            continue
        known_score = _get_reference_set_score(match)
        if known_score is None:
            continue
        first_pts, second_pts, set_num = known_score
        our_pts, opp_pts = (first_pts, second_pts) if our_idx == 0 else (second_pts, first_pts)
        points_in_set = our_pts + opp_pts
        total_points_played += points_in_set
        total_points_won += our_pts
        total_points_lost += opp_pts
        fallback_point_matches.add(match_id)
        fallback_point_sets += 1
        match_ref = match.get("reference") or match_id[:8]
        point_score_fallbacks.append({
            "match_id": match_id,
            "match_reference": match_ref,
            "set_number": set_num,
            "score": _format_score(our_pts, opp_pts),
            "source": "match_reference_current_set",
        })

        match_detail = _get_match_detail(match, scoresheets_by_match.get(match_id))
        for opponent in teams:
            if opponent.get("id") == team_id:
                continue
            opponent_detail = next(
                (t for t in match_detail.get("teams") or [] if t.get("id") == opponent.get("id")),
                {},
            )
            for holder in (opponent_detail.get("players") or []) + (opponent_detail.get("teamOfficials") or []):
                picture = (holder.get("person") or {}).get("picture")
                if picture and picture not in seen_opponent_images:
                    seen_opponent_images.add(picture)
                    opponent_images.append(picture)

        for pid in _get_played_player_ids(match_detail, team_id):
            pkey = _get_player_key(pid, player_meta)
            player_points_played[pkey] += points_in_set
            player_matches_played[pkey].add(match_id)

    # Players that played for the team + pasfoto + numbers
    all_played_keys = sorted(
        set(player_sets_played) | set(player_matches_played) | set(player_points_played),
        key=lambda pkey: (-player_points_played[pkey], (canonical_meta.get(pkey, {}).get("name") or pkey)),
    )
    players_played = []
    for pkey in all_played_keys:
        meta = canonical_meta.get(pkey, {})
        fallback_id = pkey.split(":", 1)[1] if ":" in pkey else pkey
        players_played.append({
            "id": meta.get("id") or fallback_id,
            "name": meta.get("name") or fallback_id[:8],
            "pasfoto": meta.get("pasfoto"),
            "numbers": sorted(meta.get("numbers") or []),
            "is_libero": bool(meta.get("is_libero")),
            "matches_played": len(player_matches_played[pkey]),
            "sets_played": player_sets_played[pkey],
            "points_played": player_points_played[pkey],
        })

    most_points_played = [
        {
            "id": p["id"],
            "name": p["name"],
            "pasfoto": p["pasfoto"],
            "points_played": p["points_played"],
        }
        for p in players_played
    ]

    # Best servers (% of points won with them at serve; require >= 10 serves when available)
    min_serves = 10 if any(v >= 10 for v in player_serves_total.values()) else 1
    best_servers = []
    for pkey, total_serves in player_serves_total.items():
        if total_serves < min_serves:
            continue
        won_serves = player_serves_won[pkey]
        win_pct = round((won_serves / total_serves) * 100, 1)
        meta = canonical_meta.get(pkey, {})
        fallback_id = pkey.split(":", 1)[1] if ":" in pkey else pkey
        best_servers.append({
            "id": meta.get("id") or fallback_id,
            "name": meta.get("name") or fallback_id[:8],
            "pasfoto": meta.get("pasfoto"),
            "serves_total": total_serves,
            "serves_won": won_serves,
            "win_pct": win_pct,
        })
    best_servers.sort(key=lambda x: (-x["win_pct"], -x["serves_won"], -x["serves_total"], x["name"]))

    serve_streaks.sort(key=lambda x: (-x["streak"], x.get("date") or ""))
    losing_streaks.sort(key=lambda x: (-x["streak"], x.get("date") or ""))

    best_set = max(set_summaries, key=lambda s: (s["point_diff"], s["our_points"]), default=None)
    worst_set = min(set_summaries, key=lambda s: (s["point_diff"], s["our_points"]), default=None)

    won_sets_with_deficit = [s for s in set_summaries if s["won"] and s["max_deficit"] > 0]
    biggest_comeback = max(won_sets_with_deficit, key=lambda s: s["max_deficit"], default=None)

    lost_sets_with_lead = [s for s in set_summaries if not s["won"] and s["max_lead"] > 0]
    biggest_choke = max(lost_sets_with_lead, key=lambda s: s["max_lead"], default=None)

    timed_sets = [s for s in set_summaries if s["duration_seconds"] is not None]
    fastest_set = min(timed_sets, key=lambda s: s["duration_seconds"], default=None)
    longest_set = max(timed_sets, key=lambda s: s["duration_seconds"], default=None)
    tempo_sets = [s for s in set_summaries if s.get("points_per_minute") is not None]
    highest_tempo_set = max(tempo_sets, key=lambda s: s["points_per_minute"], default=None)
    lowest_tempo_set = min(tempo_sets, key=lambda s: s["points_per_minute"], default=None)
    longest_match = max(match_durations, key=lambda m: m["duration_seconds"], default=None)
    shortest_match = min(match_durations, key=lambda m: m["duration_seconds"], default=None)

    finished_match_ids = {m.get("id") for m in finished_team_matches if m.get("id")}
    match_dates = sorted({
        parsed.date().isoformat()
        for match in finished_team_matches
        if (parsed := _parse_iso_timestamp(match.get("timestamp"))) is not None
    })
    matches_with_point_data = rally_point_matches | fallback_point_matches
    score_data_coverage = {
        "total_finished_matches": len(finished_match_ids),
        "matches_with_rally_logs": len(rally_point_matches),
        "matches_with_fallback_scores": len(fallback_point_matches),
        "matches_without_point_scores": len(finished_match_ids - matches_with_point_data),
        "fallback_sets": fallback_point_sets,
        "fallback_details": point_score_fallbacks,
    }

    return {
        "team": team_info,
        "matches_analyzed": len(finished_match_ids or {d["match_id"] for d in match_durations}),
        "match_dates": match_dates,
        "match_results": {
            "matches_played": len(finished_match_ids),
            "wins": match_wins,
            "losses": match_losses,
            "win_pct": round(match_wins / (match_wins + match_losses) * 100, 1)
            if match_wins + match_losses else 0.0,
            "sets_won": sets_won,
            "sets_lost": sets_lost,
        },
        "played_locations": _build_played_locations(finished_team_matches),
        "score_data_coverage": score_data_coverage,
        "players_played": players_played,
        "opponent_images": opponent_images,
        "total_points_played": total_points_played,
        "total_points_won": total_points_won,
        "total_points_lost": total_points_lost,
        "total_time_on_court": {
            "seconds": round(total_court_time_seconds, 1),
            "formatted": _format_duration(total_court_time_seconds),
            "average_match_seconds": round(average_match_seconds, 1) if match_durations else None,
            "estimated_match_count": len(estimated_match_durations),
            "per_match": all_match_time_records,
        },
        "most_points_played": most_points_played,
        "best_servers": best_servers,
        "top_5_longest_serve_streaks": serve_streaks[:5],
        "top_5_longest_losing_streaks": losing_streaks[:5],
        "best_set_of_season": best_set,
        "worst_set_of_season": worst_set,
        "biggest_comeback": biggest_comeback,
        "biggest_choke": biggest_choke,
        "fastest_set": fastest_set,
        "longest_set": longest_set,
        "highest_tempo_set": highest_tempo_set,
        "lowest_tempo_set": lowest_tempo_set,
        "longest_match": longest_match,
        "shortest_match": shortest_match,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compute Wrapped statistics from matches and scoresheets JSON files."
    )
    parser.add_argument("--matches", default=DEFAULT_MATCHES_FILE, help="Matches JSON file")
    parser.add_argument("--scoresheets", default=DEFAULT_SCORESHEETS_FILE, help="Scoresheets JSON file")
    parser.add_argument("--team-id", default=DEFAULT_TEAM_ID, help=f"Team ID (default: {DEFAULT_TEAM_ID})")
    parser.add_argument("-o", "--output", default=DEFAULT_OUTPUT_FILE, help=f"Output JSON file (default: {DEFAULT_OUTPUT_FILE})")
    args = parser.parse_args()

    with open(args.matches, "r", encoding="utf-8") as f:
        matches = json.load(f)

    with open(args.scoresheets, "r", encoding="utf-8") as f:
        scoresheets_by_match = json.load(f)

    wrapped = compute_wrapped_stats(
        matches=matches,
        scoresheets_by_match=scoresheets_by_match,
        team_id=args.team_id,
    )

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(wrapped, f, indent=2)

    print(f"[✓] Wrapped stats computed for {wrapped['team']['name']} ({wrapped['matches_analyzed']} match(es))")
    print(f"[✓] Saved to {args.output}")


if __name__ == "__main__":
    main()
