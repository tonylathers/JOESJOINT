#!/usr/bin/env python3
"""Pull live scores from a Yahoo Fantasy Football league into scores.json.

Usage:
  python yahoo_scores.py auth    # one-time: sign in to Yahoo and print your refresh token
  python yahoo_scores.py fetch   # write scores.json for the scoreboard page

Settings (environment variables):
  YAHOO_CLIENT_ID, YAHOO_CLIENT_SECRET   from your Yahoo developer app
  YAHOO_REFRESH_TOKEN                    printed by `auth` (needed for `fetch`)
  YAHOO_LEAGUE_ID                        the number in your league URL, e.g. 123456
Optional:
  YAHOO_REDIRECT_URI  default https://localhost:8080 (must match the app's Redirect URI)
  REG_SEASON_END      last regular-season week, default 14
  PLAYOFF_TEAMS       default 6
  BYES                default 2
  OUT                 output file, default scores.json

Uses only the Python standard library.
"""
import base64
import json
import os
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

API = "https://fantasysports.yahooapis.com/fantasy/v2"
AUTH = "https://api.login.yahoo.com/oauth2"


def env(name, default=None):
    value = os.environ.get(name) or default
    if value is None:
        sys.exit(f"Missing setting: {name}")
    return value.strip()


def get_token(params):
    creds = f"{env('YAHOO_CLIENT_ID')}:{env('YAHOO_CLIENT_SECRET')}"
    req = urllib.request.Request(
        AUTH + "/get_token",
        data=urllib.parse.urlencode(params).encode(),
        headers={
            "Authorization": "Basic " + base64.b64encode(creds.encode()).decode(),
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def strip_ns(root):
    for el in root.iter():
        if "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    return root


def num(el, path, default=None):
    try:
        return float(el.findtext(path))
    except (TypeError, ValueError):
        return default


class Yahoo:
    def __init__(self, access_token):
        self.headers = {"Authorization": "Bearer " + access_token}

    def get(self, path):
        req = urllib.request.Request(API + path, headers=self.headers)
        with urllib.request.urlopen(req, timeout=30) as r:
            return strip_ns(ET.fromstring(r.read()))


def auth():
    redirect = env("YAHOO_REDIRECT_URI", "https://localhost:8080")
    url = AUTH + "/request_auth?" + urllib.parse.urlencode(
        {"client_id": env("YAHOO_CLIENT_ID"), "redirect_uri": redirect, "response_type": "code"}
    )
    print("1) Open this link, sign in to Yahoo and click Agree:\n\n" + url + "\n")
    print("2) Your browser lands on a page that won't load. That's expected.")
    print("   Copy the whole address from the address bar (it contains code=...).\n")
    code = input("Paste it here: ").strip()
    if "code=" in code:
        code = urllib.parse.parse_qs(urllib.parse.urlparse(code).query)["code"][0]
    tok = get_token({"grant_type": "authorization_code", "code": code, "redirect_uri": redirect})
    print("\nYour refresh token. Save it as the YAHOO_REFRESH_TOKEN secret:\n")
    print(tok["refresh_token"])


def league_key(y):
    lid = env("YAHOO_LEAGUE_ID")
    if ".l." in lid:
        return lid
    game_key = y.get("/game/nfl").findtext(".//game_key")
    return f"{game_key}.l.{lid}"


def weekly_points(y, key, week):
    out = {}
    for t in y.get(f"/league/{key}/teams/stats;type=week;week={week}").iter("team"):
        out[t.findtext("team_key")] = {
            "pts": num(t, "team_points/total", 0.0),
            "proj": num(t, "team_projected_points/total"),
        }
    return out


def roster(y, team_key, week):
    """Players on a team's roster that week, with the slot they're in and their points."""
    players = []
    path = f"/team/{team_key}/roster;week={week}/players/stats;type=week;week={week}"
    for p in y.get(path).iter("player"):
        players.append({
            "name": p.findtext("name/full") or "",
            "slot": p.findtext("selected_position/position") or "",
            "pos": p.findtext("display_position") or "",
            "nfl": p.findtext("editorial_team_abbr") or "",
            "status": p.findtext("status") or "",
            "pts": num(p, "player_points/total", 0.0),
        })
    return players


def fetch():
    out_path = env("OUT", "scores.json")
    reg_end = int(env("REG_SEASON_END", "14"))
    playoff_teams = int(env("PLAYOFF_TEAMS", "6"))
    byes = int(env("BYES", "2"))
    final_week = reg_end + 3

    tok = get_token({
        "grant_type": "refresh_token",
        "refresh_token": env("YAHOO_REFRESH_TOKEN"),
        "redirect_uri": env("YAHOO_REDIRECT_URI", "https://localhost:8080"),
    })
    y = Yahoo(tok["access_token"])
    key = league_key(y)

    standings = y.get(f"/league/{key}/standings")
    lg = standings.find(".//league")
    current = int(lg.findtext("current_week") or 1)

    teams = []
    for t in standings.iter("team"):
        seed = t.findtext("team_standings/playoff_seed")
        teams.append({
            "key": t.findtext("team_key"),
            "name": t.findtext("name"),
            "manager": t.findtext("managers/manager/nickname") or "",
            "wins": int(num(t, "team_standings/outcome_totals/wins", 0)),
            "losses": int(num(t, "team_standings/outcome_totals/losses", 0)),
            "ties": int(num(t, "team_standings/outcome_totals/ties", 0)),
            "yahooSeed": int(seed) if seed and seed.isdigit() else None,
        })

    # Regular-season points (weeks 1..reg_end) decide the seeds. Once the regular
    # season is over they never change, so reuse them from the last run.
    prev = {}
    try:
        with open(out_path) as f:
            prev = json.load(f)
    except (OSError, ValueError):
        pass
    reg = prev.get("regPoints") if prev.get("leagueKey") == key and current > reg_end else None
    if not reg:
        reg = {t["key"]: 0.0 for t in teams}
        for w in range(1, min(current, reg_end) + 1):
            for k, v in weekly_points(y, key, w).items():
                reg[k] = reg.get(k, 0.0) + (v["pts"] or 0.0)
        reg = {k: round(v, 2) for k, v in reg.items()}
    for t in teams:
        t["regPoints"] = reg.get(t["key"], 0.0)

    weeks = {}
    rosters = {}
    old_rosters = prev.get("rosters", {}) if prev.get("leagueKey") == key else {}
    for w in range(reg_end + 1, min(current, final_week) + 1):
        weeks[str(w)] = weekly_points(y, key, w)
        # Finished weeks don't change, so reuse their rosters; refresh the current week every run.
        if w < current and old_rosters.get(str(w)):
            rosters[str(w)] = old_rosters[str(w)]
        else:
            rosters[str(w)] = {t["key"]: roster(y, t["key"], w) for t in teams}

    data = {
        "demo": False,
        "league": {"name": lg.findtext("name"), "season": lg.findtext("season")},
        "leagueKey": key,
        "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "currentWeek": current,
        "isFinished": lg.findtext("is_finished") == "1",
        "regSeasonEnd": reg_end,
        "playoffTeams": playoff_teams,
        "byes": byes,
        "teams": teams,
        "regPoints": reg,
        "weeks": weeks,
        "rosters": rosters,
    }
    with open(out_path, "w") as f:
        json.dump(data, f, indent=1)
    print(f"Wrote {out_path}: {data['league']['name']}, week {current}, {len(teams)} teams")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "fetch"
    {"auth": auth, "fetch": fetch}.get(cmd, lambda: sys.exit(__doc__))()
