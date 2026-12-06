# Trackership — Automated Internship Finder & Tracker

Trackership is a beginner-friendly Python script that automatically fetches software engineering and game development internships from US and European public sources, filters them by your keywords, student eligibility, and location/timing priorities, logs unseen roles to a Google Sheet, and sends Discord alerts for newly discovered listings.

## Features

- **4 Free, Public Job Sources (No Job-Board API Keys Needed)**
  1. [SimplifyJobs Summer 2027 Internships](https://github.com/SimplifyJobs/Summer2027-Internships) (`listings.json`)
  2. [Arbeitnow Job Board API](https://www.arbeitnow.com/api/job-board-api) (public European/remote job feed)
  3. [European Tech Opportunities](https://techopportunities.eu/) (`open-opportunities.json`)
  4. [cavlero/Tech-Internships-Europe](https://github.com/cavlero/Tech-Internships-Europe) (curated European tech internship table)
- **Keyword & Student Eligibility Filtering**
  - Matches configurable keywords (`KEYWORDS = ["software", "game", "unity", "java", "C++"]`) using whole-word regex boundaries (so `"java"` won't match `"JavaScript"` and `"unity"` won't match `"Community"`, while `"C++"` still matches).
  - Filters for BSc / Bachelor's students graduating in Spring/Summer 2028 (excludes Master's/PhD/MBA-only listings, pre-2028 graduation restrictions, and expired 2025/2026 terms).
- **Location & Timing Prioritization**
  1. **Priority 1: Budapest, Hungary** — onsite or any work mode
  2. **Priority 2: Bay Area** — July–August / Summer onsite, or hybrid/remote
  3. **Priority 3: PNW** (Washington / Oregon) — July–August / Summer onsite, or hybrid/remote *(toggleable via `ENABLE_PNW_FILTER`)*
  4. **Priority 4: Rest of EU** — July–August / Summer onsite, or hybrid/remote *(toggleable via `ENABLE_EU_FILTER`)*
  5. **Priority 5: Remote** — remote roles anywhere else *(toggleable via `ENABLE_REMOTE_FILTER`)*
- **Google Sheets Logging (`trackership`)**
  - Logs new roles to a Google Sheet named `trackership` with columns: `Date Added`, `Priority`, `Title`, `Company`, `Location`, `Term`, `Link`, `Status`.
  - Prevents duplicates across runs by checking existing `Link` URLs and `(Title, Company)` pairs.
  - Sorts all rows automatically so `Priority 1` stays at the top (`Priority 1` → `Priority 5`, newest `Date Added` first within each priority).
  - Applies a `Status` dropdown menu on every row with options: `not started`, `in progress`, `applied`, `respond`, `accepted`.
- **Discord Webhook Notifications**
  - Sends clean Discord embeds for newly discovered internships (up to `MAX_DISCORD_RESULTS = 10` per run) with clickable titles, company, location, term, priority, and application link.
  - Skips Discord notifications when no new roles have appeared since the previous run.
- **Daily GitHub Actions Automation**
  - Runs automatically every morning via [`.github/workflows/daily_internships.yml`](.github/workflows/daily_internships.yml) at `07:00 UTC` (08:00 AM CET / 09:00 AM CEST in Budapest), or anytime manually using **Run workflow**.

## Project Structure

- `internship_finder.py` — Main script (fetching, filtering, sorting, Google Sheets logging, Discord alerts)
- `requirements.txt` — Python dependencies (`gspread`, `python-dotenv`, `requests`)
- `.github/workflows/daily_internships.yml` — Scheduled daily GitHub Actions workflow
- `.gitignore` — Excludes `.env` files, `credentials.json`, virtual environments, and `__pycache__`

## Local Setup

1. **Install dependencies**

   ```powershell
   pip install -r requirements.txt
   ```

2. **Configure Discord Webhook (optional)**

   Create a `.env` (or `discordwebhook.env`) file in the project root:

   ```env
   DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/your-webhook-url
   ```

3. **Configure Google Sheets (optional)**

   - Enable **Google Sheets API** and **Google Drive API** in Google Cloud Console.
   - Create a Service Account, download its JSON key, and save it as `credentials.json` in the project root.
   - Create a Google Sheet named `trackership` and share it (**Editor** access) with the `client_email` from `credentials.json`.

4. **Run the script**

   ```powershell
   python internship_finder.py
   ```

## Automated Cloud Runs (GitHub Actions)

Add two Repository Secrets under **Settings → Secrets and variables → Actions**:

- `DISCORD_WEBHOOK_URL` — Your Discord webhook URL
- `GOOGLE_CREDENTIALS_JSON` — Full JSON contents of `credentials.json`

Once set, the workflow runs daily at `07:00 UTC` and can also be triggered manually from the **Actions** tab.

## Customization

Edit the constants at the top of `internship_finder.py` to customize your search:

- `KEYWORDS` — List of tech/game-dev keywords to match
- `MAX_RESULTS` — Number of results printed in the terminal (`None` for all)
- `MAX_DISCORD_RESULTS` — Max new internships sent to Discord per run
- `ENABLE_PNW_FILTER`, `ENABLE_EU_FILTER`, `ENABLE_REMOTE_FILTER` — Independently toggle secondary location filters on/off
- `SHEET_NAME` and `STATUS_OPTIONS` — Customize the Google Sheet name or dropdown options
