import importlib
import os
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
from skyfield.api import EarthSatellite, load, wgs84

# location.py reads LAT/LON/TIMEZONE from the environment at import time.
os.environ.setdefault("LAT", "10.0")
os.environ.setdefault("LON", "106.0")
os.environ.setdefault("TIMEZONE", "Asia/Ho_Chi_Minh")

# Dynamic import: verify.py's own bare `from location/utils import ...` only
# resolves once scripts/ is on sys.path, and a static `from scripts.verify
# import ...` would also make mypy chase those unresolvable bare imports.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
tle_module = importlib.import_module("tle")
verify_module = importlib.import_module("verify")
filter_by_time = verify_module.filter_by_time
sample_logs = verify_module.sample_logs
update_verified = verify_module.update_verified


class FilterByTimeTests(unittest.TestCase):
    def test_keeps_only_rows_spaced_past_the_interval(self) -> None:
        # The first row only starts the clock, so it is always dropped.
        group = pd.DataFrame(
            {
                "datetime": pd.to_datetime(
                    ["2026-01-01 00:00:00", "2026-01-01 00:00:30", "2026-01-01 00:02:00"]
                ),
                "value": [1, 2, 3],
            }
        )

        result = filter_by_time(group)

        self.assertEqual(list(result["value"]), [3])

    def test_samples_a_log_with_a_row_every_second(self) -> None:
        group = pd.DataFrame(
            {
                "datetime": pd.date_range("2026-01-01", periods=241, freq="s"),
                "value": range(241),
            }
        )

        result = filter_by_time(group)

        self.assertEqual(list(result["value"]), [80, 160, 240])


class SampleLogsTests(unittest.TestCase):
    def test_groups_per_satellite_and_applies_time_filter(self) -> None:
        df = pd.DataFrame(
            {
                "UnixTimeMillis": [
                    1_700_000_000_000,
                    1_700_000_030_000,
                    1_700_000_200_000,
                    1_700_000_000_000,
                ],
                "Svid": [1, 1, 1, 2],
                "ConstellationType": [1, 1, 1, 1],
                "AzimuthDegrees": [10.0, 11.0, 12.0, 20.0],
                "ElevationDegrees": [30.0, 31.0, 32.0, 40.0],
                "Latitude": [10.0] * 4,
                "Longitude": [106.0] * 4,
            }
        )

        result = sample_logs(df)

        svid_1 = result[result["Svid"] == 1]
        self.assertEqual(len(svid_1), 1)
        self.assertEqual(svid_1["AzimuthDegrees"].iloc[0], 12.0)
        self.assertEqual(len(result[result["Svid"] == 2]), 0)


class UpdateVerifiedTests(unittest.TestCase):
    def test_keeps_minimum_tle_distance_per_satellite(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            existing_file = Path(tmpdir) / "verified.csv"
            pd.DataFrame(
                {
                    "Svid": [1],
                    "NoradCatID": [111],
                    "ConstellationType": [1],
                    "ObservationCount": [5],
                    "TLEDistance": [10.0],
                }
            ).to_csv(existing_file, index=False)

            new_df = pd.DataFrame(
                {
                    "Svid": [1],
                    "NoradCatID": [111],
                    "ConstellationType": [1],
                    "ObservationCount": [8],
                    "TLEDistance": [3.0],
                }
            )

            update_verified(new_df, str(existing_file))

            result = pd.read_csv(existing_file)

        self.assertEqual(len(result), 1)
        self.assertEqual(result["TLEDistance"].iloc[0], 3.0)


class MainTests(unittest.TestCase):
    START = datetime(2026, 1, 1, tzinfo=UTC)
    POSITION = (51.5, -0.12)

    def make_omm(self, norad_id: int, mean_anomaly: float) -> dict[str, Any]:
        return {
            "OBJECT_NAME": "TEST",
            "OBJECT_ID": "2020-001A",
            "EPOCH": "2026-01-01T00:00:00.000000",
            "MEAN_MOTION": "2.0056",
            "ECCENTRICITY": "0.001",
            "INCLINATION": "55.0",
            "RA_OF_ASC_NODE": "0.0",
            "ARG_OF_PERICENTER": "0.0",
            "MEAN_ANOMALY": str(mean_anomaly),
            "EPHEMERIS_TYPE": "0",
            "CLASSIFICATION_TYPE": "U",
            "NORAD_CAT_ID": str(norad_id),
            "ELEMENT_SET_NO": "999",
            "REV_AT_EPOCH": "1",
            "BSTAR": "0",
            "MEAN_MOTION_DOT": "0",
            "MEAN_MOTION_DDOT": "0",
        }

    def test_scores_matches_from_a_raw_log(self) -> None:
        correct_id, wrong_id = 111, 222
        omm = self.make_omm(correct_id, 0.0)
        ts = load.timescale()
        difference = EarthSatellite.from_omm(ts, omm) - wgs84.latlon(*self.POSITION)

        # Both Svids follow the same satellite, but only Svid 5 is matched to it.
        latitude, longitude = self.POSITION
        rows = [f"Fix,GPS,{latitude},{longitude},20.0,0.0,5.0,0.0,1767225600000"]
        for second in range(301):
            observed_at = self.START + timedelta(seconds=second)
            elevation, azimuth, _ = difference.at(ts.from_datetime(observed_at)).altaz()
            millis = int(observed_at.timestamp() * 1000)
            for svid in (5, 6):
                rows.append(
                    f"Status,{millis},2,0,1,{svid},1575420030,30.0,"
                    f"{azimuth.degrees},{elevation.degrees},1,1,1,30.0"
                )

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            logs_dir, tles_dir = root / "raw", root / "tles"
            logs_dir.mkdir()
            tles_dir.mkdir()
            (logs_dir / "gnss_log.txt").write_text("\n".join(rows) + "\n")
            tle_module.save_omm_to_file(str(tles_dir / f"{correct_id}.json"), omm)
            tle_module.save_omm_to_file(
                str(tles_dir / f"{wrong_id}.json"), self.make_omm(wrong_id, 40.0)
            )
            matches_file, verified_file = root / "matched.csv", root / "verified.csv"
            matches_file.write_text(
                f"Svid,NoradCatID,ConstellationType\n5,{correct_id},1\n6,{wrong_id},1\n"
            )

            verify_module.main(str(logs_dir), str(tles_dir), str(matches_file), str(verified_file))

            distances = pd.read_csv(verified_file).set_index("NoradCatID")["TLEDistance"]

        self.assertEqual(set(distances.index), {correct_id, wrong_id})
        self.assertEqual(distances[correct_id], 0)
        self.assertGreater(distances[wrong_id], 10)


if __name__ == "__main__":
    unittest.main()
