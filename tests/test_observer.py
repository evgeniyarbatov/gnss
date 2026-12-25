import importlib
import json
import os
import sys
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd
from skyfield.api import EarthSatellite, load, wgs84

# location.py reads LAT/LON/TIMEZONE from the environment at import time.
os.environ.setdefault("LAT", "10.0")
os.environ.setdefault("LON", "106.0")
os.environ.setdefault("TIMEZONE", "Asia/Ho_Chi_Minh")

# Dynamic import: see test_match.py.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
filter_module = importlib.import_module("filter")
location = importlib.import_module("location")
match_module = importlib.import_module("match")
verify_module = importlib.import_module("verify")

# Far enough from the default location to see a different sky.
LONDON = (51.5, -0.12)
OBSERVED_AT = datetime(2026, 1, 1, tzinfo=UTC)
NORAD_ID = 12345


def make_omm(mean_anomaly: float) -> dict[str, Any]:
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
        "NORAD_CAT_ID": str(NORAD_ID),
        "ELEMENT_SET_NO": "999",
        "REV_AT_EPOCH": "1",
        "BSTAR": "0",
        "MEAN_MOTION_DOT": "0",
        "MEAN_MOTION_DDOT": "0",
    }


def look_angles(omm: dict[str, Any], latitude: float, longitude: float) -> tuple[float, float]:
    ts = load.timescale()
    satellite = EarthSatellite.from_omm(ts, omm)
    difference = satellite - wgs84.latlon(latitude, longitude)
    elevation, azimuth, _ = difference.at(ts.from_datetime(OBSERVED_AT)).altaz()
    return azimuth.degrees, elevation.degrees


class ObserverPositionTests(unittest.TestCase):
    def setUp(self) -> None:
        tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(tmpdir.cleanup)
        self.root = Path(tmpdir.name)
        for name in ("raw", "filtered", "ids", "tles"):
            (self.root / name).mkdir()

        # Visible from both places, so only the angles can tell them apart.
        self.omm = next(
            omm
            for omm in map(make_omm, range(0, 360, 10))
            if look_angles(omm, *LONDON)[1] > 15
            and look_angles(omm, location.LAT, location.LON)[1] > 15
        )
        (self.root / "ids" / "navstar.json").write_text(json.dumps([NORAD_ID]))
        (self.root / "tles" / f"{NORAD_ID}.json").write_text(json.dumps(self.omm))

    def match_log(self, recorded_at: tuple[float, float], fix_rows: list[str]) -> list[int]:
        azimuth, elevation = look_angles(self.omm, *recorded_at)
        millis = int(OBSERVED_AT.timestamp() * 1000)
        status = f"Status,{millis},1,0,1,5,1575420030,30.0,{azimuth},{elevation},1,1,1,30.0"
        (self.root / "raw" / "gnss_log.txt").write_text("\n".join([*fix_rows, status]) + "\n")

        filter_module.main(str(self.root / "raw"), str(self.root / "filtered"))
        matches_file = self.root / "matched.csv"
        match_module.main(
            str(self.root / "ids"),
            str(self.root / "tles"),
            str(self.root / "filtered"),
            str(matches_file),
        )
        return list(pd.read_csv(matches_file)["NoradCatID"])

    def test_log_away_from_default_location_is_matched(self) -> None:
        fix = f"Fix,GPS,{LONDON[0]},{LONDON[1]},20.0,0.0,5.0,0.0,1767225600000"

        # Without its Fix the same log is compared with the wrong sky.
        self.assertEqual(self.match_log(LONDON, []), [])
        self.assertEqual(self.match_log(LONDON, [fix]), [NORAD_ID])

    def test_log_without_fix_uses_configured_location(self) -> None:
        self.assertEqual(self.match_log((location.LAT, location.LON), []), [NORAD_ID])

    def test_verify_predicts_from_the_log_position(self) -> None:
        tles_dir = self.root / "verify_tles"
        tles_dir.mkdir()
        (tles_dir / f"{NORAD_ID}.json").write_text(json.dumps([self.omm]))
        row = pd.Series(
            {
                "UnixTimeMillis": OBSERVED_AT.timestamp() * 1000,
                "NoradCatID": NORAD_ID,
                "Latitude": LONDON[0],
                "Longitude": LONDON[1],
            }
        )

        azimuth, elevation = verify_module.predict_location(row, str(tles_dir))

        expected_azimuth, expected_elevation = look_angles(self.omm, *LONDON)
        self.assertAlmostEqual(azimuth, expected_azimuth, places=3)
        self.assertAlmostEqual(elevation, expected_elevation, places=3)


if __name__ == "__main__":
    unittest.main()
