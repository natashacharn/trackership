"""Unit tests for keyword, degree, timing, and location filtering."""

import unittest

from tracker.config import AppConfig
from tracker.filters import (
    classify_internship,
    deduplicate_internships,
    filter_and_prioritize,
    is_bay_area_location,
    is_budapest_location,
    is_eu_location,
    is_july_august_compatible,
    is_pnw_location,
    matches_keywords,
    matches_student_profile,
)
from tracker.sources import normalize_internship


class TestFilters(unittest.TestCase):
    def setUp(self) -> None:
        self.config = AppConfig()

    def test_keyword_word_boundaries(self) -> None:
        java_job = normalize_internship("Java Developer Intern", "Acme", ["Berlin, Germany"], "https://a.com")
        js_job = normalize_internship("JavaScript Frontend Intern", "Acme", ["Berlin, Germany"], "https://b.com")
        community_job = normalize_internship("Community Intern", "Acme", ["Berlin, Germany"], "https://c.com")
        cpp_job = normalize_internship("Embedded C/C++ Intern", "Acme", ["Seattle, WA"], "https://d.com")

        self.assertTrue(matches_keywords(java_job, ["java"]))
        self.assertFalse(matches_keywords(js_job, ["java"]))
        self.assertFalse(matches_keywords(community_job, ["unity"]))
        self.assertTrue(matches_keywords(cpp_job, ["C++"]))

    def test_location_edge_cases(self) -> None:
        self.assertTrue(is_budapest_location("Budapest, Budapest, Hungary"))
        self.assertTrue(is_bay_area_location("Palo Alto, CA"))
        self.assertTrue(is_bay_area_location("SF"))
        self.assertTrue(is_pnw_location("Seattle, WA"))
        self.assertTrue(is_pnw_location("Portland, OR"))
        self.assertFalse(is_pnw_location("Washington, DC"))
        self.assertFalse(is_pnw_location("Portland, ME"))
        self.assertTrue(is_eu_location("Berlin, Germany"))
        self.assertFalse(is_eu_location("Vienna, VA"))
        self.assertFalse(is_eu_location("Dublin, OH"))

    def test_student_profile_and_timing(self) -> None:
        bsc_summer = normalize_internship(
            "Software Intern", "Co", ["Seattle, WA"], "https://a.com",
            terms=["Summer 2027"], degrees=["Bachelor's"],
        )
        phd_only = normalize_internship(
            "Software PhD Intern", "Co", ["Seattle, WA"], "https://b.com",
            terms=["Summer 2027"], degrees=["PhD"],
        )
        grad_2026 = normalize_internship(
            "Software Intern", "Co", ["Seattle, WA"], "https://c.com",
            terms=["Summer 2027"], degrees=["Bachelor's"], description="Must be graduating in 2026.",
        )
        fall_onsite = normalize_internship(
            "Software Intern", "Co", ["Seattle, WA"], "https://d.com",
            terms=["Fall 2027"], degrees=["Bachelor's"],
        )
        fall_hybrid = normalize_internship(
            "Software Intern (Hybrid)", "Co", ["Seattle, WA"], "https://e.com",
            terms=["Fall 2027"], degrees=["Bachelor's"],
        )
        eu_july = normalize_internship(
            "Software Intern", "Co", ["Berlin, Germany"], "https://f.com",
            terms=["July 2027"],
        )
        eu_six_months = normalize_internship(
            "Software Intern", "Co", ["Berlin, Germany"], "https://g.com",
            description="Starting in April 2027 for 6 months.",
        )

        self.assertTrue(matches_student_profile(bsc_summer, self.config))
        self.assertFalse(matches_student_profile(phd_only, self.config))
        self.assertFalse(matches_student_profile(grad_2026, self.config))

        self.assertIsNotNone(classify_internship(bsc_summer, self.config))
        self.assertIsNone(classify_internship(fall_onsite, self.config))
        self.assertEqual(classify_internship(fall_hybrid, self.config)[0], 3)
        self.assertEqual(classify_internship(eu_july, self.config)[0], 4)
        self.assertIsNone(classify_internship(eu_six_months, self.config))
        self.assertTrue(is_july_august_compatible(eu_july, [2027, 2028])[0])

    def test_custom_priority_order_and_deduplication(self) -> None:
        custom = AppConfig(
            keywords=["software"],
            degree_level="any",
            graduation_year=None,
            location_priorities=["remote", "bay_area"],
        )
        jobs = [
            normalize_internship("Software Intern", "BayCo", ["SF"], "https://1.com", terms=["Summer 2027"]),
            normalize_internship("Software Intern", "RemCo", ["Remote in USA"], "https://2.com", terms=["Summer 2027"]),
            normalize_internship("Software Intern", "RemCo", ["Remote in USA"], "https://3.com", terms=["Summer 2027"]),
            normalize_internship("Software Intern", "NYC", ["New York, NY"], "https://4.com", terms=["Summer 2027"]),
        ]

        prioritized = filter_and_prioritize(jobs, custom)
        unique = deduplicate_internships(prioritized)

        self.assertEqual(len(unique), 2)
        self.assertEqual(unique[0].company, "RemCo")
        self.assertEqual(unique[0].priority_label, "Priority 1: Remote")
        self.assertEqual(unique[1].company, "BayCo")
        self.assertEqual(unique[1].priority_label, "Priority 2: Bay Area")


if __name__ == "__main__":
    unittest.main()
