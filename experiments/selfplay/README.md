# Self-play and game theory results

![Kuhn exploitability and heads-up policy returns over training](curves.png)

## Kuhn poker

After 10,000 full-tree iterations, player zero earned -0.055546 chips per hand under the average profile. The game value is -0.055556. Exploitability was 0.002318 chips per hand.

## Heads-up Hold'em

Each policy faced 5 opponents on 384 deals in both seats. Cells show mean ± sample standard deviation over 3 training seeds, in bb/100. The final column pairs the two variants within each seed.

| Training hands | Three sizes | All-in raises only | Three sizes minus all-in only |
| ---: | ---: | ---: | ---: |
| 0 | -28.9 ± 4.0 | -5.1 ± 4.2 | -23.8 ± 2.7 |
| 2,048 | +24.3 ± 17.8 | -6.7 ± 6.7 | +31.1 ± 15.1 |
| 4,096 | +30.3 ± 21.0 | +8.5 ± 13.3 | +21.8 ± 18.0 |
| 8,192 | +17.4 ± 8.0 | +11.4 ± 13.6 | +6.0 ± 14.1 |

### Final checkpoint by opponent

| Opponent | Three sizes | All-in raises only |
| --- | ---: | ---: |
| random | +108.3 ± 19.1 | +119.2 ± 56.6 |
| check_call | +0.7 ± 1.2 | -6.2 ± 0.3 |
| rule_based | +2.6 ± 3.4 | -10.4 ± 12.2 |
| min_bet | -7.3 ± 1.6 | -34.5 ± 2.1 |
| pressure | -17.4 ± 18.8 | -11.0 ± 22.3 |

## Compute and interpretation

49,152 training hands and 92,160 evaluation hands took 47.5 seconds elapsed with 2 worker(s). Hold'em used 82.9 CPU seconds total. Each worker used one Torch thread.

Kuhn exploitability uses exact best responses. Hold'em scores are empirical against this opponent set. The shaded bands measure training-seed variation on shared deals. They exclude uncertainty from drawing a different evaluation set.

[Inputs, per-seed results, strategies and checkpoint digests](learning.json)
