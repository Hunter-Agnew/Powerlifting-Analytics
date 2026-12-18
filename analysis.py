"""Build public aggregate tables and out-of-sample diagnostics."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from prepare import GEAR

GROUP = ["Sex", "Equipment", "age"]
AGES = ["18–23", "24–39", "40–49", "50–69"]


def split(data):
    hold = data.id % 5 == 0
    return data[~hold & (data.Date.dt.year < 2025)], data[
        hold & (data.Date.dt.year == 2025)
    ]


def frequency(group):
    hist = group.Dots.round().astype(int).value_counts().sort_index()
    return [list(map(int, pair)) for pair in hist.items()]


def ranks(reference, query):
    values = np.sort(np.rint(reference))
    query = np.rint(query)
    return (
        50
        * (
            np.searchsorted(values, query)
            + np.searchsorted(values, query, side="right")
        )
        / len(values)
    )


def calibrate(train, test):
    """Mean absolute distance from 50 across group mean percentile ranks."""
    ref = train.drop_duplicates(["id", *GROUP], keep="last")
    target = test.drop_duplicates(["id", *GROUP], keep="last")
    pooled = ref.drop_duplicates("id", keep="last")
    groups = ref.groupby(GROUP, observed=True)
    rows = []
    for key, sample in target.groupby(GROUP, observed=True):
        if len(sample) < 50 or key not in groups.groups:
            continue
        peers = groups.get_group(key)
        if len(peers) < 100:
            continue
        general = pooled[pooled.Sex == key[0]]
        scores = [ranks(x.Dots, sample.Dots).mean() for x in [general, peers]]
        rows.append([" / ".join(key), len(sample), *np.round(scores, 3)])
    if not rows:
        raise ValueError("Insufficient held-out groups")
    return {
        "groups": rows,
        "deviation": np.abs(np.array([r[2:] for r in rows]) - 50)
        .mean(0)
        .round(3)
        .tolist(),
    }


def cohorts(data):
    output = {}
    for label, mask in {
        "All": data.id.notna(),
        "Tested": data.tested.eq(1),
        "Untested / Unspecified": data.tested.eq(0),
        "USAPL": data.Federation.eq("USAPL"),
        "USPA tested": data.Federation.eq("USPA") & data.tested.eq(1),
    }.items():
        part = data[mask]
        for by_weight in [False, True]:
            keys = GROUP + (["weight"] if by_weight else [])
            recent = part.drop_duplicates(["id", *keys], keep="last")
            for key, group in recent.groupby(keys, observed=True):
                if len(group) >= 100:
                    name = "|".join(
                        [*key, label, "All"]
                        if not by_weight
                        else [*key[:3], label, key[-1]]
                    )
                    output[name] = frequency(group)
    return output


def features(frame):
    return np.column_stack(
        [
            np.ones(len(frame)),
            np.log(frame.TotalKg),
            np.log(frame.BodyweightKg),
            frame.Age / 10,
            frame.Sex.eq("F").astype(float),
        ]
    )


def mae(y, prediction):
    return round(float(np.mean(np.abs(y - prediction))), 2)


def switches(data):
    pairs = []
    for gear in GEAR[1:]:
        part = data[data.Equipment.isin(["Raw", gear])]
        prior = part.groupby("id", sort=False)[
            ["Date", "Equipment", "TotalKg", "BodyweightKg", "Age"]
        ].shift()
        days = (part.Date - prior.Date).dt.days
        mask = (
            part.Equipment.eq(gear)
            & prior.Equipment.eq("Raw")
            & days.between(1, 180)
            & (part.BodyweightKg / prior.BodyweightKg - 1).abs().le(0.05)
        )
        sample = prior[mask].copy()
        sample["outcome"] = part.loc[mask, "TotalKg"]
        sample["Date"] = part.loc[mask, "Date"]
        for col in ["id", "Sex"]:
            sample[col] = part.loc[mask, col]
        train, test = split(sample)
        train = train.drop_duplicates("id", keep="last")
        test = test.drop_duplicates("id")
        if len(train) < 100 or len(test) < 30:
            continue
        beta = np.linalg.lstsq(
            features(train), np.log(train.outcome / train.TotalKg), rcond=None
        )[0]
        pred = test.TotalKg * np.exp(features(test) @ beta)
        ratio = (train.outcome / train.TotalKg).median()
        pairs.append(
            {
                "gear": gear,
                "train": len(train),
                "test": len(test),
                "beta": beta.tolist(),
                "unchanged": mae(test.outcome, test.TotalKg),
                "median": mae(test.outcome, test.TotalKg * ratio),
                "ratio": float(ratio),
                "regression": mae(test.outcome, pred),
                "residual": np.percentile(test.outcome - pred, [10, 90])
                .round(1)
                .tolist(),
            }
        )
    return pairs


def bandit(errors):
    """Choose a forecast using only previous rewards, then reveal its error."""
    counts = np.zeros(errors.shape[1], dtype=int)
    rewards = np.zeros(len(counts))
    chosen = []
    for t, row in enumerate(errors):
        if t < len(counts):
            arm = t
        else:
            arm = np.argmax(rewards / counts + np.sqrt(2 * np.log(t) / counts))
        chosen.append(row[arm])
        rewards[arm] += 1 - min(row[arm] / 100, 1)
        counts[arm] += 1
    return {
        "counts": counts.tolist(),
        "adaptive": round(float(np.mean(chosen)), 2),
        "fixed": errors.mean(0).round(2).tolist(),
    }


def progression(data):
    part = data[(data.id % 5 == 0) & data.Equipment.eq("Raw")].drop_duplicates(
        ["id", "Date"]
    )
    grouped = part.groupby("id", sort=False)
    prev = grouped.Dots.shift()
    older = grouped.Dots.shift(2)
    mask = (
        (part.Date.dt.year == 2025)
        & (part.Date - grouped.Date.shift()).dt.days.between(1, 365)
        & (part.Date - grouped.Date.shift(2)).dt.days.le(730)
    )
    out = part.loc[mask].drop_duplicates("id")
    idx = out.index
    last, first = prev[idx].to_numpy(), older[idx].to_numpy()
    predictions = np.column_stack([last, (last + first) / 2, last + (last - first) / 2])
    return bandit(np.abs(predictions - out.Dots.to_numpy()[:, None]))


def main():
    meta = json.loads(Path("private/source.json").read_text())
    data = pd.read_csv(
        "private/rows.csv",
        parse_dates=["Date"],
        dtype={
            "id": "uint64",
            "Equipment": "category",
            "Sex": "category",
            "Federation": "category",
        },
    )
    data = data.sort_values(["Date", "id", "TotalKg"]).drop_duplicates(
        ["Date", "id", "Equipment"], keep="last"
    )
    data["age"] = pd.cut(data.Age, [18, 24, 40, 50, 70], right=False, labels=AGES)
    data["weight"] = pd.cut(
        data.BodyweightKg,
        [0, 60, 75, 90, 105, 120, 301],
        labels=["≤60", "60–75", "75–90", "90–105", "105–120", ">120"],
    )
    recent = data[data.Date.dt.year >= 2020]
    result = {
        "meta": meta,
        "entries": len(data),
        "scores": calibrate(*split(recent)),
        "models": switches(data),
        "forecast": progression(data),
    }
    print(result, flush=True)
    result["groups"] = cohorts(recent)
    Path("results.json").write_text(
        json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    )


if __name__ == "__main__":
    main()
