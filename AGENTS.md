# gnss

Matches the satellite IDs an Android phone reports to NORAD catalog IDs, by comparing observed sky positions with orbital predictions. The result is a lookup table published on Kaggle.

Pipeline: satellite catalogs and orbits + phone logs → filter → match → verify → review → dataset. Stages, files and data sources: [docs/architecture.md](docs/architecture.md). One page per script: [docs/README.md](docs/README.md).

## Commands

```bash
make setup    # install dependencies
make test     # unit tests, no network; fails if coverage drops
make match    # match filtered logs to satellites
make verify   # score each match over time
make review   # what an upload would add, remove or get wrong
make stats    # coverage of the published dataset
```

`make help` lists every stage. `make tle` needs `space_track.env`; `make log` needs access to Google Drive.

## Design principles

- **The mapping is reference data.** Other analysis depends on it, so a wrong match is worse than a missing one.
- **Match, then verify separately.** Verification compares whole sky tracks, not single points.
- **Raw observations stay outside the repo**, in `DATA_DIR`.

## Cautions

- `make upload`, `make run` and `make all` publish a new Kaggle version. Run them only when asked; `/refresh-mapping` reviews the matches first.
- Logs are matched from the position in their own `Fix` rows. For logs without one, `LAT` and `LON` in the Makefile must match where they were recorded, or matches are wrong.
- `match.py` tests one observation per slot and never removes a row, so a slot given to a new satellite keeps its old one. The 2026 logs contradict the published BeiDou slots 6 to 12.
- Never commit `*.env` files or put a link to stored credentials in the repo.

## Before you finish a change

- Search for functions, files, settings and dependencies the change left unused, and delete them. Don't comment code out.
- In the same commit, correct whatever the change made wrong in `README.md`, `docs/` and this file. Fix stale lines you come across.
- If the project's purpose or audience changed, rewrite the opening of `README.md` and this file, and propose a new GitHub description.
- Run the tests. The `upkeep` workflow also fails on broken doc links, documented `make` targets that don't exist, and unused Python code.
