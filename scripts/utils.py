import hashlib
import json
import os
import time
from collections.abc import Callable
from functools import wraps
from typing import Any

import pandas as pd

SIGNAL_STRENGTH_CUTOFF = 25

CACHE_DIR = "cache"
LAST_CALL_FILE = "last_omm_fetch_time.json"
ONE_HOUR = 3600


def once_per_hour_persistent(func: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        now = time.time()

        if os.path.exists(LAST_CALL_FILE):
            with open(LAST_CALL_FILE) as f:
                try:
                    data = json.load(f)
                    last_call = data.get("last_call", 0)
                except json.JSONDecodeError:
                    last_call = 0
        else:
            last_call = 0

        if now - last_call < ONE_HOUR:
            wait_time = int(ONE_HOUR - (now - last_call))
            print(f"Function already called. Try again in {wait_time} seconds.")
            return None

        result = func(*args, **kwargs)

        with open(LAST_CALL_FILE, "w") as f:
            json.dump({"last_call": now}, f)

        return result

    return wrapper


def disk_cache(func: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        os.makedirs(CACHE_DIR, exist_ok=True)

        key = f"{func.__name__}:{args}:{kwargs}"
        hash_key = hashlib.sha256(key.encode()).hexdigest()
        cache_file = os.path.join(CACHE_DIR, f"{hash_key}.json")

        if os.path.exists(cache_file):
            with open(cache_file) as f:
                try:
                    return json.load(f)
                except json.JSONDecodeError:
                    pass  # fallback to recomputing if cache is corrupted

        result = func(*args, **kwargs)
        with open(cache_file, "w") as f:
            json.dump(result, f)
        return result

    return wrapper


def get_name(satellite_type: int) -> str:
    name_map = {
        1: "navstar",
        2: "sbas",
        3: "glonass",
        4: "qzs",
        5: "beidou",
        6: "galileo",
    }
    return name_map.get(satellite_type, "unknown")


def read_fix_position(log_file: str) -> tuple[float, float]:
    """Return the median device position of a raw log, or NaNs if it has no usable Fix row."""
    with open(log_file, encoding="utf-8", errors="replace") as f:
        # Fix,Provider,LatitudeDegrees,LongitudeDegrees,...
        rows = [line.strip().split(",")[2:4] for line in f if line.startswith("Fix,")]

    fixes = pd.DataFrame(
        [row for row in rows if len(row) == 2], columns=["Latitude", "Longitude"], dtype=object
    )
    fixes = fixes.apply(pd.to_numeric, errors="coerce").dropna()
    if fixes.empty:
        return float("nan"), float("nan")

    # "nearest" picks a reported value: averaging across the antimeridian
    # (179.9 and -179.9) would land on the wrong side of the Earth.
    position = fixes.quantile(0.5, interpolation="nearest")
    return float(position["Latitude"]), float(position["Longitude"])


def read_gnss_log(log_file: str) -> pd.DataFrame:
    column_names = [
        "Status",
        "UnixTimeMillis",
        "SignalCount",
        "SignalIndex",
        "ConstellationType",
        "Svid",
        "CarrierFrequencyHz",
        "Cn0DbHz",
        "AzimuthDegrees",
        "ElevationDegrees",
        "UsedInFix",
        "HasAlmanacData",
        "HasEphemerisData",
        "BasebandCn0DbHz",
    ]

    df = pd.read_csv(
        log_file,
        comment="#",
        names=column_names,
        on_bad_lines="skip",
        low_memory=False,
    )

    # The raw log interleaves other record types (Raw, Agc, Fix, ...) that
    # can coincidentally have the same field count as Status rows, so they
    # aren't dropped by on_bad_lines and must be filtered out explicitly.
    df = df[df["Status"] == "Status"]

    df = df.dropna(subset=["UnixTimeMillis"])
    df[["UnixTimeMillis"]] = df[["UnixTimeMillis"]].apply(pd.to_numeric, errors="coerce")

    df["BasebandCn0DbHz"] = pd.to_numeric(df["BasebandCn0DbHz"], errors="coerce")

    # Only keep satellites for which the signal is strong enough
    df = df[df["BasebandCn0DbHz"] > SIGNAL_STRENGTH_CUTOFF]

    df["ConstellationName"] = df["ConstellationType"].apply(get_name)
    df["Latitude"], df["Longitude"] = read_fix_position(log_file)

    return df
