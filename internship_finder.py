"""
Beginner-Friendly Tech & Game Dev Internship Finder
===================================================

This script fetches live internship listings from two free, public sources
(no API keys or extra libraries required):
  1. SimplifyJobs Summer Internships (a community-maintained JSON list on GitHub)
  2. Arbeitnow Job Board API (a public REST API returning JSON job data)

It filters the listings by keywords you care about (like 'software', 'game',
'unity', 'java', or 'C++') and prints each match's title, company, and link.

How to run:
    python internship_finder.py
"""

import json
import re
import urllib.error
import urllib.request

# ---------------------------------------------------------------------------
# Configuration — try editing these to customize your search!
# ---------------------------------------------------------------------------

# Keywords to look for (matching is case-insensitive).
KEYWORDS = ["software", "game", "unity", "java", "C++"]

# Limit how many results are printed so your terminal stays readable.
# Set this to None if you want to print every single match.
MAX_RESULTS = 25

# Public data sources (both return JSON and require no authentication).
SIMPLIFY_LIST_URL = (
    "https://raw.githubusercontent.com/SimplifyJobs/"
    "Summer2027-Internships/dev/.github/scripts/listings.json"
)
ARBEITNOW_API_URL = "https://www.arbeitnow.com/api/job-board-api"


def fetch_json(url):
    """Download JSON data from a URL and convert it into Python objects.

    Returns the parsed JSON (usually a dict or list), or None if a network
    or parsing error occurs.
    """
    # Adding a User-Agent header is good practice so servers know a real client
    # is making the request (some sites block Python's default header).
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "InternshipFinder-LearningScript/1.0"},
    )

    try:
        # Open the URL with a 15-second timeout so the script doesn't hang.
        with urllib.request.urlopen(request, timeout=15) as response:
            raw_text = response.read().decode("utf-8")
            return json.loads(raw_text)
    except urllib.error.URLError as error:
        print(f"[Warning] Could not reach {url}: {error.reason}")
    except TimeoutError:
        print(f"[Warning] Request timed out for {url}")
    except json.JSONDecodeError:
        print(f"[Warning] Response from {url} was not valid JSON")

    return None


def normalize_internship(title, company, link, extra_text=""):
    """Create a standard dictionary shape so all sources look the same.

    Different APIs use different field names (e.g., 'url' vs 'link').
    Normalizing them into one consistent dictionary makes filtering and
    printing much simpler.
    """
    return {
        "title": title.strip(),
        "company": company.strip(),
        "link": link.strip(),
        # Combine fields into one string that we will search for keywords.
        "search_text": f"{title} {company} {extra_text}",
    }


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
        link = item.get("url") or ""
        category = item.get("category") or ""

        if link:
            internships.append(
                normalize_internship(title, company, link, extra_text=category)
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
        link = job.get("url") or ""
        tags = " ".join(job.get("tags") or [])

        if link:
            internships.append(
                normalize_internship(title, company, link, extra_text=tags)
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
        print(f"   Company: {job['company']}")
        print(f"   Link:    {job['link']}")
        print("-" * 70)


def main():
    """Run the full pipeline: fetch -> filter -> deduplicate -> print."""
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


# This ensures main() only runs when you execute this file directly
# (and not if you import its functions into another Python file later).
if __name__ == "__main__":
    main()
