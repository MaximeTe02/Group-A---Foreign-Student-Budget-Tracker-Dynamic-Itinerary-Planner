"""
Tests for the Taipei places database (LR_database.py) and the rating filter
(rating_filter.py), plus their connection to re_balancer.py.

Run from the project folder with:  python -m unittest test_rating_filter.py
"""

import os
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_DIR))

# The app creates users.db in the current folder. Run the tests in a temporary
# folder so they never touch the real database.
_ORIGINAL_CWD = os.getcwd()
_TMP_DIR = tempfile.TemporaryDirectory()
os.chdir(_TMP_DIR.name)

import LR_database  # noqa: E402
import rating_filter  # noqa: E402
import re_balancer  # noqa: E402


def tearDownModule():
    os.chdir(_ORIGINAL_CWD)
    _TMP_DIR.cleanup()


# Made-up places, so the filter tests do not depend on the real data.
# Typical (median) paid Food price = NT$ 150, so "pricey" Food means more than NT$ 300.
SAMPLE = pd.DataFrame(
    [
        (1, "Cheap Good Noodles", "Da'an", "Yongkang St", "Food", 150, 4.3),
        (2, "Cheap Bad Noodles", "Da'an", "Yongkang St", "Food", 120, 3.6),
        (3, "Pricey Average Bistro", "Da'an", "Dongmen", "Food", 900, 4.2),
        (4, "Pricey Excellent Bistro", "Xinyi", "Xinyi", "Food", 900, 4.7),
        (5, "Gongguan Snack", "Zhongzheng", "Gongguan", "Food", 80, 4.1),
        (6, "Free Park", "Da'an", "Da'an", "Leisure", 0, 4.5),
        (7, "Ticketed Museum", "Shilin", "Shilin", "Leisure", 300, 4.0),
        (8, "Borderline Market", "Da'an", "Shida", "Night Market", 200, 4.0),
        (9, "Gongguan Market", "Zhongzheng", "Gongguan", "Night Market", 250, 4.1),
    ],
    columns=["place_id", "name", "district", "area", "category", "avg_cost_ntd", "star_rating"],
)


def names(df):
    return set(df["name"])


class RatingFilterTests(unittest.TestCase):
    def test_report_case_5_daan_with_budget_cap_200(self):
        """Report test case 5: Da'an venues, cap NT$ 200 -> only rating >= 4.0 and cost <= 200."""
        kept = rating_filter.find_places(location="Da'an", max_cost=200, places=SAMPLE)
        self.assertEqual(names(kept), {"Cheap Good Noodles", "Free Park", "Borderline Market"})
        self.assertTrue((kept["district"] == "Da'an").all())
        self.assertTrue((kept["star_rating"] >= 4.0).all())
        self.assertTrue((kept["avg_cost_ntd"] <= 200).all())

    def test_low_rated_place_is_removed_with_reason(self):
        kept, removed = rating_filter.find_places(places=SAMPLE, return_removed=True)
        self.assertNotIn("Cheap Bad Noodles", names(kept))
        reason = removed.set_index("name").loc["Cheap Bad Noodles", "reason"]
        self.assertIn("3.6 stars", reason)

    def test_exactly_the_minimum_rating_is_kept(self):
        kept = rating_filter.find_places(places=SAMPLE)
        self.assertIn("Borderline Market", names(kept))  # rated exactly 4.0

    def test_overpriced_removed_unless_rating_is_excellent(self):
        kept, removed = rating_filter.find_places(places=SAMPLE, return_removed=True)
        self.assertNotIn("Pricey Average Bistro", names(kept))  # 900 > 2 x 150 and only 4.2 stars
        self.assertIn("Pricey Excellent Bistro", names(kept))   # same price, but 4.7 stars
        self.assertIn("pricey for its rating", removed.set_index("name").loc["Pricey Average Bistro", "reason"])

    def test_overpriced_check_can_be_switched_off(self):
        kept = rating_filter.find_places(places=SAMPLE, exclude_overpriced=False)
        self.assertIn("Pricey Average Bistro", names(kept))

    def test_typical_price_does_not_change_with_the_district(self):
        """Choosing a district must not change which places count as pricey."""
        kept = rating_filter.find_places(location="Xinyi", places=SAMPLE)
        self.assertIn("Pricey Excellent Bistro", names(kept))
        _, removed = rating_filter.find_places(location="Dongmen", places=SAMPLE, return_removed=True)
        self.assertIn("Pricey Average Bistro", names(removed))

    def test_different_spellings_of_a_location(self):
        for spelling in ("Da'an", "Daan", "da-an", "Da'an District", ["DA'AN"]):
            kept = rating_filter.find_places(location=spelling, places=SAMPLE)
            self.assertTrue((kept["district"] == "Da'an").all(), spelling)
            self.assertIn("Free Park", names(kept), spelling)

    def test_neighbourhood_names_also_work(self):
        kept = rating_filter.find_places(location="Gongguan", places=SAMPLE)
        self.assertEqual(names(kept), {"Gongguan Snack", "Gongguan Market"})

    def test_category_filter(self):
        kept = rating_filter.find_places(categories=["night market"], places=SAMPLE)
        self.assertTrue((kept["category"] == "Night Market").all())
        self.assertEqual(len(kept), 2)

    def test_slider_rounding_does_not_drop_places(self):
        # Streamlit sliders can return 4.1000000000000005 instead of 4.1
        kept = rating_filter.find_places(min_rating=4.0 + 0.1, places=SAMPLE)
        self.assertIn("Gongguan Snack", names(kept))  # rated 4.1

    def test_sorting(self):
        by_rating = rating_filter.find_places(places=SAMPLE, sort_by="rating")
        self.assertEqual(by_rating.iloc[0]["name"], "Pricey Excellent Bistro")
        cheapest = rating_filter.find_places(places=SAMPLE, sort_by="cheap")
        self.assertEqual(cheapest.iloc[0]["name"], "Free Park")

    def test_no_matches_returns_empty_table(self):
        kept, removed = rating_filter.find_places(location="Beitou", places=SAMPLE, return_removed=True)
        self.assertTrue(kept.empty)
        self.assertTrue(removed.empty)


class DatabaseTests(unittest.TestCase):
    def test_price_tiers(self):
        tiers = [LR_database.price_tier(c) for c in (0, 200, 201, 500, 501)]
        self.assertEqual(tiers, [1, 1, 2, 2, 3])

    def test_real_csv_is_valid(self):
        places = LR_database.read_places_csv()
        self.assertGreaterEqual(len(places), 50)
        self.assertEqual(len({p["place_id"] for p in places}), len(places))
        self.assertTrue(all(p["category"] in LR_database.CATEGORIES for p in places))
        self.assertTrue(all(0 <= p["star_rating"] <= 5 for p in places))

    def test_csv_mistakes_are_reported_with_line_numbers(self):
        bad_csv = Path(_TMP_DIR.name) / "bad.csv"
        bad_csv.write_text(
            "place_id,name,district,area,category,avg_cost_ntd,star_rating\n"
            "1,Good Place,Da'an,,Food,100,4.2\n"
            "2,Typo Place,Da'an,,Food,100,42\n"
            "3,Odd Category,Da'an,,Shopping,abc,4.0\n",
            encoding="utf-8",
        )
        with self.assertRaises(ValueError) as error:
            LR_database.read_places_csv(bad_csv)
        message = str(error.exception)
        self.assertIn("line 3", message)  # rating 42
        self.assertIn("line 4", message)  # wrong category and cost
        self.assertNotIn("line 2", message)

    def test_csv_is_copied_into_sqlite(self):
        db_path = Path(_TMP_DIR.name) / "places_test.db"
        count = LR_database.sync_places_from_csv(db_path)
        places = LR_database.get_all_places(db_path)
        self.assertEqual(len(places), count)
        self.assertTrue(places["google_maps_url"].str.startswith("https://www.google.com/maps/").all())
        expected_tiers = places["avg_cost_ntd"].map(LR_database.price_tier)
        self.assertTrue((places["price_tier"] == expected_tiers).all())

    def test_every_real_place_has_an_area_and_address(self):
        places = LR_database.get_all_places()
        self.assertFalse((places["area"] == "").any())
        self.assertFalse((places["address"] == "").any())


class ReBalancerConnectionTests(unittest.TestCase):
    def test_rebalancer_uses_the_filtered_database(self):
        spots = re_balancer.load_spots_data()
        self.assertTrue({"name", "category", "cost", "rating"} <= set(spots.columns))
        self.assertGreater(len(spots), 8)  # more than the old mock data
        self.assertTrue((spots["rating"] >= rating_filter.MIN_RATING).all())

    def test_recommendations_stay_within_budget_and_category_limit(self):
        status, items, cost = re_balancer.get_rebalanced_recommendations(
            5000, 165, [], prioritize="rating", max_per_category=3
        )
        self.assertEqual(status, "success")
        self.assertLessEqual(cost, 5000 - 165)
        self.assertTrue(all(n <= 3 for n in Counter(i["category"] for i in items).values()))

    def test_over_budget_only_recommends_free_places(self):
        status, items, _ = re_balancer.get_rebalanced_recommendations(
            1000, 1200, [], max_per_category=3
        )
        self.assertEqual(status, "over_budget")
        self.assertTrue(items)
        self.assertTrue(all(i["cost"] == 0 for i in items))

    def test_visited_places_are_not_recommended_again(self):
        _, before, _ = re_balancer.get_rebalanced_recommendations(5000, 0, [])
        self.assertIn("Raohe Street Night Market", [i["name"] for i in before])
        history = [{"Note": "Dinner at Raohe Street Night Market"}]
        _, after, _ = re_balancer.get_rebalanced_recommendations(5000, 0, history)
        self.assertNotIn("Raohe Street Night Market", [i["name"] for i in after])


if __name__ == "__main__":
    unittest.main()
