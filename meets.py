"""Replay a replacement entrant against historical fields. Export aggregates only."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

DIV = ["pool", "Sex", "Equipment", "division"]
CLS = DIV + ["WeightClassKg"]
TARGETS = [25, 50, 75, 90, 95, 99]
NAMES = {
    "O": "Open",
    "Jr": "Junior",
    "M1": "Masters 1",
    "M2": "Masters 2",
    "M3": "Masters 3",
    "M4": "Masters 4",
    "T3": "Teen 3",
    "C": "Collegiate",
}


def prepare():
    d = pd.read_csv("private/meets.csv", keep_default_na=False, dtype=str)
    d = d[(d.year >= "2022") & (d.Place != "NS")].copy()
    d["size"] = d.groupby("meet").person.transform("nunique")
    d = d[
        d["size"].between(10, 180)
        & (d.Event == "SBD")
        & d.Sex.isin(["M", "F"])
        & d.Equipment.isin(["Raw", "Wraps", "Single-ply"])
    ].copy()
    d["pool"] = d.Federation + " " + np.where(d.Tested == "Yes", "T", "U")
    d["division"] = d.Division
    usa = d.Federation == "USAPL"
    d.loc[usa, "division"] = d.loc[usa, "Division"].str.split("-").str[-1].map(NAMES)
    d = d[
        d.division.notna()
        & d.division.ne("")
        & d.WeightClassKg.str.fullmatch(r"[0-9]+(?:\.[0-9]+)?\+?")
        & d.Place.str.fullmatch(r"[1-9]\d*|DQ|DD")
    ].copy()
    for c in ["TotalKg", "Dots", "Place", "BodyweightKg"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.sort_values("TotalKg", na_position="first").drop_duplicates(
        ["meet", *DIV, "person"], keep="last"
    )
    d["rivals"] = d.groupby(["meet", *CLS]).person.transform("size") - 1
    d = d[
        (d.Place > 0)
        & d.TotalKg.between(50, 1500)
        & d.Dots.between(1, 900)
        & d.BodyweightKg.between(30, 300)
    ].copy()
    d["bin"] = (d["size"] // 5) * 5 + 2
    d["score"] = np.rint(d.Dots * 100).astype(int)
    d["kg"] = np.rint(d.TotalKg * 100).astype(int)
    return fields(d)


def fields(d):
    """For the first and third rival, skip the focal performance in the ranking."""
    for keys, metric, orders in [
        (DIV, "score", [(1, "best")]),
        (CLS, "kg", [(1, "win"), (3, "podium")]),
    ]:
        d = d.sort_values(metric, ascending=False)
        g = d.groupby(["meet", *keys], sort=False)
        rank = g.cumcount() + 1
        if metric == "score":
            d["finish"] = g.person.transform("size")
        for k, label in orders:
            top = [
                d[metric]
                .where(rank == i)
                .groupby([d[c] for c in ["meet", *keys]])
                .transform("max")
                .fillna(0)
                for i in (k, k + 1)
            ]
            d[label] = np.where(rank <= k, top[1], top[0]).astype(int)
    d["five"] = np.where(d.finish >= 5, d.best, -1)
    return d


def compress(d, cols):
    rows = []
    for b, g in d.groupby("bin"):
        row = [int(b), len(g), int((g.rivals == 0).sum()), int(g.rivals.sum())]
        for c in cols:
            x, n = np.unique(g[c], return_counts=True)
            row.append(np.column_stack([x, n]).ravel().tolist())
        rows.append(row)
    return rows


def weights(size, bins):
    # Smooth by log meet size. The nearest profiles get the most weight.
    delta = np.log(np.asarray(bins) / size)
    return np.exp(-0.5 * (delta / 0.28) ** 2)


def forecast(train, test, metric, score):
    # Compute weighted empirical CDFs in batches of identically sized meets.
    result = pd.Series(index=test.index, dtype=float)
    by_size = [
        (b, np.sort(rows[metric].to_numpy())) for b, rows in train.groupby("bin")
    ]
    bins, values = zip(*by_size)
    mass = np.array(list(map(len, values)))
    thresholds = []
    for n, part in test.groupby("size"):
        w = weights(n, bins)
        x = part[score].to_numpy()
        count = np.array(
            [np.searchsorted(v, x, side="left") - (v < 0).sum() for v in values]
        )
        result.loc[part.index] = (w @ count) / (w @ mass)
        if metric in ("best", "win"):
            order = train.sort_values(metric)
            m = weights(n, order.bin)
            cdf = np.cumsum(m)
            target = order[metric].to_numpy()[
                np.searchsorted(cdf, cdf[-1] * np.array(TARGETS) / 100)
            ]
            thresholds.append((part[metric].to_numpy()[:, None] <= target).sum(axis=0))
    return result, thresholds


def summarize(frame):
    p = frame.p.to_numpy()
    y = frame.y.to_numpy()

    def rec(d):
        return [len(d), round(d.p.mean() * 100, 2), round(d.y.mean() * 100, 2)]

    return {
        "overall": rec(frame),
        "brier": round(float(np.mean((p - y) ** 2)), 5),
        "baseline": round(float(np.mean((frame.base - y) ** 2)), 5),
        "bins": [
            rec(g) for _, g in frame.groupby(np.minimum((frame.p * 5).astype(int), 4))
        ],
        "meets": int(frame.meet.nunique()),
    }


def build(d):
    data = {"division": {}, "classes": {}, "validation": {}}
    metrics = {
        "best": ("score", d.score > d.best),
        "five": ("score", (d.score > d.best) & (d.finish >= 5)),
        "win": ("kg", d.Place == 1),
        "podium": ("kg", d.Place <= 3),
        "solo": ("kg", d.rivals == 0),
    }
    predictions = {c: [] for c in metrics}
    hits = {c: [] for c in ["win", "best"]}
    for keys, name, cols in [
        (DIV, "division", ["best", "five"]),
        (CLS, "classes", ["win", "podium"]),
    ]:
        for key, part in d.groupby(keys):
            train = part[part.year != "2025"]
            test = part[part.year == "2025"]
            if len(train) < 100 or train.meet.nunique() < 20:
                continue
            label = "|".join(key)
            data[name][label] = {
                "n": len(train),
                "meets": int(train.meet.nunique()),
                "rows": compress(train, cols),
            }
            if test.empty:
                continue
            for c in cols + (["solo"] if name == "classes" else []):
                score, actual = metrics[c]
                if c == "solo":
                    rate = train.groupby("bin").rivals.agg(
                        ["size", lambda s: (s == 0).sum()]
                    )
                    rate.columns = ["n", "solo"]
                    w = weights(test["size"].to_numpy()[:, None], rate.index.to_numpy())
                    pred = (w @ rate.solo.to_numpy()) / (w @ rate.n.to_numpy())
                else:
                    pred, covered = forecast(train, test, c, score)
                    if covered:
                        hits[c].extend(covered)
                predictions[c].append(
                    pd.DataFrame(
                        {
                            "p": pred,
                            "y": actual.loc[test.index].astype(float),
                            "base": actual.loc[train.index].mean(),
                            "meet": test.meet,
                            "group": label,
                        },
                        index=test.index,
                    )
                )
    for c, frames in predictions.items():
        scored = pd.concat(frames)
        summary = summarize(scored)
        if c in hits:
            summary["coverage"] = (
                (100 * np.sum(hits[c], axis=0) / len(scored)).round(2).tolist()
            )
        summary["pools"] = {
            k: summarize(g)
            for k, g in scored.groupby(scored.group.str.split("|", regex=False).str[0])
            if len(g) >= 100
        }
        summary["groups"] = {
            k: summarize(g)["overall"]
            for k, g in scored.groupby("group")
            if len(g) >= 30
        }
        data["validation"][c] = summary
    data["eligible"] = len(d[d.year == "2025"])
    return data


if __name__ == "__main__":
    report = build(prepare())
    Path("meets.json").write_text(
        json.dumps(report, separators=(",", ":"), allow_nan=False)
    )
