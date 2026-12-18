# Powerlifting Analytics

**How much does the size of a competition change your chances of winning?**

As a competitive powerlifter, I wanted to know what total I should aim for before signing up for a meet. I built a dashboard that uses past competitions to estimate how often a projected squat, bench press and deadlift would win.

In one example, a **740 kg total** wins the lifter’s weight class in **80%** of simulated 60-person meets. With 120 competitors, the same total wins **53%** of the time.

[View the simulator](simulator.png) · [Download the dashboard and data](https://github.com/Hunter-Agnew/Powerlifting-Analytics/archive/refs/heads/main.zip) · [See how I tested the forecasts](methods.md#meet-simulator-and-2025-backtest)

![Meet simulator showing a lifter’s chances of winning and the total needed to reach a chosen goal](simulator.png)

## Meet simulator

Unzip the download and open **index.html** in a browser. Everything runs locally. No installation, account or upload required.

1. Open **Meet simulator** and enter the total number of competitors at the meet, including yourself.
2. Choose the competition and lifter categories, then enter your bodyweight, weight class and projected lifts in kilograms.
3. Change the number of competitors while keeping your lifts the same. Compare your odds of winning your weight class with your odds of leading the division across weight classes.

Your **total** is the sum of your three lifts. **DOTS** adjusts that total for bodyweight so athletes in different weight classes can be compared.

### One lifter, three meet sizes

This example uses a 98 kg lifter in the men’s raw Open division at a tested USPA meet. A 275 kg squat, 165 kg bench press and 300 kg deadlift add up to 740 kg.

| Roster | Highest DOTS in division | Win the 100 kg class |
| ---: | ---: | ---: |
| 45 | 47.4% | 83.5% |
| 60 | 42.1% | 80.0% |
| 120 | 7.8% | 53.4% |

For 60 participants, the model's **90% targets** are 508.03 DOTS (820 kg at this bodyweight in 2.5 kg steps) and 770 kg for a class win. Change the minimum field size to five to see whether a Best Lifter award is even possible in enough replays.

### How well did it work?

I used 2022–24 fields and evaluated 2025 entrants using their achieved scores. A class win was forecast 54.4% of the time and recorded 56.3% of the time across 17,241 supported entries. For 22,935 division entries, the model forecast 25.2% highest-DOTS finishes and 24.4% actually led on DOTS. The top forecast band was too optimistic, averaging 90.9% against 85.5% observed. The archive supplies placings but lacks a consistent Best Lifter award field. The simulator reconstructs that outcome.

[Backtest design](methods.md#meet-simulator-and-2025-backtest) · [Replay code](meets.py) · [Aggregate fields and validation](meets.json)

## Which lift has the largest gap?

I wanted to know whether competition category matters more near the top of the field. The dashboard opens with men’s raw USPA results from 2023–2025. The study compares group averages above each group's own DOTS cutoff. A positive percentage means the Untested / Unspecified average is higher.

| Top fraction by DOTS | Tested / other | Squat | Bench | Deadlift | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Half | 3,149 / 1,959 | +8.6% | +11.4% | +6.0% | +8.2% |
| Top 20% | 1,262 / 784 | +10.5% | +13.8% | +7.4% | +10.0% |
| Top 10% | 630 / 392 | +12.3% | +15.0% | +7.9% | +11.1% |
| Top 1% | 63 / 40 | +17.6% | +19.4% | +8.9% | +14.5% |

**Bench had the largest percentage gap at all six cutoffs.** Squat had the largest absolute gap in kilograms at P90+. These are observed rankings with uncertainty. The top 1% includes just 40 lifters on one side.

Bodyweight differed by 11.7 kg in the top tenth. Accounting for age, bodyweight and meet year reduced the estimated total gap from 80.3 to 37.0 kg. The comparison remains observational. Category labels cannot establish drug use, the reason someone entered a meet or how much steroids changed any lift.

![Category gaps by DOTS cutoff and adjusted estimates](comparison.png)

See [study methods](methods.md#competition-category-study), [code](comparison.py) and [results](comparison.json).

## Strength calculator

**How impressive is a 700 kg total?** That depends on who lifted it, what equipment they used and who else entered the meet.

At 98 kg bodyweight, a 28-year-old man lifting 700 kg raw scores **434.7 DOTS**. That puts him at the **83.8th percentile** among 60,563 comparable lifters in this dataset. Put him against nine independent draws from that same pool and his chance of beating everyone drops to **19.89%**. A high percentile and a likely win are different things.

![Dashboard showing the example lifter, a DOTS histogram and best-lifter simulation](preview.png)

## Try three experiments

1. **Change the competition.** Switch from all federations to USAPL or USPA tested. The lifter's DOTS stays the same. The comparison group changes.
2. **Grow the field.** Move from nine rivals to 44. Compare the simulation with the probability calculated directly from the score distribution.
3. **Change gear.** With Raw selected, compare the projected totals for knee wraps and single-ply equipment. Check the typical size of the prediction errors before drawing conclusions.

## What I wanted to find out

As a lifter competing in wraps, I wondered how much my ranking depended on the size and strength of my category. I started investigating this question in a solo data science project at Columbia in 2022. The notebook explored performance distributions and simulated competitions. This independent, AI-assisted rebuild adds a reproducible pipeline, held-out tests, equipment models, an adaptive forecasting experiment and an offline dashboard.

DOTS puts totals at different bodyweights on a common scale. The experimental score here is a **peer percentile**. It asks how a performance ranks within a sex, age and equipment group. Two lifters at the 90th percentile each outscore roughly nine in ten peers. That comparison leaves open what either could lift under the other's conditions.

## Three findings from the 2025 tests

| Question | Result | Takeaway |
| --- | --- | --- |
| Do age and equipment matter for rankings? | Across 22 groups the average gap between each group's mean percentile and 50 fell from 12.42 to 4.69 points. | Peer ranks put groups closer to a common midpoint. This measures calibration, and cannot establish competitive fairness. |
| Can we estimate a lifter's next equipped total? | Regression missed by 22.40 kg for wraps and 50.49 kg for single-ply on average. | The gains over a simple multiplier were small, especially relative to individual errors. |
| Can an algorithm learn which forecast to use next? | Repeating the last raw score missed by 15.58 DOTS. Adaptive selection missed by 16.93. | I would start with the last score. |

[Methods and limitations](methods.md) · [Aggregate results](results.json) · [Analysis](analysis.py) · [Python tests](test_project.py) · [Dashboard tests](test_dashboard.mjs)

## Design decisions & FAQ

<details>
<summary>Why use one recent result per person?</summary>

Counting every appearance gives frequent competitors more influence. Each pool uses the latest eligible entry per lifter within the selected group. A lifter can appear in multiple pools, so never add pool counts together.

</details>

<details>
<summary>Why does a top-20% lifter lose most simulated meets?</summary>

If you beat 80% of possible rivals individually, the chance of beating nine independent rivals is 0.8 raised to the ninth power, about 13%. A real invitational and a local novice meet will draw very different opponents. The strength calculator assumes everyone comes from your selected pool. The meet simulator instead replays actual fields.

</details>

<details>
<summary>Can this predict a weight-class medal?</summary>

The Meet simulator tab estimates the chance of finishing in the top three of a recorded weight class given your projected total. Your lifts still have to count on meet day. Class sizes, missing competitors and local tiebreak rules can change the outcome.

</details>

<details>
<summary>How much do wraps add?</summary>

The median ratio among training pairs corresponds to about 3.7% more total at the later wraps meet. Changes in training, bodyweight, rules and meet selection also affect that number. The study cannot isolate what the wraps caused.

</details>

<details>
<summary>Does a tested category prove someone was drug tested?</summary>

No. The flag describes the competition category. “Untested / Unspecified” means the record has no tested flag. It does not establish whether a lifter used any substances.

</details>

<details>
<summary>What would you validate next?</summary>

Separate championships from local meets and test the forecasts against advance registration lists and published award sheets. For equipment changes, test whether the small improvement over a multiplier holds up across years and federations.

</details>

## Reproduce the analysis

Use Python 3.12 and Node.js 22 or newer for the tests. The commands below use a POSIX shell. The checked-in results are enough to run the tests and rebuild the dashboard.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --only-binary=:all: -r requirements.txt
python -m unittest -v
node --test test_dashboard.mjs
python render.py
```

To rebuild the data as well, download the full [OpenPowerlifting archive](https://openpowerlifting.gitlab.io/opl-csv/files/openpowerlifting-latest.zip) outside the repository. The live file changes. See the [snapshot identifier](methods.md#source) before comparing numbers.

```sh
python prepare.py ../openpowerlifting-latest.zip
python analysis.py
python comparison.py
python meet_data.py ../openpowerlifting-latest.zip
python meets.py
python render.py
python -m unittest -v
node --test test_dashboard.mjs
```

Keep the local private/ directory out of version control. Review new results, refresh the screenshots and update this write-up before publishing a different snapshot.

**[Hunter Agnew](https://github.com/Hunter-Agnew)** · Data from the [OpenPowerlifting project](https://www.openpowerlifting.org/) · [Data repository](https://gitlab.com/openpowerlifting/opl-data)
