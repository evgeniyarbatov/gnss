import os
from typing import Any

import pandas as pd
from skyfield.api import wgs84

LAT = float(os.environ["LAT"])
LON = float(os.environ["LON"])
TIMEZONE = os.environ["TIMEZONE"]


def get_observer(row: "pd.Series[Any]") -> Any:
    """Return the position the row's log was recorded at, or LAT/LON if the log had no Fix."""
    latitude, longitude = row.get("Latitude"), row.get("Longitude")
    if pd.isna(latitude) or pd.isna(longitude):
        return wgs84.latlon(LAT, LON)
    return wgs84.latlon(latitude, longitude)
