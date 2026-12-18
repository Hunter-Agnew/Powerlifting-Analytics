"""Extract a private, de-identified subset of the official ZIP for meet analysis."""

import sys
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

KEY = ["Federation", "Date", "MeetCountry", "MeetState", "MeetTown", "MeetName"]
COLS = KEY + [
    "Name",
    "Event",
    "Sex",
    "Division",
    "Equipment",
    "WeightClassKg",
    "BodyweightKg",
    "TotalKg",
    "Dots",
    "Place",
    "Tested",
]


def extract(path):
    root = Path("private")
    root.mkdir(exist_ok=True)
    with ZipFile(path) as z, (root / "meets.tmp").open("w") as out:
        (member,) = [m for m in z.infolist() if m.filename.endswith(".csv")]
        if member.file_size > 2_000_000_000:
            raise ValueError("Oversize input")
        with z.open(member) as stream:
            for i, df in enumerate(
                pd.read_csv(
                    stream,
                    usecols=COLS,
                    dtype=str,
                    keep_default_na=False,
                    chunksize=150000,
                )
            ):
                d = df[
                    df.Federation.isin(["USPA", "USAPL", "WRPF"])
                    & df.Date.str[:4].between("2019", "2025")
                    & df.MeetCountry.eq("USA")
                    & df.Name.ne("")
                ].copy()
                d["year"] = d.Date.str[:4]
                d["meet"] = pd.util.hash_pandas_object(d[KEY], index=False)
                d["person"] = pd.util.hash_pandas_object(
                    d[["Name", "Sex"]], index=False
                )
                d.drop(columns=KEY[1:] + ["Name"]).to_csv(
                    out, index=False, header=i == 0
                )
    (root / "meets.tmp").replace(root / "meets.csv")


if __name__ == "__main__":
    extract(sys.argv[1])
