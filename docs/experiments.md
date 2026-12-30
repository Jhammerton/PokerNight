# Measuring showdown equity and baseline play

[Reference report](../experiments/reference/README.md) · [Machine-readable summary](../experiments/reference/summary.json)

## Reproduce the study

Use Python 3.11 from the repository root. After the [initial setup](../README.md#run-the-first-hand), run the following commands in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m pip install -r experiments/requirements.txt
.\.venv\Scripts\python.exe -m experiments.run
```

The full run writes to `runs/baselines/`. Add `--quick` for a 60-hand smoke test under `runs/smoke/`. Use `--out runs/another-run` to keep an earlier run. The runner replaces files of the same names in the target directory.

| File | Contents |
| --- | --- |
| `README.md`, `accuracy.png` | Report and chart |
| `summary.json` | Input cards, settings, table, seeds, scores, bootstrap intervals and environment |
| `equity.jsonl` | One record per estimate with outcomes, seed, time and interval |
| `hands.jsonl` | One record per simulated hand with deal group, exact deck, seat assignment, random seeds, actions and final stacks |

The repository includes the compact reference outputs. The full logs stay local. The base commit records HEAD when the experiment started. The digest covers normalized Python sources under `src/pokernight`, experiment scripts, plotting requirements and project configuration, including local edits. Use the same interpreter and inputs to replicate random draws. Timings depend on hardware and load.

## Equity model

The unit is the share of one equally contested pot at showdown. The hero receives 0 for a loss, 1 for an outright win, or 1/k for a tie among k winners. The calculator ignores folds, side pots, future bets, odd-chip rules and opponent tendencies. It measures card equity. Decision values require additional assumptions.

Known hands and board cards are removed from the deck. Each trial samples the remaining board and two cards per unknown opponent without replacement. Trials are independent, so the same river can appear again on a later draw. Unknown holdings are uniform conditional on visible cards. The ordering of unseen board cards does not affect final showdown strength, so exact enumeration can visit each combination once. The default exact calculation refuses more than 100,000 outcomes.

```python
from pokernight.engine import parse_cards
from pokernight.equity import Scenario, estimate, exact

river = Scenario(parse_cards("8h 7d"), parse_cards("Kc 7s 4d 2h 2c"))
print(exact(river))
print(estimate(river, samples=2048, seed=42))
```

One unknown opponent is the default. For a mix of known and unknown opponents pass `opponents=(parse_cards("As Ad"), None)` or repeat the command-line flag with `--opponent "As Ad" --opponent "?"`. From one to eight opponents are supported. Supply a seed to reproduce a Monte Carlo estimate. The CLI defaults to seed 42 and 10,000 samples.

### Uncertainty and checks

For n independent shares, the estimate is the sample mean. The standard error is the sample standard deviation divided by √n. The two-sided Hoeffding interval uses a half-width of √(log(40)/(2n)), clipped to [0, 1]. It bounds fixed-sample error for shares in [0, 1], including fractional ties. It is intentionally conservative. It does not describe uncertainty about opponent ranges or support repeated stopping when an estimate looks favorable. Enumeration reports zero sampling error.

Each fixture uses 100 separate seeds at each of 32, 128, 512 and 2,048 samples. The report measures the mean absolute difference from exact equity in percentage points, median elapsed time per estimate, and fraction of intervals covering the truth.

- **Turn.** K♥ Q♥ versus A♠ A♦ on J♥ T♥ 2♣ 3♠ wins on nine hearts, the three other nines and A♣. The remaining two aces in the deck are A♥ and A♣. A♥ already counts among the hearts. The exact fraction is 13/44.
- **River.** 8♥ 7♦ on K♣ 7♠ 4♦ 2♥ 2♣ faces one unknown hand. Among 990 possibilities there are 667 wins and 62 ties. The expected share is (667 + 62/2)/990.

At 2,048 samples, mean error fell below one percentage point in both fixtures. Exact enumeration was faster than the largest sample budget in these small cases. The turn fixture reuses cached rankings on repeated boards, which also affects time per sample. These two cases do not establish preflop throughput or range-model accuracy.

## Policies

Every policy receives the same type of seat observation and its own seeded random stream. The simulator alone sees future cards. The equity calculator is independent of the agents. None of these three policies has learned parameters.

| Player | Decision rule |
| --- | --- |
| Random | Choose uniformly among legal move types. When raising, choose uniformly among legal integer targets, including both endpoints. |
| Check/call | Check whenever possible and otherwise call, even all-in. |
| Rule-based, preflop | Raise to 3 BB in an unraised pot with TT or better, AK or suited AQ. Call raises with those premium hands. Continue against at most 3 BB with any pair, two cards ten or higher, or suited consecutive ranks. Check for free and otherwise fold. |
| Rule-based, postflop | With two pair or better that improves on the river board, or two pair or better before the river, bet half the pot if checked to and otherwise call. For other hands of at least one pair, call up to half the current pot. Check for free and otherwise fold. |

The rule-based player rounds half-pot bets down and clamps raise targets to the legal range. The pot includes the outstanding bet. This simple opponent ignores draws, position, bluffing and hand history.

## Duplicate-deal comparison

The table uses blinds of 1 and 2, seat 0 on the button and 200 chips per player. Each of 2,000 independently shuffled decks is played six times using every permutation of the three agents. Each agent occupies each seat twice per deal. A fresh stack and fresh policy streams are used for each hand. Deck, policy, equity and bootstrap streams have separate seeds.

1. For each policy and deal, sum final minus initial chips across all six seatings. Multiply by 100 and divide by six hands and two chips per big blind.
2. Average these scores across deals to obtain big blinds per 100 hands (bb/100). Subtract two means to obtain a paired difference.
3. Draw 2,000 whole deal groups with replacement and recompute all means and differences using the same groups. Repeat 3,000 times. Report the 2.5th and 97.5th percentiles. Treating the six seatings as independent would discard their shared cards.

The rule-based player earned +317.24 bb/100 in this lineup. Random and check/call differed by −4.71 bb/100 with a 95% interval from −157.77 to +145.45. The latter result is inconclusive. Large swings are plausible because the random policy can choose very large raises and the passive player always calls. These pointwise intervals describe a fixed synthetic lineup and stack depth. They cannot establish general playing strength. Future training should use separate evaluation seeds and held-out opponents.
