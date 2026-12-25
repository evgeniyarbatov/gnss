# location.py

Provides the observer position for sky-position calculations: the position recorded in each log, or the environment variables set by the Makefile when a log has none.

Not invoked directly via Make. Imported by `match.py`, `verify.py`, and `stats.py`.

## Environment variables

| Variable | Makefile default | Description |
|----------|-----------------|-------------|
| `LAT` | `10.78704710227992` | Fallback latitude (Ho Chi Minh City) |
| `LON` | `106.70711329480078` | Fallback longitude |
| `TIMEZONE` | `Asia/Ho_Chi_Minh` | IANA timezone for timestamp conversion |

## Exports

```python
LAT = float(os.environ["LAT"])
LON = float(os.environ["LON"])
TIMEZONE = os.environ["TIMEZONE"]
```

All three are evaluated at import time. Missing variables raise `KeyError`.

`get_observer(row)` returns the Skyfield position for an observation: its `Latitude` and `Longitude` when present, otherwise `LAT`/`LON`.

## Makefile integration

The Makefile defines location once and injects it via `GNSS_ENV`:

```makefile
LAT = 10.78704710227992
LON = 106.70711329480078
TIMEZONE = Asia/Ho_Chi_Minh

GNSS_ENV = LAT=$(LAT) LON=$(LON) TIMEZONE=$(TIMEZONE)
```

Targets that need location prefix their Python invocation:

```makefile
@$(GNSS_ENV) $(PYTHON) scripts/match.py ...
```

## Usage outside Make

When running location-aware scripts manually, export the variables first:

```sh
export LAT=10.78704710227992
export LON=106.70711329480078
export TIMEZONE=Asia/Ho_Chi_Minh
python scripts/match.py ids/active/ tles/ logs/filtered/ logs/matched.csv
```

## Notes

- TLE-predicted azimuth and elevation depend entirely on the observer position. If your logs have no `Fix` rows, change these values to match where they were recorded.
- This module is separate from [`utils.py`](utils.md) so that scripts like `tle.py` can import shared utilities without requiring location environment variables.
