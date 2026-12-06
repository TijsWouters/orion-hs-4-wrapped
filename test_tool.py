"""
Tests for Nevobo Client and Analysis Tool
"""

import unittest
from unittest.mock import MagicMock, patch

from nevobo_client import (
    NevoboClient,
    NevoboAuthenticationError,
    NevoboGraphQLError,
    strip_club_name,
)
from match_analysis import (
    analyze_team,
    format_match_row,
    get_teams,
    get_short_team_name,
    resolve_team_choice,
    sort_teams,
    analyze_rotations,
    _pick_official_scoresheet,
    _find_team_index_in_match,
    _build_player_map,
    _replay_set_rotations,
)
from compute_wrapped import compute_wrapped_stats


class TestClubStrippingAndTeamChoice(unittest.TestCase):
    def setUp(self):
        self.teams = [
            {"id": "ckl8h2x-dr-1", "clubCode": "ckl8h2x", "name": "Rensa Family Orion DR 1"},
            {"id": "ckl8h2x-dr-2", "clubCode": "ckl8h2x", "name": "Rensa Family Orion DR 2"},
            {"id": "ckl8h2x-hs-5", "clubCode": "ckl8h2x", "name": "Rensa Family Orion HS 5"},
            {"id": "ckl8h2x-xc-1", "clubCode": "ckl8h2x", "name": "Rensa Family Orion XC 1"},
        ]
        self.club_names = ["Rensa Family Orion"]

    def test_strip_club_name(self):
        self.assertEqual(strip_club_name("Rensa Family Orion HS 5", self.club_names), "HS 5")
        self.assertEqual(strip_club_name("Rensa Family Orion DR 1", self.club_names), "DR 1")
        self.assertEqual(strip_club_name("Avior HS 1", ["Avior"]), "HS 1")

    def test_strip_common_prefix_fallback(self):
        all_names = [t["name"] for t in self.teams]
        self.assertEqual(strip_club_name("Rensa Family Orion HS 5", None, all_names), "HS 5")

    def test_get_short_team_name(self):
        short = get_short_team_name(self.teams[2], self.club_names)
        self.assertEqual(short, "HS 5")

    def test_resolve_team_choice_by_index(self):
        matched = resolve_team_choice(self.teams, "3", self.club_names)
        self.assertIsNotNone(matched)
        self.assertEqual(matched["id"], "ckl8h2x-hs-5")

    def test_resolve_team_choice_by_short_name(self):
        matched = resolve_team_choice(self.teams, "HS 5", self.club_names)
        self.assertIsNotNone(matched)
        self.assertEqual(matched["id"], "ckl8h2x-hs-5")

        matched2 = resolve_team_choice(self.teams, "hs5", self.club_names)
        self.assertIsNotNone(matched2)
        self.assertEqual(matched2["id"], "ckl8h2x-hs-5")

    def test_sort_teams(self):
        unsorted_teams = [
            {"id": "3", "name": "Orion HS 10"},
            {"id": "1", "name": "Orion HS 2"},
            {"id": "2", "name": "Orion HS 1"},
            {"id": "4", "name": "Orion DR 1"},
        ]
        sorted_list = sort_teams(unsorted_teams, ["Orion"])
        sorted_names = [t["name"] for t in sorted_list]
        self.assertEqual(
            sorted_names,
            ["Orion DR 1", "Orion HS 1", "Orion HS 2", "Orion HS 10"],
        )

    def test_resolve_team_choice_by_id(self):
        matched = resolve_team_choice(self.teams, "ckl8h2x-hs-5", self.club_names)
        self.assertIsNotNone(matched)
        self.assertEqual(matched["name"], "Rensa Family Orion HS 5")


class TestMatchAnalysis(unittest.TestCase):
    def setUp(self):
        self.sample_matches = [
            {
                "id": "match-1",
                "reference": "H1A-AA",
                "status": "FINISHED",
                "timestamp": "2026-11-05T19:30:00.000Z",
                "location": {"name": "Hall 1", "city": "City A"},
                "court": "1",
                "teams": [
                    {"name": "Orion HS 1", "clubCode": "orion"},
                    {"name": "Opponent HS 1", "clubCode": "opp"},
                ],
                "result": [3, 1],
            },
            {
                "id": "match-2",
                "reference": "H1A-AB",
                "status": "FINISHED",
                "timestamp": "2026-11-06T19:30:00.000Z",
                "location": {"name": "Hall 2", "city": "City B"},
                "court": "2",
                "teams": [
                    {"name": "Opponent HS 2", "clubCode": "opp2"},
                    {"name": "Orion HS 1", "clubCode": "orion"},
                ],
                "result": [3, 2],
            },
            {
                "id": "match-3",
                "reference": "H1A-AC",
                "status": "PLANNED",
                "timestamp": "2026-11-12T19:30:00.000Z",
                "location": {"name": "Hall 1", "city": "City A"},
                "court": "1",
                "teams": [
                    {"name": "Orion HS 1", "clubCode": "orion"},
                    {"name": "Other Team", "clubCode": "other"},
                ],
                "result": None,
            },
        ]

    def test_get_teams(self):
        home, away = get_teams(self.sample_matches[0])
        self.assertEqual(home, "Orion HS 1")
        self.assertEqual(away, "Opponent HS 1")

    def test_analyze_team_stats(self):
        stats = analyze_team(self.sample_matches, "Orion")
        self.assertEqual(stats["total_matches"], 3)
        self.assertEqual(stats["played"], 2)
        self.assertEqual(stats["wins"], 1)
        self.assertEqual(stats["losses"], 1)
        self.assertEqual(stats["sets_won"], 5)
        self.assertEqual(stats["sets_lost"], 4)
        self.assertEqual(stats["upcoming"], 1)

    def test_format_match_row(self):
        row = format_match_row(self.sample_matches[0])
        self.assertIn("H1A-AA", row)
        self.assertIn("Orion HS 1", row)
        self.assertIn("3 - 1", row)


class TestNevoboClient(unittest.TestCase):
    def test_jwt_user_info_extraction(self):
        client = NevoboClient()
        test_id_token = (
            "eyJhbGciOiJSUzI1NiJ9."
            "eyJuYW1lIjoiVGVzdCBQbGF5ZXIiLCJzdWIiOiIxMjM0NSIsImh0dHBzOi8vbG9naW4ubmV2b2JvLm5sL3JlbGF0aWVjb2RlIjoiQUJDMTIzIiwiaHR0cHM6Ly9sb2dpbi5uZXZvYm8ubmwvbGlkbWFhdHNjaGFwcGVuIjpbeyJ2ZXJlbmlnaW5nIjoiVGVzdCBDbHViIn1dfQ."
            "signature"
        )
        client.session.cookies.set("idToken", test_id_token, domain="dwf.nevobo.nl")
        client._extract_user_info()

        self.assertIsNotNone(client.user_info)
        self.assertEqual(client.user_info["name"], "Test Player")
        self.assertEqual(client.user_info["relation_code"], "ABC123")
        self.assertEqual(client.user_info["memberships"][0]["vereniging"], "Test Club")

    @patch("nevobo_client.requests.Session.post")
    def test_login_wrong_credentials(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.text = '<div class="alert alert-danger"><span id="message">De inloggegevens zijn onjuist</span></div>'
        mock_post.return_value = mock_resp

        client = NevoboClient()
        with self.assertRaises(NevoboAuthenticationError) as ctx:
            client.login("user@example.com", "wrongpassword", verbose=False)

        self.assertIn("Invalid credentials", str(ctx.exception))

    @patch("nevobo_client.requests.Session.post")
    def test_fetch_teams_query(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "data": {
                "findAllTeams": [
                    {"id": "team-1", "clubCode": "club-1", "name": "Club HS 1"}
                ]
            }
        }
        mock_post.return_value = mock_resp

        client = NevoboClient()
        teams = client.fetch_teams()
        self.assertEqual(len(teams), 1)
        self.assertEqual(teams[0]["id"], "team-1")

    @patch("nevobo_client.requests.Session.post")
    def test_graphql_error_handling(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "errors": [{"message": "Access token not available", "extensions": {"code": "UNAUTHENTICATED"}}]
        }
        mock_post.return_value = mock_resp

        client = NevoboClient()
        with self.assertRaises(NevoboGraphQLError) as ctx:
            client.execute_graphql("query { test }")

        self.assertIn("UNAUTHENTICATED", str(ctx.exception))


class TestRotationAnalysis(unittest.TestCase):
    """Tests for rotation analysis helper functions."""

    def _make_set_data(self, start_lineup, log_entries, serve_order=None):
        """Helper to create a minimal set data dict for testing."""
        return {
            "startLineUp": start_lineup,
            "logEntries": log_entries,
            "serveOrder": serve_order or [],
            "points": [0, 0],
        }

    def test_pick_official_scoresheet_prefers_closed(self):
        """Should select a non-demo, non-aborted, CLOSED scoresheet."""
        sheets = [
            {"id": "demo", "isDemo": True, "isAborted": False, "status": "CLOSED", "createdAt": "2026-01-02"},
            {"id": "aborted", "isDemo": False, "isAborted": True, "status": "CLOSED", "createdAt": "2026-01-03"},
            {"id": "good", "isDemo": False, "isAborted": False, "status": "CLOSED", "createdAt": "2026-01-01"},
            {"id": "in-progress", "isDemo": False, "isAborted": False, "status": "IN_PROGRESS", "createdAt": "2026-01-04"},
        ]
        result = _pick_official_scoresheet(sheets)
        self.assertEqual(result["id"], "good")

    def test_pick_official_scoresheet_empty(self):
        """Should return None when no scoresheets are available."""
        self.assertIsNone(_pick_official_scoresheet([]))
        self.assertIsNone(_pick_official_scoresheet(None))

    def test_pick_official_scoresheet_ignores_non_closed(self):
        """Should return None when no scoresheet has status CLOSED."""
        sheets = [
            {"id": "finished", "isDemo": False, "isAborted": False, "status": "FINISHED", "createdAt": "2026-01-01"},
            {"id": "in-progress", "isDemo": False, "isAborted": False, "status": "IN_PROGRESS", "createdAt": "2026-01-02"},
        ]
        self.assertIsNone(_pick_official_scoresheet(sheets))

    def test_find_team_index_in_match(self):
        """Should correctly identify our team by club code."""
        match_detail = {
            "teams": [
                {"id": "opp-team", "clubCode": "opp", "name": "Opponent HS 1"},
                {"id": "our-team", "clubCode": "ckl8h2x", "name": "Orion HS 5"},
            ]
        }
        self.assertEqual(_find_team_index_in_match(match_detail, "ckl8h2x"), 1)
        self.assertEqual(_find_team_index_in_match(match_detail, "opp"), 0)
        self.assertEqual(_find_team_index_in_match(match_detail, "unknown"), -1)

    def test_build_player_map(self):
        """Should map player IDs to display names."""
        match_detail = {
            "teams": [
                {
                    "id": "our-team",
                    "players": [
                        {"id": "p1", "number": 1, "person": {"last": "Smith"}},
                        {"id": "p2", "number": 7, "person": {"last": "Jones"}},
                    ],
                }
            ]
        }
        pmap = _build_player_map(match_detail, 0)
        self.assertEqual(pmap["p1"], "#1 Smith")
        self.assertEqual(pmap["p2"], "#7 Jones")

    def test_replay_set_rotations_basic_sideout(self):
        """
        Simple 2-rally scenario:
        - Opponent starts serving
        - Rally 1: we score (side-out + our rotation rotates)
        - Rally 2: we score again (we're now serving, rotate again)
        """
        # 6 player IDs for our team (team index 0)
        p = [f"p{i}" for i in range(6)]
        start_lineup = [list(p), ["o0", "o1", "o2", "o3", "o4", "o5"]]
        serve_order = ["opponent-team-id", "our-team-id"]  # opponent serves first

        log_entries = [
            # Rally 1: we score (side-out from opponent)
            {
                "id": "e1",
                "isReverted": False,
                "type": "SET_SCORE_POINT",
                "teamId": "our-team-id",
                "points": [1, 0],
            },
            # Rally 2: we score again (we keep the serve and rotate)
            {
                "id": "e2",
                "isReverted": False,
                "type": "SET_SCORE_POINT",
                "teamId": "our-team-id",
                "points": [2, 0],
            },
        ]

        set_data = self._make_set_data(start_lineup, log_entries, serve_order)
        results = _replay_set_rotations(set_data, 0, "our-team-id")

        self.assertEqual(len(results), 2)
        # Rally 1 uses the initial rotation
        rot1, scored1 = results[0]
        self.assertTrue(scored1)
        self.assertEqual(rot1, tuple(p))  # unrotated initial lineup

        # Rally 2 uses the rotated lineup (after side-out)
        rot2, scored2 = results[1]
        self.assertTrue(scored2)
        # After side-out + rotation: p5 goes to front (position 0)
        expected_rot2 = (p[5],) + tuple(p[:5])
        self.assertEqual(rot2, expected_rot2)

    def test_replay_set_rotations_reverted_entries_skipped(self):
        """Reverted log entries should not count in the rotation results."""
        p = [f"p{i}" for i in range(6)]
        start_lineup = [list(p), ["o0", "o1", "o2", "o3", "o4", "o5"]]
        log_entries = [
            {
                "id": "e1",
                "isReverted": True,  # This was reverted
                "type": "SET_SCORE_POINT",
                "teamId": "our-team-id",
                "points": [1, 0],
            },
            {
                "id": "e2",
                "isReverted": False,
                "type": "SET_SCORE_POINT",
                "teamId": "our-team-id",
                "points": [1, 0],
            },
        ]
        set_data = self._make_set_data(start_lineup, log_entries, ["our-team-id"])
        results = _replay_set_rotations(set_data, 0, "our-team-id")
        # Only the non-reverted entry should count
        self.assertEqual(len(results), 1)

    def test_analyze_rotations_no_scoresheets(self):
        """analyze_rotations should handle matches with no valid scoresheets gracefully."""
        matches = [
            {
                "id": "match-1",
                "reference": "REF-1",
                "status": "FINISHED",
                "result": [3, 1],
                "scoresheets": [],  # No scoresheets
            }
        ]
        client = MagicMock()
        rotations, player_map = analyze_rotations(matches, "ckl8h2x", client, verbose=False)
        self.assertEqual(rotations, [])
        self.assertEqual(player_map, {})

    def test_analyze_rotations_aggregation(self):
        """analyze_rotations should correctly aggregate points won/played per rotation."""
        p = [f"player{i}" for i in range(6)]
        our_team_id = "our-team-uuid"

        # Mock match detail
        mock_match_detail = {
            "teams": [
                {
                    "id": our_team_id,
                    "clubCode": "ckl8h2x",
                    "name": "Orion HS 5",
                    "players": [
                        {"id": p[i], "number": i + 1, "person": {"last": f"Player{i}"}}
                        for i in range(6)
                    ],
                },
                {"id": "opp-id", "clubCode": "opp", "name": "Opponent HS 1", "players": []},
            ]
        }

        # Mock scoresheet: 1 set with 3 rallies, we win 2 of them
        log_entries = [
            {"id": "e1", "isReverted": False, "type": "SET_SCORE_POINT", "teamId": our_team_id, "points": [1, 0]},
            {"id": "e2", "isReverted": False, "type": "SET_SCORE_POINT", "teamId": "opp-id", "points": [1, 1]},
            {"id": "e3", "isReverted": False, "type": "SET_SCORE_POINT", "teamId": our_team_id, "points": [2, 1]},
        ]
        mock_scoresheet = {
            "id": "ss-1",
            "status": "FINISHED",
            "isAborted": False,
            "sets": [
                {
                    "startLineUp": [list(p), ["o0", "o1", "o2", "o3", "o4", "o5"]],
                    "logEntries": log_entries,
                    "serveOrder": [our_team_id, "opp-id"],
                    "points": [2, 1],
                }
            ],
        }

        matches = [
            {
                "id": "match-1",
                "reference": "REF-1",
                "status": "FINISHED",
                "result": [3, 0],
                "scoresheets": [
                    {"id": "ss-1", "isDemo": False, "isAborted": False, "status": "CLOSED", "createdAt": "2026-01-01"}
                ],
            }
        ]

        client = MagicMock()
        client.fetch_match_detail.return_value = mock_match_detail
        client.fetch_scoresheet.return_value = mock_scoresheet

        rotations, player_map = analyze_rotations(matches, "ckl8h2x", client, verbose=False)

        # Should have rotation entries
        self.assertGreater(len(rotations), 0)
        # Total points across all rotations should equal 3
        total_played = sum(r["points_played"] for r in rotations)
        self.assertEqual(total_played, 3)
        total_won = sum(r["points_won"] for r in rotations)
        self.assertEqual(total_won, 2)
        # Player map should have our 6 players
        self.assertEqual(len(player_map), 6)


class TestWrappedStats(unittest.TestCase):
    """Tests for compute_wrapped_stats."""

    def test_compute_wrapped_stats_all_metrics(self):
        team_id = "ckl8h2x-hs-4"
        opp_id = "opp-hs-1"
        p = [f"p{i}" for i in range(6)]
        matches = [
            {
                "id": "m1",
                "reference": "REF-1",
                "timestamp": "2026-10-10T18:00:00.000Z",
                "teams": [
                    {"id": team_id, "name": "Rensa Family Orion HS 4", "clubCode": "ckl8h2x", "logo": "https://example.com/logo.jpg"},
                    {"id": opp_id, "name": "Opponent HS 1", "clubCode": "opp", "logo": None},
                ],
            }
        ]
        # Set 1: we go down 0-2, then p0 serves 3 straight points to win 3-2 (comeback + serve streak)
        # Set 2: we lead 2-0, then lose 3 straight points to lose 2-3 (choke + losing streak)
        scoresheets = {
            "m1": {
                "id": "ss-1",
                "sets": [
                    {
                        "startLineUp": [list(p), ["o0", "o1", "o2", "o3", "o4", "o5"]],
                        "points": [3, 2],
                        "logEntries": [
                            {"isReverted": False, "type": "SET_SCORE_POINT", "teamId": opp_id, "points": [0, 1], "servingPlayerId": "o0", "timestamp": "2026-10-10T18:05:00Z"},
                            {"isReverted": False, "type": "SET_SCORE_POINT", "teamId": opp_id, "points": [0, 2], "servingPlayerId": "o0", "timestamp": "2026-10-10T18:06:00Z"},
                            {"isReverted": False, "type": "SET_SCORE_POINT", "teamId": team_id, "points": [1, 2], "servingPlayerId": p[0], "timestamp": "2026-10-10T18:07:00Z"},
                            {"isReverted": False, "type": "SET_SCORE_POINT", "teamId": team_id, "points": [2, 2], "servingPlayerId": p[0], "timestamp": "2026-10-10T18:08:00Z"},
                            {"isReverted": False, "type": "SET_SCORE_POINT", "teamId": team_id, "points": [3, 2], "servingPlayerId": p[0], "timestamp": "2026-10-10T18:09:00Z"},
                        ],
                    },
                    {
                        "startLineUp": [list(p), ["o0", "o1", "o2", "o3", "o4", "o5"]],
                        "points": [2, 3],
                        "logEntries": [
                            {"isReverted": False, "type": "SET_SCORE_POINT", "teamId": team_id, "points": [1, 0], "servingPlayerId": p[1], "timestamp": "2026-10-10T18:15:00Z"},
                            {"isReverted": False, "type": "SET_SCORE_POINT", "teamId": team_id, "points": [2, 0], "servingPlayerId": p[1], "timestamp": "2026-10-10T18:16:00Z"},
                            {"isReverted": False, "type": "SET_SCORE_POINT", "teamId": opp_id, "points": [2, 1], "servingPlayerId": "o1", "timestamp": "2026-10-10T18:17:00Z"},
                            {"isReverted": False, "type": "SET_SCORE_POINT", "teamId": opp_id, "points": [2, 2], "servingPlayerId": "o1", "timestamp": "2026-10-10T18:18:00Z"},
                            {"isReverted": False, "type": "SET_SCORE_POINT", "teamId": opp_id, "points": [2, 3], "servingPlayerId": "o1", "timestamp": "2026-10-10T18:25:00Z"},
                        ],
                    },
                ],
            }
        }
        player_meta = {
            p[0]: {"id": p[0], "name": "Alice", "pasfoto": "https://example.com/p0.jpg", "numbers": {4}},
        }

        wrapped = compute_wrapped_stats(matches, scoresheets, team_id=team_id, player_meta=player_meta)

        self.assertEqual(wrapped["team"]["logo"], "https://example.com/logo.jpg")
        self.assertEqual(wrapped["total_points_played"], 10)
        self.assertEqual(wrapped["total_time_on_court"]["seconds"], 1200.0)
        self.assertEqual(len(wrapped["most_points_played"]), 6)
        self.assertEqual(wrapped["top_5_longest_serve_streaks"][0]["streak"], 3)
        self.assertEqual(wrapped["top_5_longest_serve_streaks"][0]["player"]["name"], "Alice")
        self.assertEqual(wrapped["top_5_longest_serve_streaks"][0]["score_from"], "0-2")
        self.assertEqual(wrapped["top_5_longest_serve_streaks"][0]["score_to"], "3-2")
        self.assertEqual(wrapped["top_5_longest_losing_streaks"][0]["streak"], 3)
        self.assertEqual(wrapped["best_servers"][0]["name"], "Alice")
        self.assertEqual(wrapped["best_servers"][0]["win_pct"], 100.0)
        self.assertEqual(wrapped["best_set_of_season"]["set_number"], 1)
        self.assertGreater(len(wrapped["best_set_of_season"]["players"]), 0)
        self.assertEqual(wrapped["worst_set_of_season"]["set_number"], 2)
        self.assertGreater(len(wrapped["worst_set_of_season"]["players"]), 0)
        self.assertEqual(wrapped["biggest_comeback"]["max_deficit"], 2)
        self.assertEqual(wrapped["biggest_choke"]["max_lead"], 2)
        self.assertEqual(wrapped["fastest_set"]["set_number"], 1)
        self.assertEqual(wrapped["longest_set"]["set_number"], 2)

    def test_compute_wrapped_stats_merges_player_by_name_across_matches(self):
        """Players with different per-match UUIDs but the same name should be merged."""
        team_id = "ckl8h2x-hs-4"
        opp_id = "opp-hs-1"
        matches = [
            {
                "id": "m1",
                "reference": "REF-1",
                "timestamp": "2026-10-10T18:00:00.000Z",
                "teams": [
                    {"id": team_id, "name": "Orion HS 4", "clubCode": "ckl8h2x", "logo": None},
                    {"id": opp_id, "name": "Opponent", "clubCode": "opp", "logo": None},
                ],
            },
            {
                "id": "m2",
                "reference": "REF-2",
                "timestamp": "2026-10-17T18:00:00.000Z",
                "teams": [
                    {"id": team_id, "name": "Orion HS 4", "clubCode": "ckl8h2x", "logo": None},
                    {"id": opp_id, "name": "Opponent", "clubCode": "opp", "logo": None},
                ],
            },
        ]
        scoresheets = {
            "m1": {
                "id": "ss-1",
                "sets": [
                    {
                        "startLineUp": [["m1-p0", "m1-p1", "m1-p2", "m1-p3", "m1-p4", "m1-p5"], ["o0", "o1", "o2", "o3", "o4", "o5"]],
                        "points": [1, 0],
                        "logEntries": [
                            {"isReverted": False, "type": "SET_SCORE_POINT", "teamId": team_id, "points": [1, 0], "servingPlayerId": "m1-p0", "timestamp": "2026-10-10T18:05:00Z"},
                        ],
                    }
                ],
            },
            "m2": {
                "id": "ss-2",
                "sets": [
                    {
                        "startLineUp": [["m2-p0", "m2-p1", "m2-p2", "m2-p3", "m2-p4", "m2-p5"], ["o0", "o1", "o2", "o3", "o4", "o5"]],
                        "points": [1, 0],
                        "logEntries": [
                            {"isReverted": False, "type": "SET_SCORE_POINT", "teamId": team_id, "points": [1, 0], "servingPlayerId": "m2-p0", "timestamp": "2026-10-17T18:05:00Z"},
                        ],
                    }
                ],
            },
        }
        player_meta = {
            "m1-p0": {"id": "m1-p0", "name": "Daan Zanting", "pasfoto": "https://example.com/daan.jpg", "numbers": {1}},
            "m2-p0": {"id": "m2-p0", "name": "Daan Zanting", "pasfoto": "https://example.com/daan.jpg", "numbers": {11}},
        }

        wrapped = compute_wrapped_stats(matches, scoresheets, team_id=team_id, player_meta=player_meta)
        daan_entries = [p for p in wrapped["players_played"] if p["name"] == "Daan Zanting"]
        self.assertEqual(len(daan_entries), 1)
        self.assertEqual(daan_entries[0]["numbers"], [1, 11])
        self.assertEqual(daan_entries[0]["matches_played"], 2)
        self.assertEqual(daan_entries[0]["sets_played"], 2)
        self.assertEqual(daan_entries[0]["points_played"], 2)

    def test_compute_wrapped_stats_extracts_players_from_scoresheet_match(self):
        """Should extract player names, pasfotos, and numbers directly from scoresheet['match']."""
        team_id = "ckl8h2x-hs-4"
        opp_id = "opp-hs-1"
        matches = [
            {
                "id": "m1",
                "reference": "REF-1",
                "timestamp": "2026-10-10T18:00:00.000Z",
                "teams": [
                    {"id": team_id, "name": "Orion HS 4", "clubCode": "ckl8h2x", "logo": None},
                    {"id": opp_id, "name": "Opponent", "clubCode": "opp", "logo": None},
                ],
            }
        ]
        scoresheets = {
            "m1": {
                "id": "ss-1",
                "match": {
                    "teams": [
                        {
                            "id": team_id,
                            "players": [
                                {
                                    "id": "p0",
                                    "number": 9,
                                    "person": {
                                        "name": "Twan Bohmer",
                                        "first": "Twan",
                                        "last": "Bohmer",
                                        "picture": "https://example.com/twan.jpg",
                                    },
                                }
                            ],
                        },
                        {"id": opp_id, "players": []},
                    ]
                },
                "sets": [
                    {
                        "startLineUp": [["p0", "p1", "p2", "p3", "p4", "p5"], ["o0", "o1", "o2", "o3", "o4", "o5"]],
                        "points": [1, 0],
                        "logEntries": [
                            {"isReverted": False, "type": "SET_SCORE_POINT", "teamId": team_id, "points": [1, 0], "servingPlayerId": "p0", "timestamp": "2026-10-10T18:05:00Z"},
                        ],
                    }
                ],
            }
        }

        wrapped = compute_wrapped_stats(matches, scoresheets, team_id=team_id)
        twan = next(p for p in wrapped["players_played"] if p["name"] == "Twan Bohmer")
        self.assertEqual(twan["pasfoto"], "https://example.com/twan.jpg")
        self.assertEqual(twan["numbers"], [9])

    def test_compute_wrapped_stats_includes_liberos_who_played(self):
        """Liberos with isLibero=True and hasPlayed='MANUAL' should be in players_played."""
        team_id = "ckl8h2x-hs-4"
        opp_id = "opp-hs-1"
        matches = [
            {
                "id": "m1",
                "reference": "REF-1",
                "timestamp": "2026-10-10T18:00:00.000Z",
                "teams": [
                    {"id": team_id, "name": "Orion HS 4", "clubCode": "ckl8h2x", "logo": None},
                    {"id": opp_id, "name": "Opponent", "clubCode": "opp", "logo": None},
                ],
            }
        ]
        scoresheets = {
            "m1": {
                "id": "ss-1",
                "match": {
                    "teams": [
                        {
                            "id": team_id,
                            "players": [
                                {
                                    "id": "lib1",
                                    "number": 12,
                                    "isLibero": True,
                                    "hasPlayed": "MANUAL",
                                    "person": {"name": "Tijs Wouters", "picture": "https://example.com/tijs.jpg"},
                                },
                                {
                                    "id": "lib2",
                                    "number": 14,
                                    "isLibero": True,
                                    "hasPlayed": "NONE",
                                    "person": {"name": "Bench Libero", "picture": None},
                                },
                            ],
                        },
                        {"id": opp_id, "players": []},
                    ]
                },
                "sets": [
                    {
                        "startLineUp": [["p0", "p1", "p2", "p3", "p4", "p5"], ["o0", "o1", "o2", "o3", "o4", "o5"]],
                        "points": [1, 0],
                        "logEntries": [
                            {"isReverted": False, "type": "SET_SCORE_POINT", "teamId": team_id, "points": [1, 0], "servingPlayerId": "p0", "timestamp": "2026-10-10T18:05:00Z"},
                        ],
                    }
                ],
            }
        }

        wrapped = compute_wrapped_stats(matches, scoresheets, team_id=team_id)
        names = [p["name"] for p in wrapped["players_played"]]
        self.assertIn("Tijs Wouters", names)
        self.assertNotIn("Bench Libero", names)
        tijs = next(p for p in wrapped["players_played"] if p["name"] == "Tijs Wouters")
        self.assertTrue(tijs["is_libero"])
        self.assertEqual(tijs["numbers"], [12])
        self.assertEqual(tijs["matches_played"], 1)

    def test_compute_wrapped_stats_collects_opponent_images(self):
        """Should collect unique image URLs from opponent players and team officials."""
        team_id = "ckl8h2x-hs-4"
        opp_id = "opp-hs-1"
        matches = [
            {
                "id": "m1",
                "reference": "REF-1",
                "timestamp": "2026-10-10T18:00:00.000Z",
                "teams": [
                    {"id": team_id, "name": "Orion HS 4", "clubCode": "ckl8h2x", "logo": None},
                    {"id": opp_id, "name": "Opponent", "clubCode": "opp", "logo": None},
                ],
            }
        ]
        scoresheets = {
            "m1": {
                "id": "ss-1",
                "match": {
                    "teams": [
                        {"id": team_id, "players": [], "teamOfficials": []},
                        {
                            "id": opp_id,
                            "players": [
                                {"id": "op1", "person": {"picture": "https://example.com/op1.jpg"}},
                                {"id": "op2", "person": {"picture": None}},
                            ],
                            "teamOfficials": [
                                {"id": "oc1", "person": {"picture": "https://example.com/coach.jpg"}},
                                {"id": "oc2", "person": {"picture": "https://example.com/op1.jpg"}},
                            ],
                        },
                    ]
                },
                "sets": [],
            }
        }

        wrapped = compute_wrapped_stats(matches, scoresheets, team_id=team_id)
        self.assertEqual(
            wrapped["opponent_images"],
            ["https://example.com/op1.jpg", "https://example.com/coach.jpg"],
        )


if __name__ == "__main__":
    unittest.main()
