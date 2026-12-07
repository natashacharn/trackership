"""Unit tests for source parsers and Discord embed formatting."""

import unittest

from tracker.notifiers import build_discord_embed
from tracker.sources import (
    parse_arbeitnow_jobs,
    parse_cavlero_markdown,
    parse_simplify_listings,
    parse_techopportunities_eu,
)


class TestSourcesAndNotifiers(unittest.TestCase):
    def test_parse_simplify_listings_filters_inactive_and_sorts_newest(self) -> None:
        payload = [
            {
                "title": "Old Intern",
                "company_name": "OldCo",
                "locations": ["SF"],
                "url": "https://old.example",
                "active": True,
                "is_visible": True,
                "date_posted": 100,
                "terms": ["Summer 2027"],
                "degrees": ["Bachelor's"],
            },
            {
                "title": "Closed Intern",
                "company_name": "ClosedCo",
                "locations": ["SF"],
                "url": "https://closed.example",
                "active": False,
                "is_visible": True,
                "date_posted": 300,
            },
            {
                "title": "New Intern",
                "company_name": "NewCo",
                "locations": ["Budapest, Hungary"],
                "url": "https://new.example",
                "active": True,
                "is_visible": True,
                "date_posted": 200,
            },
        ]

        parsed = parse_simplify_listings(payload)
        self.assertEqual([j.title for j in parsed], ["New Intern", "Old Intern"])

    def test_parse_arbeitnow_jobs(self) -> None:
        payload = {
            "data": [
                {
                    "title": "Senior Backend Engineer (International)",
                    "company_name": "SkipCo",
                    "location": "Berlin",
                    "remote": False,
                    "url": "https://skip.example",
                    "job_types": ["Full Time"],
                },
                {
                    "title": "Game Developer Intern",
                    "company_name": "PlayCo",
                    "location": "Berlin",
                    "remote": True,
                    "url": "https://play.example",
                    "job_types": ["Intern"],
                    "tags": ["Unity", "C++"],
                },
            ]
        }

        parsed = parse_arbeitnow_jobs(payload)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].location, "Berlin (Remote)")
        self.assertTrue(parsed[0].is_remote)

    def test_parse_techopportunities_eu_and_cavlero(self) -> None:
        eu_json = [
            {
                "company": "Formlabs",
                "title": "Software Engineer Intern",
                "location": "Budapest, Budapest, Hungary",
                "link": "https://www.linkedin.com/jobs/view/123",
                "category": "software-engineering",
                "employment_type": "internship",
                "start_date": "July 2027",
            },
            {
                "company": "OtherCo",
                "title": "New Grad SWE",
                "location": "Berlin, Germany",
                "link": "https://www.linkedin.com/jobs/view/456",
                "employment_type": "new-grad",
            },
        ]
        eu_parsed = parse_techopportunities_eu(eu_json)
        self.assertEqual(len(eu_parsed), 1)
        self.assertEqual(eu_parsed[0].terms, ["July 2027"])

        cavlero_md = (
            "| Company | Title | Location | Link | Date Posted |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| **[EY](https://ey.com)** | Junior\xa0Java Developer | Katowice, Poland | "
            "[Apply](https://careers.ey.com/123) | Dec 04 |\n"
        )
        cav_parsed = parse_cavlero_markdown(cavlero_md)
        self.assertEqual(len(cav_parsed), 1)
        self.assertEqual(cav_parsed[0].company, "EY")
        self.assertEqual(cav_parsed[0].title, "Junior Java Developer")
        self.assertEqual(cav_parsed[0].link, "https://careers.ey.com/123")

    def test_build_discord_embed(self) -> None:
        job = parse_techopportunities_eu([
            {
                "company": "Formlabs",
                "title": "Software Engineer Intern",
                "location": "Budapest, Hungary",
                "link": "https://example.com/apply",
                "employment_type": "internship",
                "start_date": "Summer 2027",
            }
        ])[0]
        job.priority_label = "Priority 1: Budapest, Hungary"

        embed = build_discord_embed(job)
        self.assertEqual(embed["title"], "Software Engineer Intern")
        self.assertEqual(embed["url"], "https://example.com/apply")
        self.assertIn("**Company:** Formlabs", embed["description"])
        self.assertIn("[Apply here](https://example.com/apply)", embed["description"])


if __name__ == "__main__":
    unittest.main()
