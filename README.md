# League playoff scoreboard

A scoreboard for our custom playoff rules, laid out like an LED odds board. Free to run on GitHub Pages, and anyone with the link can view it.

It works in two modes:
- **Manual (now):** the commissioner taps **Edit** on the page, types the points and taps **Save**. Everyone sees the update within about a minute.
- **Live (once Yahoo approves the API app):** a scheduled job pulls scores, lineups and player points from Yahoo every minute during games.

## Files
- `index.html`: the scoreboard page, with the edit screen. The playoff rules live in its `compute()` function.
- `scores.json`: the data the page shows. Created on your first save.
- `yahoo_scores.py`: pulls standings, weekly points and lineups from Yahoo into `scores.json` (live mode).
- `.github/workflows/update-scores.yml`: runs that script on a schedule. It does nothing until the Yahoo secrets are added.

## Rules it applies
- 6 of the 8 teams make the playoffs. Seeds go by regular-season total points (weeks 1–14).
- Seeds 1 and 2 get a bye in week 15.
- Week 15: seeds 3–6 play. The two highest scores advance.
- Week 16: the two byes plus the two survivors. The two highest scores advance.
- Week 17: championship. The higher score wins.
- Ties go to the higher seed.

---

## Part 1: Put the scoreboard online (about 10 minutes, no Yahoo needed)

1. Make a free account at https://github.com.
2. Click **+** (top right), then **New repository**. Give it a name, such as `playoffs`, choose **Public**, and click **Create repository**.
3. Click **uploading an existing file**. Unzip the folder on your computer, then drag in everything in it, including the `.github` folder. Click **Commit changes**.
   - On a Mac, the `.github` folder is hidden: press Cmd+Shift+. in Finder to show it.
   - If dragging the folder doesn't work, add the workflow later with **Add file → Create new file**, named `.github/workflows/update-scores.yml`, and paste in its contents.
4. **Settings → Pages**. Under "Build and deployment", set Source to **Deploy from a branch**, Branch to `main`, folder `/ (root)`, and click **Save**.
5. Wait a minute. Your scoreboard is at `https://YOUR-USERNAME.github.io/playoffs/`. This is the link to share with the league.

## Part 2: Make the key that lets you save from your phone (about 3 minutes)

1. On GitHub: your profile picture → **Settings** → **Developer settings** (at the bottom of the left menu) → **Personal access tokens** → **Fine-grained tokens** → **Generate new token**.
2. Name it `scoreboard`. Expiration: 90 days is plenty for the playoffs.
3. Repository access: **Only select repositories**, then pick your scoreboard repository.
4. Permissions → Repository permissions → **Contents: Read and write**.
5. Click **Generate token** and copy it. It starts with `github_pat_`.

The key can only change files in that one repository. It's kept only in the browser on the device where you enter it, and never goes into the page or the repository.

## Part 3: Enter your league and update scores

1. Open your scoreboard link on your phone and tap **Edit**.
2. Open **GitHub connection** and paste your key. The username and repository fill in automatically.
3. Open **Teams and season totals**. Enter each team's name, record and regular-season points (Yahoo's "Points For" through week 14). You only do this once.
4. Pick the **week being played**, type each team's points, and tap **Save**.

To update during games, tap Edit, change the points and tap Save. When a week ends, enter the final scores, then switch "Week being played" to the next week. The page works out who advances.

Tip: add the page to your phone's home screen to get to it quickly.

---

## Part 4 (later): Switch to live Yahoo scores

Once Yahoo approves your developer app:

1. In your Yahoo app, set the Redirect URI to `https://localhost:8080`, with **Fantasy Sports → Read** permission. Copy the **Client ID** and **Client Secret**.
2. On a computer with Python 3, run:
   ```
   export YAHOO_CLIENT_ID=...      # on Windows: set YAHOO_CLIENT_ID=...
   export YAHOO_CLIENT_SECRET=...
   python yahoo_scores.py auth
   ```
   Open the link it prints and click Agree. Then copy the address of the page that fails to load and paste it in. It prints a refresh token.
3. Your league ID is the number in your league's URL: `football.fantasysports.yahoo.com/f1/123456` → `123456`.
4. In the repository: **Settings → Secrets and variables → Actions** → add `YAHOO_CLIENT_ID`, `YAHOO_CLIENT_SECRET`, `YAHOO_REFRESH_TOKEN` and `YAHOO_LEAGUE_ID`.
5. **Actions** tab → **Update scores** → **Run workflow**.

From then on, scores, lineups and player points update every minute during games, and the board trails Yahoo by about 1–3 minutes. Manual edits still work, but the next Yahoo update will overwrite them.

## Notes
- The repository must stay public: GitHub Pages is free for public repositories, and so is the scheduled job's run time.
- To test the page on your computer: `python -m http.server` in this folder, then open http://localhost:8000.
