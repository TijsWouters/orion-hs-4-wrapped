# Nevobo DWF Volleyball Analysis Tool

A Python tool to authenticate with the **Nevobo Digitale Wedstrijd Formulier (DWF)** platform and fetch match results, scoresheets, and team data via GraphQL.

---

## Features

- **Automated Authentication Flow**:
  1. Submits user credentials to `https://login.nevobo.nl/nl/login_check`.
  2. Requests OAuth 2.0 authorization code from `https://login.nevobo.nl/oauth/v2/auth`.
  3. Completes authorization redirect at `https://dwf.nevobo.nl/login?code=...`.
  4. Stores session tokens (`accessToken`, `idToken`, `refreshToken`) and user profile info.
- **Team Discovery & Selection**:
  - Automatically queries `findAllTeams` via GraphQL to fetch all teams the user has access to.
  - Presents available teams with the club name excluded (e.g. `HS 5`, `DR 1`, `DS 1`).
  - Prompts user to select which team to analyze by number or name.
- **Targeted Team GraphQL Query**:
  - Automatically queries `lookupResultsByTeam(teamId: $teamId)` and `lookupMatchesByTeam(teamId: $teamId)` directly on the GraphQL endpoint.
  - Fetches **all** historical results for that team across the entire season (unlike `findAllResults` which only returned the 50 most recent club matches), as well as upcoming scheduled fixtures.
- **Match & Team Analysis**:
  - Calculate team performance (matches played, wins, losses, win rate, sets won/lost, set ratio).
  - Formatted CLI ASCII table output.
  - Export full JSON response to disk (default: `results.json`).
- **Session Caching**:
  - Automatically caches the session to `.dwf_session.json` so you do not need to re-enter credentials every time within the token validity period.
- **GraphQL Response Caching**:
  - `--use-cache` reuses successful GraphQL responses from `.dwf_api_cache.json`, including team lists, match results, match details, and scoresheets.

---

## Installation

Ensure you have Python 3.9+ installed, then install dependencies:

```bash
pip install -r requirements.txt
```

---

## Usage

### 1. Interactive Prompt (Recommended)

Run the script directly. You will be prompted securely for your Nevobo username/email and password (the password input is masked):

```bash
python main.py
```

### 2. Command-Line Options

You can pass arguments for automated execution or filtering:

```bash
# Filter for a specific team (e.g. Orion)
python main.py --team "Orion"

# Provide credentials via CLI arguments
python main.py -u "your_email@example.com" -p "your_password"

# Reuse active cached session if available
python main.py --use-cached

# Reuse cached GraphQL data; cache misses are fetched and saved
python main.py --use-cached --use-cache

# Custom output file
python main.py -o my_matches.json
```

### 3. Environment Variables

You can also set credentials in your environment:

```bash
# Windows (PowerShell)
$env:NEVOBO_USERNAME="your_username"
$env:NEVOBO_PASSWORD="your_password"
python main.py
```

---

## Python API Usage

You can also import `NevoboClient` directly into your own scripts or notebooks:

```python
from nevobo_client import NevoboClient

client = NevoboClient()

# 1. Login
client.login(username="your_username", password="your_password")

# 2. Inspect authenticated user profile (extracted from JWT)
print(client.user_info)
# e.g.: {'name': 'Tijs Wouters', 'relation_code': 'CMG2X79', 'memberships': [...]}

# 3. Fetch match results via GraphQL
matches = client.fetch_results()
print(f"Fetched {len(matches)} matches.")

# 4. Execute custom GraphQL queries
custom_query = """
query {
  findAllResults {
    id
    status
    reference
  }
}
"""
data = client.execute_graphql(query=custom_query)
```

---

## Running Tests

Run the test suite with:

```bash
python -m unittest test_tool.py
```
