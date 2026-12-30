# Adaptive AI · v0.8.0

In **Play against AI**, select **Adaptive AI**. Fold the first hand and reload. The first-action counter should show one observation and one fold for a new browser. Switch opponents and return to resume that table. Saved reviews still compare your decisions with the frozen v0.3.0 self-play policy.

## What changes during play

A contextual bandit chooses one of four plans per 40-chip hand with 1/2 blinds. The plans are maximum pressure, check/call, the existing tight rule-based player and a value plan that calls preflop and pushes with a made pair or better after the flop. The value plan uses the tight policy on high-card boards. The selector estimates net chips for each plan and picks the highest estimate. Its inputs stay fixed during the hand. The chosen plan reacts to betting and the board.

The model uses the bot's ranks, pair status, suitedness, position and interactions with three opponent rates. Each finished deal contributes at most one observation from the human's first action. The rates measure folds, raises and raises to at least 20 chips. Four prior observations smooth the estimates, with prior means of 25%, 25% and 12.5%. A walk with no human action adds no observation. PostgreSQL stores counters per browser and practice opponent. The weights stay fixed. The selector has no access to the other seat's cards or future board.

For example, with the button and no history, the exported model chooses the value plan with pocket aces and the tight plan with seven-deuce offsuit. With suited king-queen it chooses value after 40 passive openings and check/call after 40 large raises. These are examples of behavior, not recommendations.

## Training and evaluation

Using the [training environment](../README.md#train-on-cpu), run from the repository root.

```sh
python -m experiments.adaptive
```

The full run produces model coefficients, per-hand chip changes and summary metrics in `runs/adaptive/`. Use `--quick` for a separate smoke run. The app loads the [exported coefficients](../src/pokernight/training/adaptive.json). The two models use PyTorch double-precision ridge regression with penalty 8, fitted to the same simulated returns. The ablation drops the three profile rates and their interactions.

Training uses 240 sessions of 48 hands, alternating seats. Each of 11,520 contexts gets four matched rollouts with shared deck and seat seeds. A single uniformly chosen trajectory supplies the next profile update. Opponents comprise the three baselines plus randomized mixtures of pressure and calling, tight play and random moves, and minimum betting and tight play. Training deck seeds start at 2^54. Evaluation seeds start at 2^55.

Each evaluation opponent faces each policy on 960 fresh deals played in both seats. Two mirrored 24-hand sessions keep separate memories so a repeat of the same deck cannot affect its own evaluation. This gives 40 independent paired blocks and 34,560 evaluation hands. The reference is the shipped seed-101 self-play network. The first three opponents are held out as standalone policies. Minimum betting and pressure also appear as components of training mixtures.

| Opponent | Adaptive | Without history | Original network |
| --- | ---: | ---: | ---: |
| Minimum bet | +188.2 | +200.4 | −1.2 |
| Maximum pressure | +117.8 | +105.8 | −17.1 |
| Original network | +111.7 | +103.3 | −29.7 |
| Random | +128.5 | +154.7 | +114.8 |
| Check/call | +269.6 | +215.3 | +1.0 |
| Rule-based | +10.9 | −63.7 | +17.7 |

Values are big blinds per 100 hands. Across the first three rows, the adaptive selector gained **155.2** over the original network (95% paired bootstrap interval **114.0 to 194.9**). Its gain over the ablation was **2.7** (**−13.3 to 18.7**). The data support an improvement over the original network on this lineup. The independent contribution of opponent history remains uncertain. The rule-based matchup also illustrates a regression against the original network.

Intervals resample 40 paired blocks 4,000 times with seed 811, keeping opponents and mirrored deals together. They measure evaluation variability for one fitted model. Training-seed variation, human play, longer sessions and changing opponent styles remain untested. [Full metrics and intervals](../experiments/adaptive-results.json)
