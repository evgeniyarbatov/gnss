---
name: refresh-mapping
description: Match new GNSS logs, decide which matches are safe to publish, and update the Kaggle dataset after confirmation.
argument-hint: "[review]"
disable-model-invocation: true
---

With the argument `review`, skip step 1.

1. Run `make log tle`, then `make verify` (it filters and matches first). Send output to a file and read only its end. If a step fails, stop and report it. `make tle` skips itself when run twice within an hour; that is fine.
2. Run `make review`. Don't read the CSV files; the report has what you need. If a file is missing, stop; don't review the old copies in `logs/`.
3. Decide on each listed row. A wrong match is worse than a missing one.
   - **CONFLICT**: keep the row with the clearly better score. If both score well, the slot may have moved to a new satellite: keep the one that fits the newest logs in `filtered/`. If you can't tell, hold them all.
   - **POOR** or **NEW, no score**: hold. If the row is already published, holding removes it, so ask.
   - **LOST**: stop if there are many; the matches file is probably incomplete, and an upload would remove those rows.
   - The report can't see slots that moved to a new satellite without a new match. Read that caution in `AGENTS.md` and name the affected slots before proposing an upload.
4. Show the rows to add, hold and remove, with a reason for each. Ask before changing or publishing anything.
5. Once confirmed, delete the held rows from `matched.csv` in the data folder (`DATA_DIR` in the Makefile), run `make review` again, then `make upload`.
6. Report what was published and commit `kaggle/gnss.csv`. Held rows can come back on the next match, so list them.

Arguments: $ARGUMENTS
