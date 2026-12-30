# PokerNight baseline results

12,000 simulated hands across 2,000 independent deals. Each deal was played with every seating of the three policies and fresh 100 BB stacks.

## Net big blinds per 100 hands

| Policy or paired difference | bb/100 | 95% bootstrap interval |
| --- | ---: | ---: |
| random | -160.97 | [-238.99, -84.50] |
| check_call | -156.27 | [-238.58, -70.93] |
| rule_based | +317.24 | [+255.50, +378.30] |
| random - check_call | -4.71 | [-157.77, +145.45] |
| random - rule_based | -478.22 | [-590.90, -369.32] |
| check_call - rule_based | -473.51 | [-595.25, -348.15] |

Intervals use 3,000 bootstrap samples of whole deals. Differences compare the two policies at the same three-player table. They do not estimate heads-up win rates.

## Equity checks

Each point summarizes 100 independently seeded estimates. Coverage counts how often the 95% Hoeffding interval contains exact equity.

![Mean absolute error against median runtime for both fixtures](accuracy.png)

### Turn

Exact equity was 29.5455% over 44 outcomes (13 wins, 0 ties, 31 losses). One enumeration took 9.34 ms.

| Samples | Mean absolute error (pp) | Median ms | Coverage |
| ---: | ---: | ---: | ---: |
| 32 | 6.389 | 5.43 | 100.0% |
| 128 | 3.232 | 7.68 | 99.0% |
| 512 | 1.751 | 9.38 | 99.0% |
| 2,048 | 0.779 | 14.15 | 100.0% |

### River

Exact equity was 70.5051% over 990 outcomes (667 wins, 62 ties, 261 losses). One enumeration took 75.81 ms.

| Samples | Mean absolute error (pp) | Median ms | Coverage |
| ---: | ---: | ---: | ---: |
| 32 | 5.754 | 3.70 | 100.0% |
| 128 | 2.778 | 12.64 | 100.0% |
| 512 | 1.449 | 48.09 | 100.0% |
| 2,048 | 0.839 | 177.44 | 100.0% |

Timing varies by machine. See [summary.json](summary.json) for inputs, environment and seeds. The source digest identifies the files used for this run.
