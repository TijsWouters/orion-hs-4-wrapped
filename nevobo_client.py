"""
Nevobo Client Module
Handles authentication flow for login.nevobo.nl and DWF (dwf.nevobo.nl),
as well as executing GraphQL queries to retrieve teams, match results, and scoresheets.
"""

import base64
import copy
import hashlib
import json
import os
import re
import time
from typing import Any, Dict, List, Optional
from urllib.parse import quote
import requests


# GraphQL query to retrieve all teams accessible by the authenticated user
FIND_ALL_TEAMS_QUERY = """query findAllTeams {
  findAllTeams {
    ...teamReferenceQQQ
    __typename
  }
}

fragment teamReferenceQQQ on TeamReference {
  id
  clubCode
  name
  logo
  __typename
}
"""

# GraphQL fragments for match and scoresheet references
MATCH_FRAGMENTS = """
fragment matchReferenceQQQ on MatchReference {
  id
  status
  reference
  timestamp
  location {
    ...locationQQQ
    __typename
  }
  court
  teams {
    ...teamReferenceQQQ
    __typename
  }
  result
  scoresheets {
    ...scoresheetReferenceQQQ
    __typename
  }
  __typename
}

fragment locationQQQ on Location {
  id
  name
  city
  __typename
}

fragment teamReferenceQQQ on TeamReference {
  id
  clubCode
  name
  logo
  __typename
}

fragment scoresheetReferenceQQQ on ScoresheetReference {
  id
  matchId
  isDemo
  createdAt
  currentSet
  status
  isAborted
  deviceId
  deviceName
  userId
  userName
  reasonNotPlayed
  currentSetScore
  score
  __typename
}
"""

# GraphQL query to fetch all results (past completed matches) for a specific team
LOOKUP_RESULTS_BY_TEAM_QUERY = f"""query lookupResultsByTeam($teamId: String!) {{
  lookupResultsByTeam(teamId: $teamId) {{
    ...matchReferenceQQQ
    __typename
  }}
}}
{MATCH_FRAGMENTS}
"""

# GraphQL query to fetch all upcoming planned matches for a specific team
LOOKUP_MATCHES_BY_TEAM_QUERY = f"""query lookupMatchesByTeam($teamId: String!) {{
  lookupMatchesByTeam(teamId: $teamId) {{
    ...matchReferenceQQQ
    __typename
  }}
}}
{MATCH_FRAGMENTS}
"""

# GraphQL query to fetch both past results and upcoming matches in a single request
GET_TEAM_RESULTS_AND_MATCHES_QUERY = f"""query getTeamResultsAndMatches($teamId: String!) {{
  results: lookupResultsByTeam(teamId: $teamId) {{
    ...matchReferenceQQQ
    __typename
  }}
  matches: lookupMatchesByTeam(teamId: $teamId) {{
    ...matchReferenceQQQ
    __typename
  }}
}}
{MATCH_FRAGMENTS}
"""

# General loadResultsList query (fallback / club-wide 50 most recent results)
LOAD_RESULTS_QUERY = f"""query loadResultsList {{
  findAllResults {{
    ...matchReferenceQQQ
    __typename
  }}
}}
{MATCH_FRAGMENTS}
"""

# GraphQL query to fetch the team and roster data used by rotation analysis.
FIND_MATCH_QUERY = """query findMatch($matchId: String!) {
  findMatch(id: $matchId) {
    teams {
      id
      clubCode
      players {
        id
        number
        isLibero
        hasPlayed
        status
        person {
          ...backendPersonQQQ
          ...customPersonQQQ
          __typename
        }
        __typename
      }
      __typename
    }
    __typename
  }
}

fragment backendPersonQQQ on BackendPerson {
  id
  name
  first
  last
  picture
  hash
  __typename
}

fragment customPersonQQQ on CustomPerson {
  id
  name
  birthDate
  first
  last
  __typename
}

"""

# GraphQL query to fetch full scoresheet including match details (teams & players) and set-by-set log entries
FIND_SCORESHEET_QUERY = """query findScoresheet($scoresheetId: String!) {
  findScoresheet(id: $scoresheetId) {
    ...scoresheetQQQ
    __typename
  }
}

fragment scoresheetQQQ on Scoresheet {
  id
  createdAt
  status
  isAborted
  score
  reasonNotPlayed
  match {
    ...matchQQQ
    __typename
  }
  owner {
    ...ownerQQQ
    __typename
  }
  sets {
    ...setQQQ
    __typename
  }
  approval {
    timestamp
    userId
    userName
    __typename
  }
  __typename
}

fragment matchQQQ on Match {
  id
  status
  reference
  configuration {
    ...configurationQQQ
    __typename
  }
  timestamp
  location {
    ...locationQQQ
    __typename
  }
  court
  teams {
    ...teamQQQ
    __typename
  }
  officials {
    ...officialQQQ
    __typename
  }
  issues {
    ...issueQQQ
    __typename
  }
  notes {
    ...noteQQQ
    __typename
  }
  isEditableIn {
    ...editableInfoQQQ
    __typename
  }
  result
  scoresheets {
    ...scoresheetReferenceQQQ
    __typename
  }
  __typename
}

fragment configurationQQQ on Configuration {
  matchResults
  setConfiguration {
    ...setConfigurationQQQ
    __typename
  }
  rotateAfterServes
  substitutionType
  playersOnCourtMinStart
  playersOnCourtMinEnd
  playersOnCourtNormal
  playersMax {
    regular
    libero
    __typename
  }
  teamOfficialsMax
  captainRequired
  teamOfficialsByRole {
    ...teamOfficialByRoleQQQ
    __typename
  }
  __typename
}

fragment setConfigurationQQQ on SetConfiguration {
  minScore
  minDifference
  substitutionsPerTeam
  timeOutsPerTeam
  sideChangeAt
  __typename
}

fragment teamOfficialByRoleQQQ on TeamOfficialByRole {
  role
  min
  max
  __typename
}

fragment locationQQQ on Location {
  id
  name
  city
  __typename
}

fragment teamQQQ on Team {
  id
  clubCode
  name
  logo
  players {
    ...playerQQQ
    __typename
  }
  teamOfficials {
    ...teamOfficialQQQ
    __typename
  }
  teamLoaded
  sanctions {
    ...sanctionQQQ
    __typename
  }
  issues {
    ...issueQQQ
    __typename
  }
  approval {
    ...approvalQQQ
    __typename
  }
  __typename
}

fragment playerQQQ on Player {
  id
  person {
    ...personQQQ
    __typename
  }
  number
  isLibero
  isCaptain
  issues {
    ...issueQQQ
    __typename
  }
  status
  hasPlayed
  __typename
}

fragment personQQQ on PersonOutput {
  ...backendPersonQQQ
  ...customPersonQQQ
  __typename
}

fragment backendPersonQQQ on BackendPerson {
  id
  name
  first
  last
  picture
  hash
  __typename
}

fragment customPersonQQQ on CustomPerson {
  id
  name
  birthDate
  first
  last
  __typename
}

fragment issueQQQ on Issue {
  type
  template
  message
  parameters {
    ...issueParameterQQQ
    __typename
  }
  __typename
}

fragment issueParameterQQQ on IssueParameter {
  label
  value
  __typename
}

fragment teamOfficialQQQ on TeamOfficial {
  id
  person {
    ...personQQQ
    __typename
  }
  role
  status
  issues {
    ...issueQQQ
    __typename
  }
  __typename
}

fragment sanctionQQQ on Sanction {
  id
  type
  set
  points
  participantId
  __typename
}

fragment approvalQQQ on Approval {
  timestamp
  userId
  userName
  __typename
}

fragment officialQQQ on Official {
  id
  role
  required
  editable
  person {
    ...personQQQ
    __typename
  }
  status
  issues {
    ...issueQQQ
    __typename
  }
  __typename
}

fragment noteQQQ on Note {
  id
  timestamp
  userId
  content
  teamId
  __typename
}

fragment editableInfoQQQ on EditableInfo {
  match
  teams
  __typename
}

fragment scoresheetReferenceQQQ on ScoresheetReference {
  id
  matchId
  isDemo
  createdAt
  currentSet
  status
  isAborted
  deviceId
  deviceName
  userId
  userName
  reasonNotPlayed
  currentSetScore
  score
  __typename
}

fragment ownerQQQ on Owner {
  userId
  userName
  deviceId
  deviceName
  __typename
}

fragment setQQQ on Set {
  status
  points
  enoughPlayers
  courtAssignment
  serveOrder
  currentServeTeamId
  currentServeCount
  startLineUp
  logEntries {
    ...logEntryQQQ
    __typename
  }
  currentLineUp {
    ...lineupPositionQQQ
    __typename
  }
  substitutions {
    ...substitutionQQQ
    __typename
  }
  timeOuts {
    ...timeOutQQQ
    __typename
  }
  type
  canceledLive
  isSwitched
  configuration {
    ...setConfigurationQQQ
    __typename
  }
  __typename
}

fragment lineupPositionQQQ on LineupPosition {
  originalId
  playerId
  isExceptionalReplaced
  __typename
}

fragment logEntryQQQ on LogEntry {
  id
  isReverted
  timestamp
  template
  message
  teamId
  points
  isPublic
  type
  servingPlayerId
  serializedEvent
  parameters {
    ...logEntryParameterQQQ
    __typename
  }
  __typename
}

fragment logEntryParameterQQQ on LogEntryParameter {
  label
  value
  __typename
}

fragment substitutionQQQ on Substitution {
  playerInId
  playerOutId
  exceptional
  points
  __typename
}

fragment timeOutQQQ on TimeOut {
  points
  __typename
}
"""


class NevoboAuthenticationError(Exception):
    """Raised when authentication fails."""
    pass


class NevoboGraphQLError(Exception):
    """Raised when GraphQL query returns errors."""
    pass


def strip_club_name(
    team_name: str,
    club_names: Optional[List[str]] = None,
    all_team_names: Optional[List[str]] = None,
) -> str:
    """
    Strips the club name prefix from a team name.
    Example: 'Rensa Family Orion HS 5' -> 'HS 5'
    """
    if not team_name:
        return ""

    # 1. Try stripping known club names (e.g. from user_info memberships)
    if club_names:
        for club in club_names:
            if not club:
                continue
            if team_name.lower().startswith(club.lower()):
                cleaned = team_name[len(club):].strip(" -:")
                if cleaned:
                    return cleaned

    # 2. Try common prefix across all teams in the club
    if all_team_names and len(all_team_names) > 1:
        common = os.path.commonprefix(all_team_names).rstrip(" -:")
        if len(common) >= 3 and team_name.startswith(common):
            cleaned = team_name[len(common):].strip(" -:")
            if cleaned:
                return cleaned

    return team_name


class NevoboClient:
    """Client for Nevobo and DWF APIs."""

    LOGIN_CHECK_URL = "https://login.nevobo.nl/nl/login_check"
    OAUTH_AUTH_URL = "https://login.nevobo.nl/oauth/v2/auth"
    CLIENT_ID = "34_nnSJvzdmcdjOFD47XdkdCwG0RaLB6hsGPObZWvis1GItF9Qlrv"
    REDIRECT_URI = "https://dwf.nevobo.nl/login"
    SCOPE = "profile openid profile_lidmaatschappen profile_relatiecode roles"
    GRAPHQL_URL = "https://dwf.nevobo.nl/graphql"

    DEFAULT_USER_AGENT = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )

    def __init__(
        self,
        timeout: int = 30,
        use_cache: bool = False,
        cache_filepath: str = ".dwf_api_cache.json",
    ):
        self.timeout = timeout
        self.use_cache = use_cache
        self.cache_filepath = cache_filepath
        self._api_cache: Optional[Dict[str, Any]] = None
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": self.DEFAULT_USER_AGENT,
            "Accept": "application/json, text/plain, */*",
        })
        self.user_info: Optional[Dict[str, Any]] = None

    def _graphql_cache_key(self, payload: Dict[str, Any]) -> str:
        """Build a cache key scoped to this account and exact GraphQL request."""
        user_id = None
        if self.user_info:
            user_id = self.user_info.get("sub") or self.user_info.get("relation_code")
        if not user_id:
            access_token = self.session.cookies.get("accessToken", "")
            user_id = hashlib.sha256(access_token.encode("utf-8")).hexdigest() if access_token else "anonymous"

        key_data = {
            "user": user_id,
            "url": self.GRAPHQL_URL,
            "request": payload,
        }
        serialized = json.dumps(key_data, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    def _load_api_cache(self) -> Dict[str, Any]:
        if self._api_cache is not None:
            return self._api_cache
        try:
            with open(self.cache_filepath, "r", encoding="utf-8") as f:
                cache_file = json.load(f)
            self._api_cache = cache_file.get("responses", {})
            if not isinstance(self._api_cache, dict):
                self._api_cache = {}
        except (OSError, ValueError, AttributeError):
            self._api_cache = {}
        return self._api_cache

    def _save_api_cache(self) -> None:
        cache = self._load_api_cache()
        cache_dir = os.path.dirname(os.path.abspath(self.cache_filepath))
        os.makedirs(cache_dir, exist_ok=True)
        temp_filepath = self.cache_filepath + ".tmp"
        with open(temp_filepath, "w", encoding="utf-8") as f:
            json.dump({"version": 1, "responses": cache}, f)
        os.replace(temp_filepath, self.cache_filepath)

    def login(self, username: str, password: str, verbose: bool = True) -> bool:
        """
        Executes the complete login flow:
        1. POST credentials to https://login.nevobo.nl/nl/login_check
        2. GET OAuth authorization code from https://login.nevobo.nl/oauth/v2/auth
        3. Exchange code at https://dwf.nevobo.nl/login?code=...
        4. Capture accessToken, idToken, and refreshToken cookies
        """
        if not username or not password:
            raise ValueError("Username and password must not be empty.")

        if verbose:
            print("[1/4] Submitting credentials to login.nevobo.nl...")

        login_payload = {
            "_username": username,
            "_password": password,
        }

        # Step 1: POST to login_check
        try:
            resp_login = self.session.post(
                self.LOGIN_CHECK_URL,
                data=login_payload,
                allow_redirects=True,
                timeout=self.timeout,
            )
        except requests.RequestException as e:
            raise NevoboAuthenticationError(f"Network error during login submission: {e}")

        # Check if the response contains invalid login indicators
        if "De inloggegevens zijn onjuist" in resp_login.text or "alert-danger" in resp_login.text:
            raise NevoboAuthenticationError("Invalid credentials: username or password is incorrect.")

        if verbose:
            print("[2/4] Requesting OAuth authorization code...")

        # Step 2: GET OAuth authorize endpoint
        oauth_params = (
            f"?response_type=code"
            f"&redirect_uri={quote(self.REDIRECT_URI, safe='')}"
            f"&scope={quote(self.SCOPE, safe='')}"
            f"&client_id={self.CLIENT_ID}"
        )
        oauth_url = f"{self.OAUTH_AUTH_URL}{oauth_params}"

        try:
            resp_oauth = self.session.get(oauth_url, allow_redirects=False, timeout=self.timeout)
        except requests.RequestException as e:
            raise NevoboAuthenticationError(f"Network error requesting OAuth code: {e}")

        redirect_loc = resp_oauth.headers.get("Location", "")
        if "dwf.nevobo.nl/login" not in redirect_loc and "code=" not in redirect_loc:
            raise NevoboAuthenticationError(
                f"OAuth redirect failed. Expected DWF redirect with code, got: {redirect_loc or resp_oauth.status_code}"
            )

        if verbose:
            print("[3/4] Exchanging authorization code at dwf.nevobo.nl...")

        # Step 3 & 4: Follow redirect to dwf.nevobo.nl/login?code=... to receive cookies
        try:
            self.session.get(redirect_loc, allow_redirects=True, timeout=self.timeout)
        except requests.RequestException as e:
            raise NevoboAuthenticationError(f"Network error during DWF token exchange: {e}")

        access_token = self.session.cookies.get("accessToken")
        if not access_token:
            raise NevoboAuthenticationError(
                "DWF token exchange completed, but 'accessToken' cookie was not received."
            )

        # Set Authorization Bearer header as well
        self.session.headers["Authorization"] = f"Bearer {access_token}"

        # Decode JWT idToken to extract user details
        self._extract_user_info()

        if verbose:
            name = self.user_info.get("name") if self.user_info else "User"
            club = ""
            if self.user_info and self.user_info.get("memberships"):
                club = f" ({self.user_info['memberships'][0].get('vereniging', '')})"
            print(f"[4/4] Authentication successful! Logged in as: {name}{club}")

        return True

    def _extract_user_info(self) -> None:
        """Extracts user details from the JWT idToken or accessToken without external crypto dependencies."""
        token = self.session.cookies.get("idToken") or self.session.cookies.get("accessToken")
        if not token:
            return

        try:
            parts = token.split(".")
            if len(parts) >= 2:
                payload_part = parts[1]
                payload_part += "=" * (-len(payload_part) % 4)
                decoded_json = json.loads(base64.urlsafe_b64decode(payload_part))

                self.user_info = {
                    "sub": decoded_json.get("sub"),
                    "name": decoded_json.get("name"),
                    "given_name": decoded_json.get("given_name"),
                    "family_name": decoded_json.get("family_name"),
                    "relation_code": decoded_json.get("https://login.nevobo.nl/relatiecode"),
                    "memberships": decoded_json.get("https://login.nevobo.nl/lidmaatschappen", []),
                    "roles": decoded_json.get("roles"),
                    "exp": decoded_json.get("exp"),
                }
        except Exception:
            pass

    def get_club_names(self) -> List[str]:
        """Returns list of club names associated with the authenticated user."""
        if not self.user_info or not self.user_info.get("memberships"):
            return []
        return [m.get("vereniging") for m in self.user_info["memberships"] if m.get("vereniging")]

    def is_authenticated(self) -> bool:
        """Returns True if accessToken cookie exists and has not expired."""
        token = self.session.cookies.get("accessToken")
        if not token:
            return False

        if self.user_info and self.user_info.get("exp"):
            return time.time() < self.user_info["exp"]

        return True

    def execute_graphql(
        self,
        query: str,
        variables: Optional[Dict[str, Any]] = None,
        operation_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Executes a GraphQL query against https://dwf.nevobo.nl/graphql.
        Sends session cookies and Authorization Bearer header.
        """
        payload: Dict[str, Any] = {"query": query, "variables": variables or {}}
        if operation_name:
            payload["operationName"] = operation_name

        cache_key = self._graphql_cache_key(payload) if self.use_cache else None
        if cache_key:
            cache = self._load_api_cache()
            if cache_key in cache:
                return copy.deepcopy(cache[cache_key])

        try:
            response = self.session.post(
                self.GRAPHQL_URL,
                json=payload,
                timeout=self.timeout,
            )
        except requests.RequestException as e:
            raise NevoboGraphQLError(f"Network error executing GraphQL query: {e}")

        if response.status_code != 200:
            raise NevoboGraphQLError(
                f"GraphQL HTTP error {response.status_code}: {response.text[:200]}"
            )

        data = response.json()
        if "errors" in data and data["errors"]:
            raise NevoboGraphQLError(f"GraphQL error: {data['errors']}")

        result = data.get("data", {})
        if cache_key:
            cache = self._load_api_cache()
            cache[cache_key] = copy.deepcopy(result)
            self._save_api_cache()
        return result

    def fetch_teams(self) -> List[Dict[str, Any]]:
        """
        Executes the findAllTeams GraphQL query to retrieve all teams accessible by the user.
        Teams are sorted naturally by their display name (with club name excluded).
        """
        data = self.execute_graphql(
            query=FIND_ALL_TEAMS_QUERY,
            operation_name="findAllTeams",
        )
        teams = data.get("findAllTeams", []) or []
        club_names = self.get_club_names()
        all_names = [t.get("name", "") for t in teams]

        def natural_sort_key(team: Dict[str, Any]):
            short = strip_club_name(team.get("name", ""), club_names, all_names)
            return [int(c) if c.isdigit() else c.lower() for c in re.split(r"(\d+)", short)]

        return sorted(teams, key=natural_sort_key)

    def fetch_team_results(
        self, team_id: str, include_upcoming: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Fetches all results for a specific team using lookupResultsByTeam.
        If include_upcoming is True, also fetches lookupMatchesByTeam to include planned future fixtures.
        Older results are completely retrieved (unlike findAllResults which only has recent matches).
        """
        if include_upcoming:
            data = self.execute_graphql(
                query=GET_TEAM_RESULTS_AND_MATCHES_QUERY,
                variables={"teamId": team_id},
                operation_name="getTeamResultsAndMatches",
            )
            results = data.get("results", []) or []
            matches = data.get("matches", []) or []

            # Combine and deduplicate by id
            seen_ids = set()
            combined = []
            for m in results + matches:
                mid = m.get("id")
                if mid and mid not in seen_ids:
                    seen_ids.add(mid)
                    combined.append(m)

            # Sort chronologically by timestamp
            combined.sort(key=lambda x: x.get("timestamp") or "")
            return combined
        else:
            data = self.execute_graphql(
                query=LOOKUP_RESULTS_BY_TEAM_QUERY,
                variables={"teamId": team_id},
                operation_name="lookupResultsByTeam",
            )
            return data.get("lookupResultsByTeam", []) or []

    def fetch_results(self) -> List[Dict[str, Any]]:
        """
        Executes the loadResultsList GraphQL query to retrieve club-wide recent match results.
        """
        data = self.execute_graphql(
            query=LOAD_RESULTS_QUERY,
            operation_name="loadResultsList",
        )
        return data.get("findAllResults", [])

    def fetch_match_detail(self, match_id: str) -> Dict[str, Any]:
        """
        Fetches full match details for a single match by ID, including player rosters
        and scoresheet references (but not the per-rally scoresheet data).
        Returns the match dict, or an empty dict on failure.
        """
        data = self.execute_graphql(
            query=FIND_MATCH_QUERY,
            variables={"matchId": match_id},
            operation_name="findMatch",
        )
        return data.get("findMatch") or {}

    def fetch_scoresheet(self, scoresheet_id: str) -> Dict[str, Any]:
        """
        Fetches a full scoresheet by ID, including per-set log entries, start lineups,
        current lineups, and substitutions needed for rotation analysis.
        Returns the scoresheet dict, or an empty dict on failure.
        """
        data = self.execute_graphql(
            query=FIND_SCORESHEET_QUERY,
            variables={"scoresheetId": scoresheet_id},
            operation_name="findScoresheet",
        )
        return data.get("findScoresheet") or {}

    def save_session(self, filepath: str = ".dwf_session.json") -> None:
        """Saves session cookies and user info to a local JSON file."""
        data = {
            "cookies": self.session.cookies.get_dict(),
            "user_info": self.user_info,
            "saved_at": time.time(),
        }
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def load_session(self, filepath: str = ".dwf_session.json") -> bool:
        """
        Loads session cookies from a local JSON file if not expired.
        Returns True if loaded session is still valid.
        """
        if not os.path.exists(filepath):
            return False

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)

            cookies = data.get("cookies", {})
            self.session.cookies.clear()
            for k, v in cookies.items():
                self.session.cookies.set(k, v, domain="dwf.nevobo.nl")

            access_token = cookies.get("accessToken")
            if access_token:
                self.session.headers["Authorization"] = f"Bearer {access_token}"

            self.user_info = data.get("user_info")
            self._extract_user_info()

            if not self.is_authenticated():
                return False

            return True
        except Exception:
            return False
