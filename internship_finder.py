"""
Beginner-Friendly Tech & Game Dev Internship Finder
===================================================

This script fetches live internship listings from two free, public sources
(no API keys needed for the job feeds):
  1. SimplifyJobs Summer Internships (a community-maintained JSON list on GitHub)
  2. Arbeitnow Job Board API (a public REST API returning JSON job data)

It filters the listings by keywords you care about (like 'software', 'game',
'unity', 'java', or 'C++'), prints each match to the terminal, and sends a
clean summary to a Discord channel via a webhook URL stored in your .env file.

Setup:
    pip install -r requirements.txt

How to run:
    python internship_finder.py
"""

import os
import re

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

# Public data sources (both return JSON and require no authentication).
SIMPLIFY_LIST_URL = (
    "https://raw.githubusercontent.com/SimplifyJobs/"
    "Summer2027-Internships/dev/.github/scripts/listings.json"
)
ARBEITNOW_API_URL = "https://www.arbeitnow.com/api/job-board-api"


def load_discord_webhook_url():
    """Load DISCORD_WEBHOOK_URL from .env (or discordwebhook.env) if present."""
    # load_dotenv() reads key=value pairs from .env into os.environ.
    # Checking discordwebhook.env as a fallback supports custom .env filenames.
    load_dotenv()
    load_dotenv("discordwebhook.env")
    return os.getenv("DISCORD_WEBHOOK_URL", "").strip()


def fetch_json(url):
    """Download JSON data from a URL using requests and return Python objects.

    Returns the parsed JSON (usually a dict or list), or None if a network
    or parsing error occurs.
    """
    headers = {"User-Agent": "InternshipFinder-LearningScript/1.0"}

    try:
        # timeout=15 prevents the script from hanging forever if a site is slow.
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as error:
        print(f"[Warning] Could not fetch {url}: {error}")
    except ValueError:
        print(f"[Warning] Response from {url} was not valid JSON")

    return None


def normalize_internship(title, company, location, link, extra_text=""):
    """Create a standard dictionary shape so all sources look the same.

    Different APIs use different field names (e.g., 'url' vs 'link').
    Normalizing them into one consistent dictionary makes filtering,
    printing, and sending to Discord much simpler.
    """
    clean_location = location.strip() if location else ""
    return {
        "title": title.strip(),
        "company": company.strip(),
        "location": clean_location or "Not specified",
        "link": link.strip(),
        # Combine fields into one string that we will search for keywords.
        "search_text": f"{title} {company} {clean_location} {extra_text}",
    }


def format_locations(locations, max_items=3):
    """Turn a list of location strings into one readable line."""
    clean = [loc.strip() for loc in locations if loc and loc.strip()]
    if not clean:
        return "Not specified"
    if len(clean) <= max_items:
        return ", ".join(clean)
    remaining = len(clean) - max_items
    return f"{', '.join(clean[:max_items])} (+{remaining} more)"


def fetch_simplify_internships():
    """Fetch active internships from the SimplifyJobs GitHub JSON list."""
    data = fetch_json(SIMPLIFY_LIST_URL)
    if not isinstance(data, list):
        return []

    # Keep only listings that are still open ('active') and public ('is_visible').
    active_listings = [
        item for item in data
        if item.get("active") and item.get("is_visible")
    ]

    # Sort newest postings first using the Unix timestamp 'date_posted'.
    active_listings.sort(key=lambda item: item.get("date_posted", 0), reverse=True)

    internships = []
    for item in active_listings:
        title = item.get("title") or "Untitled Role"
        company = item.get("company_name") or "Unknown Company"
        location = format_locations(item.get("locations") or [])
        link = item.get("url") or ""
        category = item.get("category") or ""

        if link:
            internships.append(
                normalize_internship(title, company, location, link, extra_text=category)
            )

    return internships


def fetch_arbeitnow_internships():
    """Fetch internship postings from the public Arbeitnow Job Board API."""
    payload = fetch_json(ARBEITNOW_API_URL)
    if not isinstance(payload, dict):
        return []

    # Arbeitnow wraps its list of jobs inside the "data" key.
    jobs = payload.get("data", [])

    # This API includes full-time jobs too, so we first check if a listing
    # looks like an internship (including German terms like Praktikum/Werkstudent).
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
        location = (job.get("location") or "").strip()
        if job.get("remote") and "remote" not in location.lower():
            location = f"{location} (Remote)" if location else "Remote"

        link = job.get("url") or ""
        tags = " ".join(job.get("tags") or [])

        if link:
            internships.append(
                normalize_internship(title, company, location, link, extra_text=tags)
            )

    return internships


def matches_keywords(internship, keywords):
    """Return True if at least one keyword matches the internship text.

    Why use regex instead of simple `keyword in text`?
    A plain substring check would match 'java' inside 'JavaScript', or
    'unity' inside 'Community'. Using (?<!\\w) and (?!\\w) checks that no
    letter/number/underscore touches the keyword, while still working for
    symbols like 'C++'.
    """
    text = internship["search_text"]

    for keyword in keywords:
        pattern = r"(?<!\w)" + re.escape(keyword) + r"(?!\w)"
        if re.search(pattern, text, re.IGNORECASE):
            return True

    return False


def deduplicate_internships(internships):
    """Remove duplicate (title, company) pairs while preserving order."""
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
        print("\nNo matching internships found. Try adding more keywords!")
        return

    # Slice the list if max_results is set.
    to_display = internships[:max_results] if max_results else internships

    print(f"\nFound {total_found} matching internships (showing {len(to_display)}):\n")
    print("-" * 70)

    for index, job in enumerate(to_display, start=1):
        print(f"{index}. {job['title']}")
        print(f"   Company:  {job['company']}")
        print(f"   Location: {job['location']}")
        print(f"   Link:     {job['link']}")
        print("-" * 70)


def build_discord_embed(job):
    """Format one internship into a clean Discord embed object.

    In Discord embeds:
      - Setting 'title' + 'url' makes the job title clickable.
      - Markdown links like [Apply here](url) also become clickable buttons/text.
    """
    return {
        "title": job["title"][:256],  # Discord titles max out at 256 characters.
        "url": job["link"],
        "description": (
            f"**Company:** {job['company']}\n"
            f"**Location:** {job['location']}\n"
            f"[Apply here]({job['link']})"
        ),
        "color": 0x5865F2,  # Discord "Blurple" accent bar on the left.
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

    # Discord allows up to 10 embeds per webhook message, so we send in chunks.
    for start in range(0, len(embeds), 10):
        batch = embeds[start:start + 10]
        payload = {"embeds": batch}

        # Add a summary header on the first message only.
        if start == 0:
            payload["content"] = (
                f"Found **{total_found}** matching internships "
                f"(showing top {len(to_send)}):"
            )

        try:
            response = requests.post(webhook_url, json=payload, timeout=15)
            response.raise_for_status()
        except requests.RequestException as error:
            print(f"\n[Warning] Failed to send Discord message: {error}")
            return

    print(f"\nSent {len(to_send)} internship(s) to Discord!")


def main():
    """Run the full pipeline: fetch -> filter -> deduplicate -> print -> Discord."""
    print("Fetching internships from public sources...")
    print(f"Filtering with keywords: {', '.join(KEYWORDS)}")

    # 1. Fetch listings from both public sources.
    all_internships = []
    all_internships.extend(fetch_simplify_internships())
    all_internships.extend(fetch_arbeitnow_internships())
    print(f"Loaded {len(all_internships)} active internship listings.")

    # 2. Keep only listings matching at least one keyword.
    filtered = [
        job for job in all_internships
        if matches_keywords(job, KEYWORDS)
    ]

    # 3. Remove duplicate postings (e.g., same role listed for multiple cities).
    unique_matches = deduplicate_internships(filtered)

    # 4. Display the results in the terminal.
    print_internships(unique_matches, max_results=MAX_RESULTS)

    # 5. Send matching internships to Discord if DISCORD_WEBHOOK_URL is configured.
    webhook_url = load_discord_webhook_url()
    send_to_discord(unique_matches, webhook_url, max_results=MAX_DISCORD_RESULTS)


# This ensures main() only runs when you execute this file directly
# (and not if you import its functions into another Python file later).
if __name__ == "__main__":
    main()
