"""Configuration loading and defaults for Trackership."""

from dataclasses import dataclass, field
import json
import os
from typing import Any

DEFAULT_KEYWORDS = ["software", "game", "unity", "java", "C++"]
DEFAULT_PRIORITIES = ["budapest", "bay_area", "pnw", "eu", "remote"]
DEFAULT_STATUS_OPTIONS = [
    "not started",
    "in progress",
    "applied",
    "respond",
    "accepted",
]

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

REGION_DISPLAY_NAMES = {
    "budapest": "Budapest, Hungary",
    "bay_area": "Bay Area",
    "pnw": "PNW",
    "eu": "Rest of EU",
    "remote": "Remote",
}


@dataclass
class AppConfig:
    """Runtime settings loaded from config.json and/or CLI arguments."""

    keywords: list[str] = field(default_factory=lambda: list(DEFAULT_KEYWORDS))
    max_results: int | None = 25
    max_discord_results: int = 10
    degree_level: str = "bachelor"
    graduation_year: int | None = 2028
    summer_only_onsite: bool = True
    target_years: list[int] = field(default_factory=lambda: [2027, 2028])
    location_priorities: list[str] = field(default_factory=lambda: list(DEFAULT_PRIORITIES))
    sheet_name: str = "trackership"
    credentials_file: str = "credentials.json"
    status_options: list[str] = field(default_factory=lambda: list(DEFAULT_STATUS_OPTIONS))
    simplify_list_url: str = SIMPLIFY_LIST_URL
    arbeitnow_api_url: str = ARBEITNOW_API_URL
    techopportunities_eu_url: str = TECHOPPORTUNITIES_EU_URL
    cavlero_eu_readme_url: str = CAVLERO_EU_README_URL


def load_config(config_path: str = "config.json") -> AppConfig:
    """Load settings from a JSON config file, falling back to defaults."""
    config = AppConfig()
    if not config_path or not os.path.exists(config_path):
        return config

    with open(config_path, "r", encoding="utf-8") as handle:
        raw: dict[str, Any] = json.load(handle)

    if "keywords" in raw and isinstance(raw["keywords"], list):
        config.keywords = [str(k) for k in raw["keywords"] if str(k).strip()]
    if "max_results" in raw:
        config.max_results = raw["max_results"]
    if "max_discord_results" in raw and isinstance(raw["max_discord_results"], int):
        config.max_discord_results = raw["max_discord_results"]
    if "degree_level" in raw and raw["degree_level"]:
        config.degree_level = str(raw["degree_level"]).lower()
    if "graduation_year" in raw:
        config.graduation_year = raw["graduation_year"]
    if "summer_only_onsite" in raw:
        config.summer_only_onsite = bool(raw["summer_only_onsite"])
    if "target_years" in raw and isinstance(raw["target_years"], list):
        config.target_years = [int(y) for y in raw["target_years"]]
    if "location_priorities" in raw and isinstance(raw["location_priorities"], list):
        config.location_priorities = [
            str(region).strip().lower()
            for region in raw["location_priorities"]
            if str(region).strip()
        ]
    if "sheet_name" in raw and raw["sheet_name"]:
        config.sheet_name = str(raw["sheet_name"])
    if "credentials_file" in raw and raw["credentials_file"]:
        config.credentials_file = str(raw["credentials_file"])
    if "status_options" in raw and isinstance(raw["status_options"], list) and raw["status_options"]:
        config.status_options = [str(opt) for opt in raw["status_options"]]

    # Environment variable override makes CI/container setups easy.
    env_sheet = os.getenv("TRACKERSHIP_SHEET_NAME", "").strip()
    if env_sheet:
        config.sheet_name = env_sheet

    return config
