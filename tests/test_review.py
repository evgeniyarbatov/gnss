import os
import sys
import unittest

import pandas as pd

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
)

from review import KEY, classify, report


def table(*rows: tuple[int, int, int]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=KEY)


def scores(*rows: tuple[int, int, int, float]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=[*KEY, "TLEDistance"])


class ClassifyTests(unittest.TestCase):
    def flagged(self, df: pd.DataFrame, flag: str) -> list[int]:
        return [int(norad) for norad in df.loc[df[flag], "NoradCatID"]]

    def test_slot_with_two_satellites_is_a_conflict(self) -> None:
        matches = table((5, 14, 100), (5, 14, 200), (5, 15, 300))
        df = classify(matches, scores((5, 14, 100, 0), (5, 14, 200, 46)), matches)
        self.assertEqual(self.flagged(df, "Conflict"), [100, 200])

    def test_satellite_in_two_slots_is_a_conflict(self) -> None:
        matches = table((5, 14, 200), (5, 39, 200))
        df = classify(matches, scores((5, 14, 200, 0)), matches)
        self.assertEqual(self.flagged(df, "Conflict"), [200, 200])

    def test_same_slot_number_in_two_constellations_is_fine(self) -> None:
        matches = table((1, 14, 100), (5, 14, 200))
        df = classify(matches, scores((1, 14, 100, 0)), matches)
        self.assertEqual(self.flagged(df, "Conflict"), [])

    def test_replaced_mapping_is_new_and_lost_but_no_conflict(self) -> None:
        df = classify(table((1, 1, 200)), scores((1, 1, 200, 0)), table((1, 1, 100)))
        self.assertEqual(self.flagged(df, "New"), [200])
        self.assertEqual(self.flagged(df, "Lost"), [100])
        self.assertEqual(self.flagged(df, "Conflict"), [])

    def test_report_names_what_an_upload_would_remove(self) -> None:
        text = report(
            classify(table((1, 1, 100)), scores((1, 1, 100, 0)), table((1, 1, 100), (3, 2, 7)))
        )
        self.assertIn("1 matches, 2 published, 0 without a score", text)
        self.assertIn("LOST (published, an upload would remove it): 1\n  Glonass 2 -> 7", text)


if __name__ == "__main__":
    unittest.main()
