# review.py

Compares the current matches with the published dataset and lists the rows that need a decision before an upload. It changes nothing.

## Make target

```sh
make review
```

Reads `matched.csv`, `verified.csv` and `kaggle/gnss.csv`. To check the files committed in `logs/`:

```sh
make review MATCHES_FILE=logs/matched.csv VERIFIED_FILE=logs/verified.csv
```

## Sections

| Section | Meaning |
|---------|---------|
| **CONFLICT** | One slot has two satellites, or one satellite has two slots. At least one row is wrong or out of date |
| **POOR** | `TLEDistance` is over 2, the usual limit for a correct match |
| **NEW, no score** | Not published yet, and `verify.py` could not score it |
| **NEW, good** | Not published yet, and safe to add |
| **LOST** | Published, but missing from the matches. An upload would remove it |

Each section lists at most 15 rows. The `/refresh-mapping` skill in Claude Code uses this report to propose what to publish.
