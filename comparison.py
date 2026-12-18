"""Descriptive contrasts between competition categories. No personal data exported."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

LIFTS = ["Best3SquatKg", "Best3BenchKg", "Best3DeadliftKg"]
VALUES = LIFTS + ["TotalKg", "Dots", "BodyweightKg"]
CUTS = np.array([50, 75, 80, 90, 95, 99])
AGE = ["18–23", "24–39", "40–49", "50–69"]
WEIGHT = ["≤60", "60–75", "75–90", "90–105", "105–120", ">120"]
BLOCKS = 40


def load():
    df = pd.read_csv("private/rows.csv", dtype={"id": "uint64"}, parse_dates=["Date"])
    for name in LIFTS:
        df[name] = pd.to_numeric(df[name], errors="coerce")
    ok = (df[LIFTS] > 0).all(axis=1) & (df[LIFTS].sum(axis=1) - df.TotalKg).abs().le(
        0.1
    )
    df = df.loc[ok].sort_values(["Date", "id", "TotalKg"], kind="stable")
    df["age"] = pd.cut(df.Age, [18, 24, 40, 50, 70], labels=AGE, right=False)
    df["weight"] = pd.cut(
        df.BodyweightKg, [0, 60, 75, 90, 105, 120, 300], labels=WEIGHT
    )
    return df


def tails(x, cuts=CUTS):
    """x is sorted ascending by DOTS. Use linear quantiles and keep cutoff ties."""
    scores = x[:, 4]
    t = np.interp((len(x) - 1) * cuts / 100, np.arange(len(x)), scores)
    n = len(x) - np.searchsorted(scores, t)
    return n, t, np.cumsum(x[::-1], axis=0)[n - 1] / n[:, None]


def gap(t, u):
    return (u / t - 1) * 100


def compare(frame):
    # One performance per person across BOTH flags, prior to percentile selection.
    frame = frame.drop_duplicates("id", keep="last")
    ns = frame.tested.value_counts()
    if len(ns) < 2 or ns.min() < 100:
        return
    ordered = frame.sort_values("Dots")
    x, y = [
        ordered.loc[ordered.tested == flag, VALUES].to_numpy(float) for flag in [1, 0]
    ]
    nt, ct, mt = tails(x)
    nu, cu, mu = tails(y)
    point = gap(mt, mu)
    # Recalculate both thresholds when deleting each random balanced block.
    rng = np.random.default_rng(833)
    bx = rng.permutation(len(x)) % BLOCKS
    by = rng.permutation(len(y)) % BLOCKS
    reps = np.array(
        [gap(tails(x[bx != j])[2], tails(y[by != j])[2]) for j in range(BLOCKS)]
    )

    def width(z):
        return 1.96 * np.std(z, axis=0) * np.sqrt(BLOCKS - 1)

    errors = width(reps)
    result = {"base": [len(x), len(y)], "rows": {}}
    for i, p in enumerate(CUTS):
        if min(nt[i], nu[i]) < 30:
            continue
        result["rows"][str(p)] = {
            "n": [int(nt[i]), int(nu[i])],
            "cut": [round(float(ct[i]), 2), round(float(cu[i]), 2)],
            "stats": np.column_stack(
                [mt[i], mu[i], point[i], point[i] - errors[i], point[i] + errors[i]]
            )
            .round(3)
            .tolist(),
        }
    if "90" in result["rows"]:
        result["change"] = (
            np.column_stack([point[3] - point[0], width(reps[:, 3] - reps[:, 0])])
            .round(3)
            .tolist()
        )
    return result


def grid(data):
    out = {}
    year = data.Date.dt.year
    for label, part in [
        ("2023–25", data[year >= 2023]),
        ("2015–22", data[year < 2023]),
        ("2015–25", data),
    ]:
        for fed in ["USPA", "WRPF", "All"]:
            pool = part if fed == "All" else part[part.Federation == fed]
            for gear in ["Raw", "Wraps", "Single-ply", "Mixed"]:
                sub = pool if gear == "Mixed" else pool[pool.Equipment == gear]
                for keys in [
                    ["Sex"],
                    ["Sex", "age"],
                    ["Sex", "weight"],
                    ["Sex", "age", "weight"],
                ]:
                    for key, f in sub.groupby(keys, observed=True):
                        if len(f) < 200:
                            continue
                        result = compare(f)
                        if result:
                            vals = dict(zip(keys, key))
                            name = "|".join(
                                [
                                    label,
                                    fed,
                                    gear,
                                    vals["Sex"],
                                    vals.get("age", "All"),
                                    vals.get("weight", "All"),
                                ]
                            )
                            out[name] = result
    return out


def adjusted(data):
    """Primary subset only. Common-slope OLS with HC1 standard errors."""
    sample = data.drop_duplicates("id", keep="last")
    result = {}
    for p in CUTS:
        cutoff = sample.groupby("tested").Dots.transform("quantile", q=p / 100)
        d = sample[sample.Dots >= cutoff]
        age = (d.Age - 30) / 10
        bw = (d.BodyweightKg - 90) / 10
        year = pd.get_dummies(d.Date.dt.year, drop_first=True, dtype=float)
        x = np.column_stack(
            [np.ones(len(d)), 1 - d.tested, bw, bw * bw, age, age * age, year]
        )
        y = d[VALUES[:5]].to_numpy()
        pinv = np.linalg.pinv(x)
        b = pinv @ y
        residual = y - x @ b
        se = np.sqrt(
            np.sum((residual * pinv[1, :, None]) ** 2, axis=0)
            * len(d)
            / (len(d) - x.shape[1])
        )
        result[str(p)] = (
            np.column_stack([b[1], b[1] - 1.96 * se, b[1] + 1.96 * se])
            .round(2)
            .tolist()
        )
    return result


def sensitivity(df):
    """Match the notebook's zero-indexed row 80 with the actual 81st percentile."""
    pool = df[(df.Sex == "M") & (df.Federation == "USPA")]
    result = []
    for gear in ("Mixed", "Raw"):
        for recent in [False, True]:
            d = pool[(pool.Date.dt.year >= 2023) == recent]
            if gear == "Raw":
                d = d[d.Equipment == "Raw"]
            d = d.drop_duplicates("id", keep="last")
            tail = d[d.Dots >= d.groupby("tested").Dots.transform("quantile", q=0.81)]
            t, u = [tail[tail.tested == flag] for flag in (1, 0)]
            result.append(
                [
                    gear,
                    "2023–25" if recent else "2015–22",
                    len(t),
                    len(u),
                    *gap(t[VALUES].mean(), u[VALUES].mean()).round(3).tolist(),
                ]
            )
    return result


def main():
    df = load()
    uspa = df[(df.Sex == "M") & (df.Federation == "USPA") & (df.Equipment == "Raw")]
    data = {
        "sensitivity": sensitivity(df),
        "adjusted": adjusted(uspa[uspa.Date.dt.year >= 2023]),
        "eligible": len(df),
        "grid": grid(df),
    }
    Path("comparison.json").write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    )
    print("Groups", len(data["grid"]))


if __name__ == "__main__":
    main()
