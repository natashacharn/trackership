"""Data models for Trackership."""

from dataclasses import dataclass, field


@dataclass
class Internship:
    """Normalized representation of an internship listing across all sources."""

    title: str
    company: str
    locations: list[str]
    location: str
    link: str
    terms: list[str] = field(default_factory=list)
    degrees: list[str] = field(default_factory=list)
    is_remote: bool = False
    description: str = ""
    search_text: str = ""
    source: str = ""
    priority: int = 99
    priority_label: str = ""
    confirmed_summer: bool = False

    def term_display(self) -> str:
        """Return a comma-separated term string or 'Unspecified'."""
        return ", ".join(self.terms) if self.terms else "Unspecified"
