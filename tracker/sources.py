"""Public job-board and GitHub list fetchers + parsers."""

import re
from typing import Any

import requests

from tracker.config import AppConfig
from tracker.models import Internship

REQUEST_HEADERS = {"User-Agent": "Trackership-InternshipFinder/1.0"}


def fetch_json(url: str) -> Any:
    """Download JSON data from a URL and return parsed Python objects."""
    try:
        response = requests.get(url, headers=REQUEST_HEADERS, timeout=15)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as error:
        print(f"[Warning] Could not fetch {url}: {error}")
    except ValueError:
        print(f"[Warning] Response from {url} was not valid JSON")

    return None


def fetch_text(url: str) -> str | None:
    """Download raw text (such as a Markdown table) from a URL."""
    try:
        response = requests.get(url, headers=REQUEST_HEADERS, timeout=15)
        response.raise_for_status()
        return response.text
    except requests.RequestException as error:
        print(f"[Warning] Could not fetch {url}: {error}")

    return None


def strip_html(text: str | None) -> str:
    """Remove simple HTML tags from API descriptions."""
    return re.sub(r"<[^>]+>", " ", text or "")


def clean_whitespace(text: str | None) -> str:
    """Collapse repeated whitespace and non-breaking spaces into single spaces."""
    return " ".join((text or "").split())


def format_locations(locations: list[str], max_items: int = 3) -> str:
    """Turn a list of location strings into one readable line."""
    clean = [clean_whitespace(loc) for loc in locations if clean_whitespace(loc)]
    if not clean:
        return "Not specified"
    if len(clean) <= max_items:
        return ", ".join(clean)
    remaining = len(clean) - max_items
    return f"{', '.join(clean[:max_items])} (+{remaining} more)"


def normalize_internship(
    title: str,
    company: str,
    locations: list[str],
    link: str,
    extra_text: str = "",
    terms: list[str] | None = None,
    degrees: list[str] | None = None,
    is_remote: bool = False,
    description: str = "",
    source: str = "",
) -> Internship:
    """Create a normalized Internship object so all sources share one shape."""
    clean_title = clean_whitespace(title)
    clean_company = clean_whitespace(company)
    clean_locations = [clean_whitespace(loc) for loc in locations if clean_whitespace(loc)]
    location_display = format_locations(clean_locations)
    clean_desc = clean_whitespace(strip_html(description))

    return Internship(
        title=clean_title,
        company=clean_company,
        locations=clean_locations,
        location=location_display,
        link=link.strip(),
        terms=terms or [],
        degrees=degrees or [],
        is_remote=bool(is_remote),
        description=clean_desc,
        search_text=f"{clean_title} {clean_company} {location_display} {extra_text}",
        source=source,
    )


def parse_simplify_listings(data: Any) -> list[Internship]:
    """Parse active listings from SimplifyJobs listings.json payload."""
    if not isinstance(data, list):
        return []

    active_listings = [
        item for item in data
        if isinstance(item, dict) and item.get("active") and item.get("is_visible")
    ]
    active_listings.sort(key=lambda item: item.get("date_posted", 0), reverse=True)

    internships: list[Internship] = []
    for item in active_listings:
        link = item.get("url") or ""
        if not link:
            continue

        locations = item.get("locations") or []
        internships.append(
            normalize_internship(
                title=item.get("title") or "Untitled Role",
                company=item.get("company_name") or "Unknown Company",
                locations=locations,
                link=link,
                extra_text=item.get("category") or "",
                terms=item.get("terms") or [],
                degrees=item.get("degrees") or [],
                is_remote=any("remote" in loc.lower() for loc in locations),
                source="SimplifyJobs",
            )
        )
    return internships


def parse_arbeitnow_jobs(payload: Any) -> list[Internship]:
    """Parse internship listings from Arbeitnow Job Board API response."""
    if not isinstance(payload, dict):
        return []

    jobs = payload.get("data", [])
    intern_pattern = re.compile(
        r"\b(intern|internship|praktikum|werkstudent)\b",
        re.IGNORECASE,
    )

    internships: list[Internship] = []
    for job in jobs:
        if not isinstance(job, dict):
            continue

        title = job.get("title") or ""
        job_types = " ".join(job.get("job_types") or [])
        if not intern_pattern.search(f"{title} {job_types}"):
            continue

        link = job.get("url") or ""
        if not link:
            continue

        raw_location = (job.get("location") or "").strip()
        is_remote = bool(job.get("remote"))

        locations: list[str] = []
        if raw_location:
            locations.append(
                f"{raw_location} (Remote)"
                if is_remote and "remote" not in raw_location.lower()
                else raw_location
            )
        elif is_remote:
            locations.append("Remote")

        internships.append(
            normalize_internship(
                title=title,
                company=job.get("company_name") or "Unknown Company",
                locations=locations,
                link=link,
                extra_text=" ".join(job.get("tags") or []),
                is_remote=is_remote,
                description=job.get("description") or "",
                source="Arbeitnow",
            )
        )
    return internships


def parse_techopportunities_eu(data: Any) -> list[Internship]:
    """Parse internship listings from techopportunities.eu JSON snapshot."""
    if not isinstance(data, list):
        return []

    internships: list[Internship] = []
    for item in data:
        if not isinstance(item, dict) or item.get("employment_type") != "internship":
            continue

        link = item.get("link") or ""
        if not link:
            continue

        title = item.get("title") or "Untitled Role"
        raw_location = item.get("location") or ""
        category = item.get("category") or ""
        industries = item.get("industries") or ""
        start_date = item.get("start_date")

        internships.append(
            normalize_internship(
                title=title,
                company=item.get("company") or "Unknown Company",
                locations=[raw_location] if raw_location else [],
                link=link,
                extra_text=f"{category} {industries}",
                terms=[start_date] if start_date else [],
                is_remote="remote" in raw_location.lower() or "remote" in title.lower(),
                source="techopportunities.eu",
            )
        )
    return internships


def parse_cavlero_markdown(markdown: str | None) -> list[Internship]:
    """Parse Markdown table rows from cavlero/Tech-Internships-Europe README."""
    if not markdown:
        return []

    link_pattern = re.compile(r"\[([^\]]+)\]\((https?://[^)]+)\)")
    internships: list[Internship] = []

    for line in markdown.splitlines():
        if not line.startswith("|") or "[Apply]" not in line:
            continue

        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) < 4:
            continue

        company_cell, title_cell, location_cell, link_cell = cells[:4]
        company_match = link_pattern.search(company_cell)
        company = company_match.group(1) if company_match else company_cell.strip("* ")

        apply_match = link_pattern.search(link_cell)
        if not apply_match:
            continue

        internships.append(
            normalize_internship(
                title=title_cell,
                company=company,
                locations=[location_cell] if location_cell else [],
                link=apply_match.group(2),
                is_remote="remote" in location_cell.lower() or "remote" in title_cell.lower(),
                source="Tech-Internships-Europe",
            )
        )
    return internships


def fetch_all_internships(config: AppConfig) -> list[Internship]:
    """Fetch and combine internship listings from all configured public sources."""
    all_internships: list[Internship] = []
    all_internships.extend(parse_techopportunities_eu(fetch_json(config.techopportunities_eu_url)))
    all_internships.extend(parse_cavlero_markdown(fetch_text(config.cavlero_eu_readme_url)))
    all_internships.extend(parse_simplify_listings(fetch_json(config.simplify_list_url)))
    all_internships.extend(parse_arbeitnow_jobs(fetch_json(config.arbeitnow_api_url)))
    return all_internships
