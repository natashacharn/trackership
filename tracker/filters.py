"""Keyword, student eligibility, location, timing, and priority filters."""

import re

from tracker.config import AppConfig, REGION_DISPLAY_NAMES
from tracker.models import Internship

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

# Major EU cities (used when a job lists a city without a country, e.g. Arbeitnow).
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

# Matches US/Canada suffixes like "Vienna, VA" or "Dublin, OH".
US_CA_SUFFIX_PATTERN = re.compile(r",\s*[A-Z]{2}\b")


def matches_keywords(internship: Internship, keywords: list[str]) -> bool:
    """Return True if at least one keyword matches using whole-word boundaries."""
    if not keywords:
        return True

    for keyword in keywords:
        pattern = r"(?<!\w)" + re.escape(keyword) + r"(?!\w)"
        if re.search(pattern, internship.search_text, re.IGNORECASE):
            return True

    return False


def matches_student_profile(internship: Internship, config: AppConfig) -> bool:
    """Filter listings by configured degree level, graduation year, and active years."""
    degree_level = (config.degree_level or "any").lower()
    title_and_desc = f"{internship.title} {internship.description}"

    if degree_level == "bachelor":
        if internship.degrees and not any("bachelor" in d.lower() for d in internship.degrees):
            return False

        if re.search(r"\b(phd|master'?s|masters|mba|doctoral|postdoc)\b", internship.title, re.IGNORECASE):
            if not re.search(r"\b(bs|bsc|bachelor|undergrad)\b", internship.title, re.IGNORECASE):
                return False
    elif degree_level == "master":
        if internship.degrees and not any("master" in d.lower() for d in internship.degrees):
            return False

    if config.graduation_year:
        target_grad = str(config.graduation_year)
        prior_years = "|".join(str(y) for y in range(2024, config.graduation_year))
        if prior_years:
            grad_conflict = re.search(
                rf"(graduat(?:ing|e)\s+(?:in\s+)?(?:{prior_years})|class\s+of\s+(?:{prior_years})|(?:{prior_years})\s+grad)",
                title_and_desc,
                re.IGNORECASE,
            )
            if grad_conflict and target_grad not in title_and_desc:
                return False

    # Exclude listings whose only tagged terms are strictly earlier than target_years.
    if config.target_years:
        min_year = min(config.target_years)
        terms = [t for t in internship.terms if t and t.upper() != "N/A"]
        if terms:
            year_matches = [re.findall(r"\b(20\d{2})\b", t) for t in terms]
            parsed_years = [int(y) for group in year_matches for y in group]
            if parsed_years and max(parsed_years) < min_year:
                return False

    return True


def allows_hybrid_or_remote(internship: Internship) -> bool:
    """Return True if the listing indicates remote or hybrid flexibility."""
    if internship.is_remote:
        return True
    combined = " ".join(internship.locations) + " " + internship.title + " " + internship.description
    return bool(re.search(r"\b(remote|hybrid)\b", combined, re.IGNORECASE))


def is_july_august_compatible(internship: Internship, target_years: list[int] | None = None) -> tuple[bool, bool]:
    """Check whether an internship fits a July-through-August onsite window.

    Returns (is_compatible, is_confirmed_summer).
    """
    title_and_desc = f"{internship.title} {internship.description}"
    years_pattern = "|".join(str(y) for y in (target_years or [2027, 2028]))

    if re.search(r"\bjul(?:y)?\b", title_and_desc, re.IGNORECASE) and re.search(
        r"\baug(?:ust)?\b", title_and_desc, re.IGNORECASE
    ):
        if re.search(r"\b(january|february|march|april|6\s*months?|12\s*months?)\b", title_and_desc, re.IGNORECASE):
            return False, False
        return True, True

    off_season_text = re.search(
        r"\b(6\s*months?|12\s*months?|year\s+in\s+industry|spring\s+202[78]|"
        r"fall\s+202[678]|winter\s+202[678]|autumn\s+202[678]|"
        r"starting\s+in\s+(?:jan|feb|mar|apr|sep|oct|nov|dec))\b",
        title_and_desc,
        re.IGNORECASE,
    )
    if off_season_text:
        return False, False

    terms = [t for t in internship.terms if t and t.upper() != "N/A"]
    if terms:
        has_summer_target = any(
            re.search(rf"\b(?:summer|jul(?:y)?|aug(?:ust)?)\s*(?:{years_pattern})\b", t, re.IGNORECASE)
            for t in terms
        )
        return has_summer_target, has_summer_target

    return True, False


def is_budapest_location(loc: str) -> bool:
    """Return True if a location string refers to Budapest, Hungary."""
    return bool(re.search(r"\bbudapest\b", loc, re.IGNORECASE)) and not US_CA_SUFFIX_PATTERN.search(loc)


def is_pnw_location(loc: str) -> bool:
    """Return True if a location string is in the Pacific Northwest (WA/OR)."""
    return bool(
        PNW_PATTERN.search(loc)
        or PNW_STATE_CODE_PATTERN.search(loc)
        or WASHINGTON_STATE_PATTERN.search(loc)
    )


def is_bay_area_location(loc: str) -> bool:
    """Return True if a location string is in the San Francisco Bay Area."""
    return bool(BAY_AREA_PATTERN.search(loc) or BAY_AREA_CODE_PATTERN.search(loc))


def is_eu_location(loc: str) -> bool:
    """Return True if a location string is in an EU country."""
    if EU_COUNTRY_PATTERN.search(loc):
        return True
    if US_CA_SUFFIX_PATTERN.search(loc):
        return False
    return bool(EU_CITY_PATTERN.search(loc))


def is_remote_internship(internship: Internship) -> bool:
    """Return True if the internship allows remote work."""
    return internship.is_remote or any("remote" in loc.lower() for loc in internship.locations)


def matches_region(internship: Internship, region: str, config: AppConfig) -> tuple[bool, bool]:
    """Check if an internship matches a named location priority region."""
    hybrid_or_remote = allows_hybrid_or_remote(internship)
    july_aug_ok, confirmed_summer = is_july_august_compatible(internship, config.target_years)
    timing_ok = True if not config.summer_only_onsite else (hybrid_or_remote or july_aug_ok)

    if region == "budapest":
        return any(is_budapest_location(loc) for loc in internship.locations), confirmed_summer
    if region == "bay_area":
        return (
            any(is_bay_area_location(loc) for loc in internship.locations) and timing_ok,
            confirmed_summer,
        )
    if region == "pnw":
        return (
            any(is_pnw_location(loc) for loc in internship.locations) and timing_ok,
            confirmed_summer,
        )
    if region == "eu":
        return (
            any(is_eu_location(loc) for loc in internship.locations) and timing_ok,
            confirmed_summer,
        )
    if region == "remote":
        return is_remote_internship(internship), confirmed_summer
    return False, False


def classify_internship(internship: Internship, config: AppConfig) -> tuple[int, str, bool] | None:
    """Return (priority_rank, priority_label, confirmed_summer) or None."""
    for rank, region in enumerate(config.location_priorities, start=1):
        matched, confirmed_summer = matches_region(internship, region, config)
        if matched:
            display_name = REGION_DISPLAY_NAMES.get(region, region.title())
            return rank, f"Priority {rank}: {display_name}", confirmed_summer

    return None


def filter_and_prioritize(internships: list[Internship], config: AppConfig) -> list[Internship]:
    """Apply keyword, student profile, and location/timing filters, sorted by priority."""
    matched: list[Internship] = []

    for job in internships:
        if not matches_keywords(job, config.keywords):
            continue
        if not matches_student_profile(job, config):
            continue

        classification = classify_internship(job, config)
        if classification is None:
            continue

        priority, priority_label, confirmed_summer = classification
        job.priority = priority
        job.priority_label = priority_label
        job.confirmed_summer = confirmed_summer
        matched.append(job)

    matched.sort(key=lambda job: (job.priority, not job.confirmed_summer))
    return matched


def deduplicate_internships(internships: list[Internship]) -> list[Internship]:
    """Remove duplicate (title, company) pairs while preserving priority order."""
    seen: set[tuple[str, str]] = set()
    unique: list[Internship] = []

    for internship in internships:
        key = (internship.title.lower(), internship.company.lower())
        if key not in seen:
            seen.add(key)
            unique.append(internship)

    return unique
