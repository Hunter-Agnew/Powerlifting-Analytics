"""Stream the official archive to a private local cache. No archive extraction."""

import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

FIELDS = [
    "Name",
    "Sex",
    "Event",
    "Equipment",
    "Age",
    "BodyweightKg",
    "TotalKg",
    "Best3SquatKg",
    "Best3BenchKg",
    "Best3DeadliftKg",
    "Place",
    "Dots",
    "Tested",
    "Federation",
    "Date",
]
GEAR = ["Raw", "Wraps", "Single-ply"]


def clean(rows):
    data = rows.loc[
        rows.Event.eq("SBD")
        & rows.Sex.isin(["M", "F"])
        & rows.Equipment.isin(GEAR)
        & rows.Place.str.fullmatch(r"[1-9]\d*", na=False)
    ].copy()
    data["Date"] = pd.to_datetime(data.Date, format="%Y-%m-%d", errors="coerce")
    for col in ["Age", "BodyweightKg", "TotalKg", "Dots"]:
        data[col] = pd.to_numeric(data[col], errors="coerce")
    data = data.loc[
        data.Date.between("2015-01-01", "2025-12-31")
        & data.Age.ge(18)
        & data.Age.lt(70)
        & data.BodyweightKg.between(30, 300)
        & data.TotalKg.between(50, 1500)
        & data.Dots.between(1, 900)
        & data.Name.notna()
        & data.Federation.notna()
        & ~data.Name.str.startswith("Lifter #", na=False)
    ].copy()
    # Used for grouping only. Hashes of public names are still sensitive.
    data["id"] = pd.util.hash_pandas_object(data.Name + "|" + data.Sex, index=False)
    data["tested"] = data.Tested.eq("Yes").astype(int)
    return data.drop(columns=["Name", "Tested", "Event", "Place"])


def prepare(path):
    root = Path("private")
    root.mkdir(exist_ok=True)
    with open(path, "rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    raw = kept = 0
    with ZipFile(path) as archive:
        (member,) = [m for m in archive.infolist() if m.filename.endswith(".csv")]
        if member.file_size > 2_000_000_000:
            raise ValueError("Input exceeds the 2 GB processing limit")
        with archive.open(member) as stream, (root / "rows.tmp").open("w") as out:
            for rows in pd.read_csv(
                stream, usecols=FIELDS, chunksize=100000, dtype=str
            ):
                data = clean(rows)
                data.to_csv(out, index=False, header=raw == 0)
                raw += len(rows)
                kept += len(data)
    if not kept:
        raise ValueError("No qualifying entries")
    meta = {
        "sha256": digest,
        "source": Path(member.filename).name,
        "raw": raw,
        "kept": kept,
    }
    (root / "rows.tmp").replace(root / "rows.csv")
    (root / "source.json").write_text(json.dumps(meta))
    print(meta)


if __name__ == "__main__":
    prepare(sys.argv[1])
