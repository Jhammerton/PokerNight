# How well does a self-play policy generalize?

[Results and learning curves](../experiments/selfplay/README.md) · [Per-seed measurements](../experiments/selfplay/learning.json) · [Training code](../src/pokernight/training/reinforce.py)

PokerNight separates two questions. Can a solver approach a known game value in a small imperfect-information game? Can a policy trained against its own earlier versions perform well against other Hold'em opponents? Only the first experiment measures distance from equilibrium.

## Reproduce the experiments

Run from the project root after [creating the environment](../README.md#run-the-first-hand). The reference run used Python 3.11.9 and PyTorch 2.10.0 on CPU.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev,training]" -r experiments/requirements.txt
.\.venv\Scripts\python.exe -m experiments.learning --workers 2
.\.venv\Scripts\python.exe -m pytest -q -o addopts=
```

The full run writes `runs/learning/`. Use `--quick --workers 1` to check the pipeline in `runs/learning-smoke/`. Use `--out runs/another-study` to avoid replacing existing outputs. Each worker runs one training job at a time with one Torch thread. The experiment uses deterministic algorithms, but platform, library or hardware changes may change floating-point results. Timings vary.

| File | Contents |
| --- | --- |
| `learning.json` | Settings, source digest, environment, average Kuhn policies, checkpoint digests, costs and scores |
| `curves.png`, `README.md` | Learning curves and tables |
| `{variant}-{seed}-{hands}.pt` | Policy parameters, action restriction and hand count for inference |
| `{variant}-{seed}-{hands}.csv` | Net chips by opponent, deal and seat |

Compact reports live in Git. Recreate the CSV files and weights locally with the command above. Model snapshots omit optimizer and pool state, so they support evaluation only. No live table data is used.

## 1. Validate counterfactual regret minimization

In Kuhn poker, each player antes one chip and receives one private card from J, Q and K. The remaining card stays hidden. Players can check or bet one chip. A bet can be called or folded. A showdown awards the pot to the higher card.

The [CFR solver](../src/pokernight/training/kuhn.py) visits all six deals and every action branch against a fixed strategy on each iteration. Information sets use only private rank and public actions. The histories use `p` for check/fold and `b` for bet/call. Regret matching normalizes positive cumulative regrets, falling back to equal probabilities. Regret updates use the opponent's reach probability. The average policy weights each strategy by its owner's reach probability.

Each player has six information sets and two actions at each, giving 64 deterministic response policies. We enumerate these policies separately for both players. A responder has to choose the same action when its observed history and private rank match, even across different hidden cards. Exploitability here is half the sum of the two players' possible gains from unilateral deviations.

Run this independently without PyTorch.

```python
from pokernight.training.kuhn import train

for result in train((1, 10, 100, 1000, 10000)):
    print(result.iterations, result.value, result.exploitability)
```

After 10,000 iterations the average profile returned −0.055546 chips per hand to the first player, close to the known −1/18. Exploitability fell from 0.458333 to 0.002318. Matching the value alone would be insufficient because two weak players can offset one another's errors.

The method follows [Zinkevich et al., Regret Minimization in Games with Incomplete Information](https://proceedings.neurips.cc/paper_files/paper/2007/file/08d98638c6fcd194a4b1e6992063e944-Paper.pdf). The equilibrium check uses the Kuhn analysis in [Hoehn's University of Alberta thesis](https://webdocs.cs.ualberta.ca/~games/poker/publications/hoehn.msc.pdf#page=29).

## 2. Train on heads-up Hold'em

Every hand starts at 20 big blinds per player with blinds of one and two chips. The learner alternates positions. Its opponent is drawn uniformly from a queue of up to four frozen copies. The queue starts with the untrained policy and receives a new copy every 1,024 hands. Only the learner updates.

- **Input.** Twenty-two normalized features summarize position, street, private ranks, suitedness, board texture, current made hand, pot, stacks and price. The network sees the acting seat's observation. The representation omits exact action sequences and compresses suit and kicker information.
- **Actions.** The five slots are fold, check/call, raise by half of the pot after calling, raise by the pot after calling and all-in. Integer targets respect legal minimums and stack caps. Duplicate amounts keep one slot. An illegal slot gets a logit of negative infinity before softmax.
- **Optimization.** Two tanh hidden layers of 48 and 32 units feed the logits. REINFORCE weights each sampled log probability by undiscounted terminal chip change divided by the initial 40 chips. Sum over learner decisions and average over 64 hands. Add an entropy bonus with coefficient 0.005, clip the gradient norm at 1 and use Adam at 0.003. There is no critic or supervised target.
- **Ablation.** Mask both intermediate raise slots during training and evaluation. Keep all-in raises, checks, calls and folds. The architecture, initial weights, training deals and budget are paired by seed. Changing the mask also changes the starting action distribution and the frozen opponents.

## 3. Evaluate without training on the test deals

Each variant trains with seeds 101, 202 and 303. Training deck seeds are `(seed << 32) + hand_index`. Evaluation always uses seeds 0 through 383. The two variants share training deals within a seed. Opponent selection, action sampling and network initialization have separate random streams. The same evaluation action streams are reused across checkpoints and variants.

Each checkpoint at 0, 2,048, 4,096 and 8,192 hands plays each evaluation deal in both seats against each opponent. The [three baselines](experiments.md#policies) are joined by two stress tests. The minimum bettor takes the minimum legal raise when the street price is at most one big blind, then checks or calls at higher prices. The pressure player always chooses the maximum legal raise and otherwise checks or calls. None of these five players participates in training.

Scores convert mean net chips per hand to big blinds per 100 hands. The overall score weights each opponent equally. The reported spread is sample standard deviation across three training seeds on shared evaluation deals. It is descriptive. To estimate uncertainty across deals separately, resample whole deal IDs with all corresponding seats, policies and checkpoints together. The fixed final checkpoint is the primary comparison. Repeatedly choosing the highest observed score on this evaluation set would bias the estimate.

## 4. What failed?

The full policy improved from −28.9 to +17.4 bb/100, but the 4,096-hand checkpoint scored +30.3. More training did not consistently improve results. The final paired advantage from adding intermediate raises was +6.0 bb/100 with a seed standard deviation of 14.1. Three runs are insufficient to establish a reliable advantage.

The final result depends on the random player. Against it, the full policy earned +108.3 bb/100. Across the remaining four players it averaged **−5.4 bb/100**. Both new opponents beat the final policy. The all-in-only variant also lost to both.

A diagnostic on the button exposed weak sensitivity to private cards. The full model's mean opening shove probability rose from 20.9% to 88.3% with pocket aces and from 20.5% to 85.5% with seven-deuce offsuit. This example compares probabilities directly, avoiding noise from sampling one action.

```python
from pathlib import Path
from statistics import fmean

import torch

from pokernight.engine import FULL_DECK, parse_cards, start_hand
from pokernight.training.heads_up import decision
from pokernight.training.reinforce import TABLE, load_player

for cards in ("As Ad", "7s 2d"):
    a, b = parse_cards(cards)
    top = parse_cards(f"Jh {a} Tc {b}")
    deck = top + tuple(c for c in FULL_DECK if c not in top)
    state = decision(start_hand(TABLE, deck=deck).observe(0))
    for hands in (0, 4096, 8192):
        probabilities = []
        for seed in (101, 202, 303):
            policy = load_player(Path(f"runs/learning/full-{seed}-{hands}.pt"))
            logits = policy.model(torch.tensor(state.features), torch.tensor(state.mask))
            probabilities.append(logits.softmax(-1)[4].item())
        print(cards, hands, fmean(probabilities))
```

A useful next experiment would compare a longer-lived, more diverse opponent pool with the current four-snapshot queue. Keep an untouched set of new deal seeds for that comparison. The present experiment cannot isolate the influence of the opponent pool, short stacks, feature compression or high-variance terminal rewards.
