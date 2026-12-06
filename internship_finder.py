"""
Beginner-Friendly Tech & Game Dev Internship Finder
===================================================

This script fetches live internship listings from four free, public sources
(no API keys needed for the job feeds):
  1. SimplifyJobs Summer Internships (a community-maintained JSON list on GitHub)
  2. Arbeitnow Job Board API (a public REST API returning JSON job data)
  3. European Tech Opportunities (techopportunities.eu open JSON snapshot)
  4. Tech Internships Europe (cavlero/Tech-Internships-Europe GitHub table)

It filters the listings by:
  - Tech/game-dev keywords (e.g., 'software', 'game', 'unity', 'java', 'C++')
  - Student eligibility (BSc / Bachelor's students graduating Spring/Summer 2028)
  - Location + timing preferences, sorted by priority:
      1. Budapest, Hungary (onsite or any work mode)
      2. Bay Area (July-Aug / Summer onsite, or hybrid/remote)
      3. PNW (Washington / Oregon) (July-Aug / Summer onsite, or hybrid/remote)
      4. Rest of EU (July-Aug / Summer onsite, or hybrid/remote)
      5. Remote (anywhere else that allows remote work)

Results are printed to the terminal, logged to a Google Sheet named 'trackership'
(skipping duplicates), and sent to Discord via DISCORD_WEBHOOK_URL.

Setup:
    pip install -r requirements.txt

How to run:
    python internship_finder.py
"""

from datetime import date
import json
import os
import re

import gspread
from gspread.utils import ValidationConditionType, rowcol_to_a1
import requests
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Configuration — try editing these to customize your search!
# ---------------------------------------------------------------------------

# Keywords to look for (matching is case-insensitive).
KEYWORDS = ["software", "game", "unity", "java", "C++"]

# Limit how many results are printed in the terminal (None = print all).
MAX_RESULTS = 25

# Limit how many results are sent to Discord per run to avoid spamming your channel.
MAX_DISCORD_RESULTS = 10

# Toggle individual secondary location filters on/off independently.
ENABLE_PNW_FILTER = True
ENABLE_EU_FILTER = True
ENABLE_REMOTE_FILTER = True

# Google Sheets settings ("trackership" must be shared with the service account email).
SHEET_NAME = "trackership"
CREDENTIALS_FILE = "credentials.json"
SHEET_HEADERS = [
    "Date Added",
    "Priority",
    "Title",
    "Company",
    "Location",
    "Term",
    "Link",
    "Status",
]
STATUS_OPTIONS = [
    "not started",
    "in progress",
    "applied",
    "respond",
    "accepted",
]
DEFAULT_STATUS = STATUS_OPTIONS[0]

# Public data sources (all free and require no authentication).
SIMPLIFY_LIST_URL = (
    "https://raw.githubusercontent.com/SimplifyJobs/"
    "Summer2027-Internships/dev/.github/scripts/listings.json"
)
ARBEITNOW_API_URL = "https://www.arbeitnow.com/api/job-board-api"
TECHOPPORTUNITIES_EU_URL = "https://techopportunities.eu/open-opportunities.json"
CAVLERO_EU_README_URL = (
    "https://raw.githubusercontent.com/cavlero/"
    "Tech-Internships-Europe/main/README.md"
)

# ---------------------------------------------------------------------------
# Location & eligibility lookup patterns
# ---------------------------------------------------------------------------

# PNW (Washington / Oregon) location patterns.
# Exclude "Washington, DC" and "Portland, ME" so East Coast cities don't match PNW.
PNW_PATTERN = re.compile(
    r"\b("
    r"seattle|bellevue|redmond|kirkland|tacoma|bothell|everett|"
    r"portland(?!\s*,\s*(?:me|maine)\b)|beaverton|hillsboro|eugene|"
    r"oregon|pacific northwest|pnw"
    r")\b",
    re.IGNORECASE,
)
PNW_STATE_CODE_PATTERN = re.compile(r",\s*(WA|OR)\b")
WASHINGTON_STATE_PATTERN = re.compile(
    r"\bwashington\b(?!\s*,?\s*d\.?c\.?\b)",
    re.IGNORECASE,
)

# San Francisco Bay Area location patterns.
BAY_AREA_PATTERN = re.compile(
    r"\b("
    r"bay area|san francisco|san jose|palo alto|mountain view|sunnyvale|"
    r"menlo park|santa clara|cupertino|redwood city|san mateo|fremont|"
    r"oakland|berkeley|emeryville|milpitas|south san francisco|"
    r"foster city|burlingame|walnut creek|pleasanton|los gatos|campbell"
    r")\b",
    re.IGNORECASE,
)
BAY_AREA_CODE_PATTERN = re.compile(r"\bSF\b")

# All 27 European Union member states (plus common alternate names).
EU_COUNTRY_PATTERN = re.compile(
    r"\b("
    r"austria|belgium|bulgaria|croatia|cyprus|czechia|czech republic|"
    r"denmark|estonia|finland|france|germany|greece|hungary|ireland|"
    r"italy|latvia|lithuania|luxembourg|malta|netherlands|poland|"
    r"portugal|romania|slovakia|slovak republic|slovenia|spain|sweden"
    r")\b",
    re.IGNORECASE,
)

# Major EU cities (used when a job lists a city without a country, e.g. on Arbeitnow).
EU_CITY_PATTERN = re.compile(
    r"\b("
    r"amsterdam|rotterdam|utrecht|eindhoven|delft|berlin|munich|frankfurt|"
    r"hamburg|cologne|stuttgart|paris|lyon|nantes|rennes|toulouse|nice|"
    r"madrid|barcelona|valencia|milan|rome|turin|vienna|graz|brussels|"
    r"antwerp|ghent|warsaw|krakow|wroc[lł]aw|gdansk|prague|brno|dublin|"
    r"cork|stockholm|gothenburg|copenhagen|aarhus|helsinki|espoo|lisbon|"
    r"porto|budapest|bucharest|cluj|athens|sofia|tallinn|riga|vilnius|"
    r"bratislava|ljubljana|zagreb"
    r")\b",
    re.IGNORECASE,
)

# Matches US/Canada suffixes like "Vienna, VA" or "Dublin, OH" so they aren't
# mistaken for European cities.
US_CA_SUFFIX_PATTERN = re.compile(r",\s*[A-Z]{2}\b")

# Priority labels shown in terminal output, Google Sheets, and Discord embeds.
PRIORITY_LABELS = {
    1: "Priority 1: Budapest, Hungary",
    2: "Priority 2: Bay Area",
    3: "Priority 3: PNW",
    4: "Priority 4: Rest of EU",
    5: "Priority 5: Remote",
}


def load_discord_webhook_url():
    """Load DISCORD_WEBHOOK_URL from .env (or discordwebhook.env) if present."""
    load_dotenv()
    load_dotenv("discordwebhook.env")
    return os.getenv("DISCORD_WEBHOOK_URL", "").strip()


def fetch_json(url):
    """Download JSON data from a URL using requests and return Python objects."""
    headers = {"User-Agent": "InternshipFinder-LearningScript/1.0"}

    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as error:
        print(f"[Warning] Could not fetch {url}: {error}")
    except ValueError:
        print(f"[Warning] Response from {url} was not valid JSON")

    return None


def fetch_text(url):
    """Download raw text (such as a Markdown file) from a URL."""
    headers = {"User-Agent": "InternshipFinder-LearningScript/1.0"}

    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        return response.text
    except requests.RequestException as error:
        print(f"[Warning] Could not fetch {url}: {error}")

    return None


def strip_html(text):
    """Remove simple HTML tags from API descriptions so regex checks stay clean."""
    return re.sub(r"<[^>]+>", " ", text or "")


def clean_whitespace(text):
    """Collapse extra spaces and non-breaking spaces into single spaces."""
    return " ".join((text or "").split())


def format_locations(locations, max_items=3):
    """Turn a list of location strings into one readable line."""
    clean = [clean_whitespace(loc) for loc in locations if clean_whitespace(loc)]
    if not clean:
        return "Not specified"
    if len(clean) <= max_items:
        return ", ".join(clean)
    remaining = len(clean) - max_items
    return f"{', '.join(clean[:max_items])} (+{remaining} more)"


def normalize_internship(
    title,
    company,
    locations,
    link,
    extra_text="",
    terms=None,
    degrees=None,
    is_remote=False,
    description="",
):
    """Create a standard dictionary shape so all sources look the same."""
    clean_title = clean_whitespace(title)
    clean_company = clean_whitespace(company)
    clean_locations = [clean_whitespace(loc) for loc in locations if clean_whitespace(loc)]
    location_display = format_locations(clean_locations)
    clean_desc = clean_whitespace(strip_html(description))

    return {
        "title": clean_title,
        "company": clean_company,
        "locations": clean_locations,
        "location": location_display,
        "link": link.strip(),
        "terms": terms or [],
        "degrees": degrees or [],
        "is_remote": bool(is_remote),
        "description": clean_desc,
        "search_text": f"{clean_title} {clean_company} {location_display} {extra_text}",
    }


def fetch_simplify_internships():
    """Fetch active internships from the SimplifyJobs GitHub JSON list."""
    data = fetch_json(SIMPLIFY_LIST_URL)
    if not isinstance(data, list):
        return []

    active_listings = [
        item for item in data
        if item.get("active") and item.get("is_visible")
    ]
    active_listings.sort(key=lambda item: item.get("date_posted", 0), reverse=True)

    internships = []
    for item in active_listings:
        title = item.get("title") or "Untitled Role"
        company = item.get("company_name") or "Unknown Company"
        locations = item.get("locations") or []
        link = item.get("url") or ""
        category = item.get("category") or ""
        terms = item.get("terms") or []
        degrees = item.get("degrees") or []
        is_remote = any("remote" in loc.lower() for loc in locations)

        if link:
            internships.append(
                normalize_internship(
                    title=title,
                    company=company,
                    locations=locations,
                    link=link,
                    extra_text=category,
                    terms=terms,
                    degrees=degrees,
                    is_remote=is_remote,
                )
            )

    return internships


def fetch_arbeitnow_internships():
    """Fetch internship postings from the public Arbeitnow Job Board API."""
    payload = fetch_json(ARBEITNOW_API_URL)
    if not isinstance(payload, dict):
        return []

    jobs = payload.get("data", [])
    intern_pattern = re.compile(
        r"\b(intern|internship|praktikum|werkstudent)\b",
        re.IGNORECASE,
    )

    internships = []
    for job in jobs:
        title = job.get("title") or ""
        job_types = " ".join(job.get("job_types") or [])

        if not intern_pattern.search(f"{title} {job_types}"):
            continue

        company = job.get("company_name") or "Unknown Company"
        raw_location = (job.get("location") or "").strip()
        is_remote = bool(job.get("remote"))

        locations = []
        if raw_location:
            locations.append(
                f"{raw_location} (Remote)"
                if is_remote and "remote" not in raw_location.lower()
                else raw_location
            )
        elif is_remote:
            locations.append("Remote")

        link = job.get("url") or ""
        tags = " ".join(job.get("tags") or [])
        description = job.get("description") or ""

        if link:
            internships.append(
                normalize_internship(
                    title=title,
                    company=company,
                    locations=locations,
                    link=link,
                    extra_text=tags,
                    is_remote=is_remote,
                    description=description,
                )
            )

    return internships


def fetch_techopportunities_eu_internships():
    """Fetch European tech internships from techopportunities.eu JSON snapshot."""
    data = fetch_json(TECHOPPORTUNITIES_EU_URL)
    if not isinstance(data, list):
        return []

    internships = []
    for item in data:
        if item.get("employment_type") != "internship":
            continue

        title = item.get("title") or "Untitled Role"
        company = item.get("company") or "Unknown Company"
        raw_location = item.get("location") or ""
        link = item.get("link") or ""
        category = item.get("category") or ""
        industries = item.get("industries") or ""
        start_date = item.get("start_date")

        locations = [raw_location] if raw_location else []
        is_remote = "remote" in raw_location.lower() or "remote" in title.lower()
        terms = [start_date] if start_date else []

        if link:
            internships.append(
                normalize_internship(
                    title=title,
                    company=company,
                    locations=locations,
                    link=link,
                    extra_text=f"{category} {industries}",
                    terms=terms,
                    is_remote=is_remote,
                )
            )

    return internships


def fetch_cavlero_eu_internships():
    """Scrape European tech internships from cavlero/Tech-Internships-Europe README."""
    markdown = fetch_text(CAVLERO_EU_README_URL)
    if not markdown:
        return []

    link_pattern = re.compile(r"\[([^\]]+)\]\((https?://[^)]+)\)")
    internships = []

    for line in markdown.splitlines():
        if not line.startswith("|") or "[Apply]" not in line:
            continue

        # Markdown table columns: Company | Title | Location | Link | Date Posted
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) < 4:
            continue

        company_cell, title_cell, location_cell, link_cell = cells[:4]

        # Extract plain company name from **[Company](url)** if linked.
        company_match = link_pattern.search(company_cell)
        company = company_match.group(1) if company_match else company_cell.strip("* ")

        apply_match = link_pattern.search(link_cell)
        if not apply_match:
            continue
        apply_url = apply_match.group(2)

        locations = [location_cell] if location_cell else []
        is_remote = "remote" in location_cell.lower() or "remote" in title_cell.lower()

        internships.append(
            normalize_internship(
                title=title_cell,
                company=company,
                locations=locations,
                link=apply_url,
                is_remote=is_remote,
            )
        )

    return internships


def matches_keywords(internship, keywords):
    """Return True if at least one keyword matches using whole-word boundaries."""
    text = internship["search_text"]

    for keyword in keywords:
        pattern = r"(?<!\w)" + re.escape(keyword) + r"(?!\w)"
        if re.search(pattern, text, re.IGNORECASE):
            return True

    return False


def matches_bsc_2028(internship):
    """Keep roles open to BSc students graduating in Spring/Summer 2028.

    Public job feeds rarely include exact graduation dates in their JSON, so we:
      1. Require "Bachelor's" when a degree list is provided.
      2. Exclude Master's/PhD/MBA-only titles.
      3. Exclude roles explicitly requiring a different graduation year (e.g. 2026
         or 2027) unless 2028 is also accepted.
      4. Exclude already-expired 2025/2026-only terms.
    """
    degrees = internship["degrees"]
    if degrees and not any("bachelor" in d.lower() for d in degrees):
        return False

    title_and_desc = f"{internship['title']} {internship['description']}"

    # Exclude graduate-only roles unless undergraduate/Bachelor's is also mentioned.
    if re.search(r"\b(phd|master'?s|masters|mba|doctoral|postdoc)\b", internship["title"], re.IGNORECASE):
        if not re.search(r"\b(bs|bsc|bachelor|undergrad)\b", internship["title"], re.IGNORECASE):
            return False

    # Exclude listings explicitly restricted to graduating classes before 2028.
    grad_conflict = re.search(
        r"(graduat(?:ing|e)\s+(?:in\s+)?202[567]|class\s+of\s+202[567]|202[567]\s+grad)",
        title_and_desc,
        re.IGNORECASE,
    )
    if grad_conflict and "2028" not in title_and_desc:
        return False

    # Exclude listings whose only tagged terms are already in 2025/2026.
    terms = [t for t in internship["terms"] if t and t.upper() != "N/A"]
    if terms and all(re.search(r"\b202[56]\b", t) for t in terms):
        return False

    return True


def allows_hybrid_or_remote(internship):
    """Return True if the listing indicates remote or hybrid flexibility."""
    if internship["is_remote"]:
        return True
    combined = " ".join(internship["locations"]) + " " + internship["title"] + " " + internship["description"]
    return bool(re.search(r"\b(remote|hybrid)\b", combined, re.IGNORECASE))


def is_july_august_compatible(internship):
    """Check whether an internship fits a July-through-August onsite window.

    Because public internship feeds usually tag seasons (like "Summer 2027")
    rather than exact start/end dates, this returns a tuple:
      (is_compatible: bool, is_confirmed_summer: bool)
    """
    title_and_desc = f"{internship['title']} {internship['description']}"

    # Explicitly mentions July and August -> definite match.
    if re.search(r"\bjul(?:y)?\b", title_and_desc, re.IGNORECASE) and re.search(
        r"\baug(?:ust)?\b", title_and_desc, re.IGNORECASE
    ):
        # Reject long spans like "January - August" or "6 months".
        if re.search(r"\b(january|february|march|april|6\s*months?|12\s*months?)\b", title_and_desc, re.IGNORECASE):
            return False, False
        return True, True

    # Reject multi-month/off-season schedules explicitly written in the text.
    off_season_text = re.search(
        r"\b(6\s*months?|12\s*months?|year\s+in\s+industry|spring\s+202[78]|"
        r"fall\s+202[678]|winter\s+202[678]|autumn\s+202[678]|"
        r"starting\s+in\s+(?:jan|feb|mar|apr|sep|oct|nov|dec))\b",
        title_and_desc,
        re.IGNORECASE,
    )
    if off_season_text:
        return False, False

    terms = [t for t in internship["terms"] if t and t.upper() != "N/A"]
    if terms:
        has_summer_2027_plus = any(
            re.search(r"\b(?:summer|jul(?:y)?|aug(?:ust)?)\s*202[78]\b", t, re.IGNORECASE)
            for t in terms
        )
        return has_summer_2027_plus, has_summer_2027_plus

    # When term is "N/A" (common in Summer2027-Internships), keep it unless
    # disqualified above, and mark confirmed_summer=False so confirmed ones sort first.
    return True, False


def is_budapest_location(loc):
    """Return True if a location string refers to Budapest, Hungary."""
    return bool(re.search(r"\bbudapest\b", loc, re.IGNORECASE)) and not US_CA_SUFFIX_PATTERN.search(loc)


def is_pnw_location(loc):
    """Return True if a location string is in the Pacific Northwest (WA/OR)."""
    return bool(
        PNW_PATTERN.search(loc)
        or PNW_STATE_CODE_PATTERN.search(loc)
        or WASHINGTON_STATE_PATTERN.search(loc)
    )


def is_bay_area_location(loc):
    """Return True if a location string is in the San Francisco Bay Area."""
    return bool(
        BAY_AREA_PATTERN.search(loc)
        or BAY_AREA_CODE_PATTERN.search(loc)
    )


def is_eu_location(loc):
    """Return True if a location string is in an EU country."""
    if EU_COUNTRY_PATTERN.search(loc):
        return True
    # Only fall back to city names when there is no US/Canada state suffix (e.g. "Vienna, VA").
    if US_CA_SUFFIX_PATTERN.search(loc):
        return False
    return bool(EU_CITY_PATTERN.search(loc))


def is_remote_internship(internship):
    """Return True if the internship is remote."""
    return internship["is_remote"] or any(
        "remote" in loc.lower() for loc in internship["locations"]
    )


def classify_internship(internship):
    """Assign a priority tier (1-5) or return None if it doesn't match rules.

    Priority order:
      1: Budapest, Hungary (onsite or any work mode)
      2: Bay Area (July-Aug / Summer onsite, OR hybrid/remote)
      3: PNW (WA/OR) (July-Aug / Summer onsite, OR hybrid/remote)
      4: Rest of EU (July-Aug / Summer onsite, OR hybrid/remote)
      5: Remote anywhere else
    """
    locations = internship["locations"]
    hybrid_or_remote = allows_hybrid_or_remote(internship)
    july_aug_ok, confirmed_summer = is_july_august_compatible(internship)

    # Priority 1: Budapest, Hungary
    if any(is_budapest_location(loc) for loc in locations):
        return 1, confirmed_summer

    # Priority 2: San Francisco Bay Area
    if any(is_bay_area_location(loc) for loc in locations):
        if hybrid_or_remote or july_aug_ok:
            return 2, confirmed_summer

    # Priority 3: PNW (Washington / Oregon)
    if ENABLE_PNW_FILTER and any(is_pnw_location(loc) for loc in locations):
        if hybrid_or_remote or july_aug_ok:
            return 3, confirmed_summer

    # Priority 4: Rest of EU
    if ENABLE_EU_FILTER and any(is_eu_location(loc) for loc in locations):
        if hybrid_or_remote or july_aug_ok:
            return 4, confirmed_summer

    # Priority 5: Remote anywhere else
    if ENABLE_REMOTE_FILTER and is_remote_internship(internship):
        return 5, confirmed_summer

    return None


def filter_and_prioritize(internships, keywords):
    """Apply keyword, BSc/2028, and location/timing filters, then sort by priority."""
    matched = []

    for job in internships:
        if not matches_keywords(job, keywords):
            continue
        if not matches_bsc_2028(job):
            continue

        classification = classify_internship(job)
        if classification is None:
            continue

        priority, confirmed_summer = classification
        job["priority"] = priority
        job["priority_label"] = PRIORITY_LABELS[priority]
        job["confirmed_summer"] = confirmed_summer
        matched.append(job)

    # Sort by priority tier (1 -> 3), and confirmed Summer listings ahead of N/A.
    matched.sort(key=lambda job: (job["priority"], not job["confirmed_summer"]))
    return matched


def deduplicate_internships(internships):
    """Remove duplicate (title, company) pairs while preserving priority order."""
    seen = set()
    unique = []

    for internship in internships:
        key = (internship["title"].lower(), internship["company"].lower())
        if key not in seen:
            seen.add(key)
            unique.append(internship)

    return unique


def print_internships(internships, max_results=None):
    """Print matching internships neatly to the terminal."""
    total_found = len(internships)

    if total_found == 0:
        print("\nNo matching internships found with your filters.")
        return

    to_display = internships[:max_results] if max_results else internships

    print(f"\nFound {total_found} matching internships (showing {len(to_display)}):\n")
    print("-" * 70)

    for index, job in enumerate(to_display, start=1):
        terms_text = ", ".join(job["terms"]) if job["terms"] else "Unspecified"
        print(f"{index}. {job['title']} [{job['priority_label']}]")
        print(f"   Company:  {job['company']}")
        print(f"   Location: {job['location']}")
        print(f"   Term:     {terms_text}")
        print(f"   Link:     {job['link']}")
        print("-" * 70)


def build_discord_embed(job):
    """Format one internship into a clean Discord embed object."""
    terms_text = ", ".join(job["terms"]) if job["terms"] else "Unspecified"
    return {
        "title": job["title"][:256],
        "url": job["link"],
        "description": (
            f"**Priority:** {job['priority_label']}\n"
            f"**Company:** {job['company']}\n"
            f"**Location:** {job['location']}\n"
            f"**Term:** {terms_text}\n"
            f"[Apply here]({job['link']})"
        ),
        "color": 0x5865F2,
    }


def send_to_discord(internships, webhook_url, max_results=MAX_DISCORD_RESULTS):
    """Send matching internships to a Discord channel via webhook."""
    if not internships:
        return

    if not webhook_url:
        print(
            "\n[Info] DISCORD_WEBHOOK_URL is not set. "
            "Add it to your .env file to enable Discord alerts."
        )
        return

    total_found = len(internships)
    to_send = internships[:max_results] if max_results else internships
    embeds = [build_discord_embed(job) for job in to_send]

    for start in range(0, len(embeds), 10):
        batch = embeds[start:start + 10]
        payload = {"embeds": batch}

        if start == 0:
            payload["content"] = (
                f"Found **{total_found}** matching BSc internships "
                f"(showing top {len(to_send)} by location priority):"
            )

        try:
            response = requests.post(webhook_url, json=payload, timeout=15)
            response.raise_for_status()
        except requests.RequestException as error:
            print(f"\n[Warning] Failed to send Discord message: {error}")
            return

    print(f"\nSent {len(to_send)} internship(s) to Discord!")


def get_gspread_client():
    """Authenticate via GOOGLE_CREDENTIALS_JSON env var (CI) or credentials.json."""
    creds_json = os.getenv("GOOGLE_CREDENTIALS_JSON", "").strip()
    if creds_json:
        return gspread.service_account_from_dict(json.loads(creds_json))

    if os.path.exists(CREDENTIALS_FILE):
        return gspread.service_account(filename=CREDENTIALS_FILE)

    return None


def get_tracker_worksheet():
    """Open the 'trackership' Google Sheet and ensure the header row exists."""
    try:
        client = get_gspread_client()
        if client is None:
            print(
                f"\n[Info] Neither GOOGLE_CREDENTIALS_JSON nor '{CREDENTIALS_FILE}' "
                "was found. Skipping Google Sheets logging."
            )
            return None

        worksheet = client.open(SHEET_NAME).sheet1
        first_row = worksheet.row_values(1)
        if not first_row:
            worksheet.append_row(SHEET_HEADERS, value_input_option="USER_ENTERED")
        elif "Link" not in first_row and "Title" not in first_row:
            worksheet.insert_row(SHEET_HEADERS, index=1, value_input_option="USER_ENTERED")
        return worksheet
    except gspread.SpreadsheetNotFound:
        print(
            f"\n[Warning] Google Sheet '{SHEET_NAME}' was not found. "
            "Make sure it exists and is shared with the service account email in "
            f"{CREDENTIALS_FILE}."
        )
    except Exception as error:
        print(f"\n[Warning] Could not open Google Sheet '{SHEET_NAME}': {error}")

    return None


def sort_sheet_by_priority(
    worksheet,
    priority_col_index,
    date_col_index,
    total_rows,
    total_cols,
):
    """Sort all data rows by Priority ascending (1 -> 5), newest Date Added first."""
    if total_rows < 2:
        return

    end_cell = rowcol_to_a1(total_rows, max(total_cols, worksheet.col_count))
    sort_range = f"A2:{end_cell}"

    try:
        worksheet.sort(
            (priority_col_index + 1, "asc"),
            (date_col_index + 1, "des"),
            range=sort_range,
        )
    except Exception as error:
        print(f"\n[Warning] Could not sort '{SHEET_NAME}' by priority: {error}")


def apply_status_dropdown(worksheet, status_col_index, total_rows):
    """Add a Google Sheets dropdown menu on the Status column for all data rows."""
    if total_rows < 2:
        return

    start_cell = rowcol_to_a1(2, status_col_index + 1)
    end_cell = rowcol_to_a1(total_rows, status_col_index + 1)
    dropdown_range = f"{start_cell}:{end_cell}"

    try:
        worksheet.add_validation(
            dropdown_range,
            ValidationConditionType.one_of_list,
            STATUS_OPTIONS,
            showCustomUi=True,
            strict=True,
        )
    except Exception as error:
        print(f"\n[Warning] Could not apply Status dropdown ({dropdown_range}): {error}")


def log_new_internships_to_sheet(internships):
    """Append unseen internships to 'trackership' and return only the new ones."""
    if not internships:
        return []

    worksheet = get_tracker_worksheet()
    if worksheet is None:
        return internships

    existing_rows = worksheet.get_all_values()
    has_header = bool(existing_rows and ("Link" in existing_rows[0] or "Title" in existing_rows[0]))
    headers = existing_rows[0] if has_header else SHEET_HEADERS
    data_rows = existing_rows[1:] if has_header else existing_rows

    # Look up columns by header name (with defaults matching SHEET_HEADERS).
    date_col = headers.index("Date Added") if "Date Added" in headers else 0
    priority_col = headers.index("Priority") if "Priority" in headers else 1
    title_col = headers.index("Title") if "Title" in headers else 2
    company_col = headers.index("Company") if "Company" in headers else 3
    link_col = headers.index("Link") if "Link" in headers else 6
    status_col = headers.index("Status") if "Status" in headers else 7

    seen_links = set()
    seen_roles = set()
    for row in data_rows:
        if len(row) > link_col and row[link_col].strip():
            seen_links.add(row[link_col].strip())
        if len(row) > max(title_col, company_col):
            role_key = (row[title_col].strip().lower(), row[company_col].strip().lower())
            if all(role_key):
                seen_roles.add(role_key)

    today = date.today().isoformat()
    new_jobs = []
    rows_to_add = []

    for job in internships:
        role_key = (job["title"].lower(), job["company"].lower())
        if job["link"] in seen_links or role_key in seen_roles:
            continue

        seen_links.add(job["link"])
        seen_roles.add(role_key)
        new_jobs.append(job)

        terms_text = ", ".join(job["terms"]) if job["terms"] else "Unspecified"
        rows_to_add.append([
            today,
            job["priority_label"],
            job["title"],
            job["company"],
            job["location"],
            terms_text,
            job["link"],
            DEFAULT_STATUS,
        ])

    if rows_to_add:
        try:
            worksheet.append_rows(rows_to_add, value_input_option="USER_ENTERED")
            print(f"\nLogged {len(rows_to_add)} new internship(s) to '{SHEET_NAME}'.")
        except Exception as error:
            print(f"\n[Warning] Failed to write rows to '{SHEET_NAME}': {error}")
            return internships
    else:
        print(f"\nNo new internships to add to '{SHEET_NAME}' (all already logged).")

    total_rows = max(len(existing_rows), 1) + len(rows_to_add)
    sort_sheet_by_priority(worksheet, priority_col, date_col, total_rows, len(headers))
    apply_status_dropdown(worksheet, status_col, total_rows)

    return new_jobs


def main():
    """Run the full pipeline: fetch -> filter -> print -> Sheets -> Discord."""
    print("Fetching internships from public sources...")
    print(f"Filtering with keywords: {', '.join(KEYWORDS)}")

    # 1. Fetch listings from all public US and EU sources.
    all_internships = []
    all_internships.extend(fetch_techopportunities_eu_internships())
    all_internships.extend(fetch_cavlero_eu_internships())
    all_internships.extend(fetch_simplify_internships())
    all_internships.extend(fetch_arbeitnow_internships())
    print(f"Loaded {len(all_internships)} active internship listings.")

    # 2. Apply keyword, BSc/2028, and location/timing filters, sorted by priority.
    prioritized = filter_and_prioritize(all_internships, KEYWORDS)

    # 3. Remove duplicate postings within this run while keeping priority order.
    unique_matches = deduplicate_internships(prioritized)

    # 4. Display the results in the terminal.
    print_internships(unique_matches, max_results=MAX_RESULTS)

    # 5. Log unseen internships to Google Sheets ('trackership') and get only new ones.
    new_matches = log_new_internships_to_sheet(unique_matches)

    # 6. Send newly discovered internships to Discord if configured.
    if new_matches:
        webhook_url = load_discord_webhook_url()
        send_to_discord(new_matches, webhook_url, max_results=MAX_DISCORD_RESULTS)
    elif unique_matches:
        print("Skipping Discord notification (no new roles since last run).")


if __name__ == "__main__":
    main()
