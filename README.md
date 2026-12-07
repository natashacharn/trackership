# Trackership — Automated Internship Finder & Tracker

[![CI Tests](https://github.com/natashacharn/trackership/actions/workflows/ci.yml/badge.svg)](https://github.com/natashacharn/trackership/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Trackership automatically fetches software engineering and game development internships from US and European public sources, filters them by your keywords, degree/graduation rules, and location/timing priorities, logs unseen roles to Google Sheets, and sends Discord notifications for newly discovered listings.

## Features

- **4 Free, Public Job Sources (No Job-Board API Keys Needed)**
  1. [SimplifyJobs Summer 2027 Internships](https://github.com/SimplifyJobs/Summer2027-Internships) (`listings.json`)
  2. [Arbeitnow Job Board API](https://www.arbeitnow.com/api/job-board-api) (public European/remote job feed)
  3. [European Tech Opportunities](https://techopportunities.eu/) (`open-opportunities.json`)
  4. [cavlero/Tech-Internships-Europe](https://github.com/cavlero/Tech-Internships-Europe) (curated European tech internship table)
- **Configurable Filtering & Prioritization (`config.json`)**
  - Whole-word keyword matching (so `"java"` won't match `"JavaScript"` and `"unity"` won't match `"Community"`, while `"C++"` still matches).
  - Configurable student eligibility (`degree_level`, `graduation_year`, `summer_only_onsite`, `target_years`).
  - Ordered `location_priorities` (default: `budapest` → `bay_area` → `pnw` → `eu` → `remote`).
- **Google Sheets Logging**
  - Logs unseen roles with `Date Added`, `Priority`, `Title`, `Company`, `Location`, `Term`, `Link`, and `Status`.
  - Prevents duplicates across runs by `Link` and `(Title, Company)`.
  - Automatically sorts rows ascending by Priority (`Priority 1` at the top) and applies a `Status` dropdown (`not started`, `in progress`, `applied`, `respond`, `accepted`).
- **Discord Webhook Alerts**
  - Sends clean embeds for newly discovered roles only (`MAX_DISCORD_RESULTS` per run), skipping duplicates.
- **Automated Daily Runs + CI**
  - [`.github/workflows/daily_internships.yml`](.github/workflows/daily_internships.yml) runs daily at `07:00 UTC` (08:00 CET / 09:00 CEST) and supports manual triggers.
  - [`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs syntax checks and unit tests on every push and pull request.

## Project Structure

```text
trackership/
├── internship_finder.py          # CLI entrypoint (--dry-run, --keywords, --config, etc.)
├── tracker/
│   ├── config.py                 # AppConfig and config.json loader
│   ├── models.py                 # Typed Internship dataclass
│   ├── sources.py                # 4 public job-feed fetchers & parsers
│   ├── filters.py                # Keyword, degree, timing, and region priority filters
│   ├── sheets.py                 # Google Sheets logging, sorting, and Status dropdowns
│   └── notifiers.py              # Terminal output and Discord webhook embeds
├── tests/
│   ├── test_filters.py           # Unit tests for filtering and edge cases
│   └── test_sources.py           # Unit tests for source parsers and Discord embeds
├── config.json                   # Active settings (customize or copy from config.example.json)
├── config.example.json           # Starter configuration template
├── .env.example                  # Example environment variables
├── requirements.txt              # Python dependencies
└── LICENSE                       # MIT License
```

## Quick Start

1. **Install dependencies**

   ```powershell
   pip install -r requirements.txt
   ```

2. **Test immediately in terminal-only mode (`--dry-run`)**

   ```powershell
   python internship_finder.py --dry-run
   ```

   Override keywords or config anytime from the command line:

   ```powershell
   python internship_finder.py --dry-run --keywords python backend game --max-results 10
   ```

3. **Customize `config.json`**

   Copy `config.example.json` to `config.json` (or edit `config.json` directly) to set your own `keywords`, `degree_level` (`"bachelor"`, `"master"`, or `"any"`), `graduation_year`, `location_priorities`, and `sheet_name`.

4. **Enable Discord Webhook (optional)**

   Copy `.env.example` to `.env` and add your webhook URL:

   ```env
   DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/your-webhook-id/your-webhook-token
   ```

5. **Enable Google Sheets Logging (optional)**

   - Enable **Google Sheets API** and **Google Drive API** in Google Cloud Console.
   - Create a Service Account, download its JSON key, and save it as `credentials.json` in the project root.
   - Create a Google Sheet matching `sheet_name` in `config.json` and share it (**Editor** access) with the `client_email` inside `credentials.json`.

6. **Run the full pipeline**

   ```powershell
   python internship_finder.py
   ```

## CLI Options

- `--config PATH` — Path to a custom JSON config file (default: `config.json`)
- `--keywords KW ...` — Override search keywords for this run
- `--max-results N` — Limit how many matches print to the terminal
- `--sheet-name NAME` — Override the target Google Sheet name
- `--dry-run` — Print matches to the terminal only (skip Google Sheets and Discord)
- `--no-sheets` — Skip Google Sheets logging
- `--no-discord` — Skip Discord notifications

## Running Tests

```powershell
python -m unittest discover -s tests -v
```

## Automated Cloud Runs (GitHub Actions)

Add two Repository Secrets under **Settings → Secrets and variables → Actions**:

- `DISCORD_WEBHOOK_URL` — Your Discord webhook URL
- `GOOGLE_CREDENTIALS_JSON` — Full JSON contents of `credentials.json`

## License

Licensed under the [MIT License](LICENSE).
