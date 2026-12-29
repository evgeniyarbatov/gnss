import sys

import pandas as pd
from upload import get_pretty_name

KEY = ["ConstellationType", "Svid", "NoradCatID"]
MAX_TRUSTED_DISTANCE = 2
MAX_LISTED = 15


def load_table(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    # match.py writes the constellation as 1.0, the published file as 1.
    df[KEY] = df[KEY].astype(int)
    return df.drop_duplicates(subset=KEY)


def classify(
    matches: pd.DataFrame, verified: pd.DataFrame, published: pd.DataFrame
) -> pd.DataFrame:
    """One row per match or published mapping, with its score and how it differs."""
    df = matches[KEY].merge(verified[[*KEY, "TLEDistance"]], on=KEY, how="left")
    df = df.merge(published[KEY], on=KEY, how="outer", indicator=True)
    df["New"] = df["_merge"] == "left_only"
    df["Lost"] = df["_merge"] == "right_only"

    current = df[~df["Lost"]]
    df["Conflict"] = False
    df.loc[current.index, "Conflict"] = current.duplicated(
        ["ConstellationType", "Svid"], keep=False
    ) | current.duplicated(["NoradCatID"], keep=False)
    df["Poor"] = df["TLEDistance"] > MAX_TRUSTED_DISTANCE
    df["Unscored"] = df["TLEDistance"].isna() & ~df["Lost"]
    return df.drop(columns="_merge").sort_values(KEY)


def describe(row: "pd.Series[int]") -> str:
    score = "no score" if pd.isna(row["TLEDistance"]) else f"score {row['TLEDistance']:.1f}"
    state = "new" if row["New"] else "published"
    name = get_pretty_name(row["ConstellationType"])
    return f"  {name} {row['Svid']} -> {row['NoradCatID']}  {score}, {state}"


def section(title: str, rows: pd.DataFrame) -> list[str]:
    if rows.empty:
        return []
    lines = [f"{title}: {len(rows)}"]
    lines += [describe(row) for _, row in rows.head(MAX_LISTED).iterrows()]
    if len(rows) > MAX_LISTED:
        lines.append(f"  ... {len(rows) - MAX_LISTED} more")
    return lines


def report(df: pd.DataFrame) -> str:
    kept = df[~df["Lost"]]
    lines = [
        f"{len(kept)} matches, {(~df['New']).sum()} published, "
        f"{kept['Unscored'].sum()} without a score"
    ]
    lines += section("CONFLICT (slot or satellite used twice)", df[df["Conflict"]])
    lines += section(f"POOR (score over {MAX_TRUSTED_DISTANCE})", df[df["Poor"] & ~df["Conflict"]])
    lines += section("NEW, no score", df[df["New"] & df["Unscored"] & ~df["Conflict"]])
    lines += section("NEW, good", df[df["New"] & ~df["Unscored"] & ~df["Poor"] & ~df["Conflict"]])
    lines += section("LOST (published, an upload would remove it)", df[df["Lost"]])
    return "\n".join(lines)


def main(matches_file: str, verified_file: str, kaggle_file: str) -> None:
    print(
        report(
            classify(load_table(matches_file), load_table(verified_file), load_table(kaggle_file))
        )
    )


if __name__ == "__main__":
    main(*sys.argv[1:])
