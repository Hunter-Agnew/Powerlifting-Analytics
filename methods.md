# Study design and limitations

## Source

The December 12, 2026 [OpenPowerlifting bulk archive](https://openpowerlifting.gitlab.io/opl-csv/) contained `openpowerlifting-2026-12-12-01868f5d.csv`. ZIP SHA-256 was `26f0dc40bb5e065672ad3d8339e6238e0a657dc918ae52057ccf5d2c8f697566`. The rolling URL may no longer deliver that exact file. Archive data are public domain. This repository contains only aggregate results and model parameters.

| Filter | Remaining rows |
| --- | ---: |
| Full archive | 4,091,796 |
| Eligible performances, 2015–2025 | 944,912 |
| One result per lifter, date and equipment | 878,244 |

[Preparation](prepare.py) includes three-lift meets (SBD), numeric positive placings, known name and federation, M or F, ages 18 through 69, Raw, Wraps or Single-ply, bodyweight 30–300 kg, total 50–1,500 kg and DOTS 1–900. These scope and sanity filters exclude many legitimate results. Results describe recorded competitors meeting these criteria. Missing age and incomplete federation coverage can skew the sample.

A deterministic hash of source name and sex approximates identity. Name changes can split a person and shared names can merge people. Hashes may be reversible by lookup and stay in the ignored local cache. The highest total breaks same-day duplicates within equipment. No names or row identifiers enter the dashboard.

## Percentile score

The public explorer covers 2020–2025, including the test year, and uses the latest performance for each identity within each group. It displays 491 overlapping groups with at least 100 lifters each. The age bands are 18–23, 24–39, 40–49 and 50–69. Optional bodyweight bands end at 60, 75, 90, 105 and 120 kg inclusive, plus a heavier group. These are analytical bins. Federation weight classes differ.

The [calculator](dashboard.html) uses the DOTS polynomial with bodyweight bounded to 40–210 kg for M and 40–150 kg for F. A check against all 944,912 eligible rows found absolute differences below 0.005 DOTS using unrounded predictions. The explorer compares scores at whole-point resolution, using the archived two-decimal precision first. Half points round to even. The rank equals 100 × (number below + half the number tied) / group size. The median shown is the first whole score with at least half of the group at or below it.

**Validation uses separate tables.** Hash remainder zero modulo five reserves roughly a fifth of identities. Reference groups use other lifters in 2020–2024. The 2025 evaluation takes each reserved lifter's latest result per sex, gear and age group. We compare ranks against a sex-only reference and against the matched reference. Each requires at least 100 matched reference entries and 50 evaluation entries. Optional weight and federation filters are exploratory.

For each of the 22 eligible groups, compute the absolute distance from 50 of the mean rank, then average those distances with equal group weights. The two results are 12.420 and 4.693 percentile points. Matching groups is designed to move their centers toward 50. The test checks whether this carries forward to another sample. It cannot establish that equal percentiles represent equivalent strength, or that entire distributions match. Cohort changes at birthdays can produce jumps.

## Equipment switches

For each target equipment type separately, restrict history to Raw and that type. Find consecutive Raw → target results 1–180 days apart with at most 5% bodyweight change. Fit on the last eligible pair per training identity ending in 2015–2024. Evaluate the first eligible pair per reserved identity ending in 2025.

Ordinary least squares predicts log(equipped total / raw total) using an intercept, log raw total, log raw bodyweight, age in decades and an indicator for F, all measured at the raw appearance. Multiply the raw total by the exponential of the fitted value. The dashboard suppresses projections outside 130–620 raw DOTS as a rough extrapolation guard. Sparse combinations can still extrapolate.

| Target | Train | Test | Same total MAE | Median ratio MAE | Regression MAE | 10th to 90th percentile of actual minus estimate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Wraps | 3,882 | 126 | 24.63 kg | 22.85 kg | 22.40 kg | −24.7 to +30.1 kg |
| Single-ply | 4,179 | 149 | 57.99 kg | 51.54 kg | 50.49 kg | −68.5 to +73.6 kg |

MAE means mean absolute error. The final column summarizes observed test errors. Individual uncertainty depends on the lifter. The samples are small and self-selected. No statistical significance or causal equipment effect is claimed.

## Progression experiment

Take the first eligible 2025 raw performance per reserved lifter with two previous raw appearances, one within 365 days and both within 730 days. Replay 4,538 forecasts by date, breaking same-day ties by identity hash. The experiment treats results as immediately available after each prediction. It evaluates forecast selection, without prescribing training or claiming a long-term growth curve.

| Forecast | Mean absolute error in DOTS |
| --- | ---: |
| Last result | 15.58 |
| Average of previous two | 18.73 |
| Last result plus half the previous change | 17.57 |
| Adaptive UCB1 selector | 16.93 |

UCB1 tries each forecast once, then selects the highest average reward plus sqrt(2 × ln(rounds completed) / times selected). Only the chosen forecast updates its reward, equal to 1 − min(absolute error / 100, 1). This bounded reward differs from the uncapped error reported above. Historical outcomes allow all fixed strategies to be scored separately.

## Simulated competition

A field contains you and the selected number of rivals. Your score stays fixed. Each opponent is an independent draw with replacement from the selected group. With p equal to the proportion strictly below your rounded score, beating N rivals has probability p raised to N. Ties prevent an outright win. A seeded simulation (seed 42, 10,000 fields) draws win/loss indicators with probability p and stops each field at the first loss. This is equivalent to sampling the scores for this question.

Agreement with the equation tests the implementation. Actual meet probabilities remain unvalidated. The largest source of uncertainty is how closely the chosen reference group represents the real entrants.

## Competition category study

The comparison tab starts from the same full-power archive and adds three positive best lifts that sum to the recorded total within 0.1 kg. This leaves 943,959 eligible results before deduplication. The original 2022 notebook used a November 2022 snapshot, drew observations with replacement and labeled index 80 as P80 in a table that started with P1. Its final USPA selection also pooled equipment. The sensitivity panel uses P81 with both mixed and raw-only groups. Snapshot corrections, coverage, inclusion rules and deduplication prevent an exact historical replication.

**Cross-sectional design.** Use the latest result within each selected combination of year range, federation, sex, equipment, age and bodyweight. Each identity enters only one category within that analysis, with higher totals last for same-day ties. The main comparison covers 2023–2025, three complete years following the project. The earlier comparison covers 2015–2022. The combined period overlaps both. Mixed includes only the three supported equipment types. The All federation choice includes federations with only one category, making differences in federation composition particularly important.

T denotes a Yes in the Tested field. U denotes any other value. A different flag may reflect reporting conventions. The archive does not tell us who used steroids or who underwent a test. Use of a single federation limits some rule differences but cannot eliminate selection bias.

**Estimand.** Calculate the 50th, 75th, 80th, 90th, 95th and 99th DOTS percentiles separately within T and U using linear interpolation. Include everyone at or above the cutoff, including ties. Take each lift's mean within those same people. Report 100 × (mean U / mean T − 1). These nested tails select on a score derived from the total, so a widening gap can arise from differences in spread, bodyweights and entrant selection. It need not occur in a head-to-head comparison at equal DOTS.

**Intervals.** Require 100 identities per side and 30 above each threshold. Randomly allocate each side to 40 balanced blocks (seed 833). Recompute cutoffs and gaps after deleting each block pair. Use 1.96 times the delete-group jackknife standard error for approximate pointwise 95% margins. Changes from P50+ to P90+ use the difference within each replicate. The chart gives equal space to the six named cutoffs. These intervals approximate sampling variation, ignore meet-level clustering and have no multiple-comparison correction. The largest observed gap is not a formal test that it exceeds every other gap.

**Adjustment.** In the default men's raw USPA 2023–25 comparison, fit separate ordinary least squares models inside each tail. Predict lift kg, total kg or DOTS with an intercept, U indicator, age and bodyweight with quadratic terms and calendar year indicators. Report the U coefficient and HC1 robust 95% interval conditional on the selected tail. These are common-slope associations that assume adequate overlap. They do not correct selection into a category. Threshold uncertainty is excluded from these adjusted intervals.

**Data format.** In comparison.json, grid keys are period, federation, equipment, sex, age band and bodyweight band separated by vertical bars. Counts and thresholds are ordered T then U. Each stats row lists T mean, U mean, relative gap, lower limit and upper limit. Rows are squat, bench, deadlift, total, DOTS and bodyweight. The change arrays contain the difference in percentage points and its 95% margin. Only aggregate results ship.

## Meet simulator and 2025 backtest

### What counts as a meet?

The [extractor](meet_data.py) reads the same bulk archive as the other studies. The [model](meets.py) uses US meets from 2022–2025 under USPA, USAPL and WRPF. A meet key combines federation, start date, country, state, town and meet name. This can split simultaneous events listed under different names or merge indistinguishable records. The local cache uses name and sex hashes for deduplication. Keep the cache private.

Count distinct recorded people across all events except explicit no-shows. Keep meets with 10–180 people. This is a proxy for registrations. Missing records, scratches and double entries can make posted meet size differ from the original roster. A user forecasting from registrations should also try a smaller attendance scenario.

Only full-power entries in supported sex, equipment and division categories with a reported class are eligible for the fields. Use federation-specific division labels with selected USAPL codes translated into readable labels. The selector represents the division entered, which need not be the narrowest age category available. Automatic class uses historical class limits as a convenience. Check the selected limit against the meet's entry form. Distinct divisions can include the same lifter. Within a division, retain one entry per person and prefer the highest total. Count DQ and DD entries with class information among opponents, excluding guests. For performance rankings require positive numeric places, totals 50–1,500 kg, bodyweights 30–300 kg and DOTS 1–900. Uncontested means no other recorded class entrant under these rules, even if no opponent ultimately posts a valid total.

### Replaying the field

Use 2022–24 finisher entries as scenarios. Group by federation, tested flag, sex, equipment and division. For class forecasts also match the weight class. Require at least 100 historical entry slots across 20 meets. The division and class estimates are separate marginal probabilities. Do not multiply them to estimate a joint win probability.

1. Remove one finisher and keep the remaining field. For division wins record the highest rival DOTS. For class wins and podiums record the highest and third-highest rival totals. If a rival is absent the threshold is zero. A tie goes against the projected lifter. For a five-finisher minimum, mark the division outcome ineligible when fewer than four other finishers remain.
2. Every entry provides a replay. This weights fields by eligible participants, so a large division contributes more scenarios than a small one. Bin overall meet size in groups of five centered at 12, 17, 22 and so on. For requested roster N, give each scenario in bin B weight exp(−0.5 × [ln(B/N) / 0.28]²). At the extremes, little nearby history can make predictions unstable.
3. Sum the weights of scenarios a projected performance beats and divide by all weights, including ineligible scenarios. The implementation sums the distributions exactly, avoiding Monte Carlo sampling error. Missing qualification caps the best achievable probability. The expected winning mark averages the larger of the entrant and strongest rival in eligible scenarios. Expected class size includes the projected entrant.
4. For each probability target, find the first rival threshold with sufficient cumulative weight and clear it by 0.01 DOTS or kg. A zero threshold needs any valid score. Convert to totals in 2.5 kg steps taking score rounding into account. A plate-loaded target may exceed the requested probability. No attempt selection, PR probability or bomb-out risk is modeled.

### Evaluation on unseen meets

No 2025 rows contribute to field estimation. The backtest uses actual 2025 participant counts and achieved performances. It measures competition forecasts conditional on those inputs. Individual athletes may recur across years. A strong result here cannot establish prediction quality for an athlete's future total, registration-to-attendance changes or actual award rules.

| Outcome | 2025 entries | Meets | Predicted | Observed | Brier | Baseline Brier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Highest DOTS | 22,935 | 724 | 25.19% | 24.43% | 0.10409 | 0.14137 |
| Highest DOTS, at least five finishers | 22,935 | 724 | 7.93% | 6.08% | 0.04223 | 0.05656 |
| Class win | 17,241 | 720 | 54.41% | 56.31% | 0.17346 | 0.22141 |
| Class podium | 17,241 | 720 | 86.51% | 87.99% | 0.06896 | 0.09563 |
| Uncontested | 17,241 | 720 | 29.74% | 33.42% | 0.16575 | 0.18777 |

Of 23,753 eligible 2025 entries, the minimum history rules exclude 818 from division checks and 6,512 from class checks. Held-out US data cover USPA and USAPL. WRPF is available for historical simulation only. Best Lifter is reconstructed as strict highest DOTS, with an optional minimum of five finishers. Class win and podium use posted places 1 and 1–3. Uncontested uses the recorded field. Differences between predicted and observed values can reflect tiebreaks, missing competitors and meet mix.

The Brier score averages (probability − binary result)². Lower is better. The baseline always predicts the 2022–24 outcome rate for the same group. The five equal-width probability bands show calibration, omitting empty bands. Forecasts are correlated within meets. No statistical independence or significance claim is made.

For reverse targets, remove the 2025 entrant and check whether the unrounded model threshold plus one hundredth beats the strongest remaining rival. At the 90% setting the resulting coverage is 89.19% for division DOTS and 90.11% for class total. At the 25% setting it is 29.37% and 41.04%, respectively. A valid total alone wins many classes, so exact low targets can be impossible. This threshold check uses rival marks rather than a hypothetical ruling on ties.
