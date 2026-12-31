# PokerNight

PokerNight combines an in-person table manager with an offline Texas Hold'em research project. Track a game with friends from a phone, simulate hands locally, or reproduce a self-play experiment.

| Mode | Available now | Planned |
| --- | --- | --- |
| AI Training | Play heads-up against five opponents, review decisions, run equity experiments, Kuhn CFR and PyTorch self-play | More diverse training opponents and broader evaluation |
| Poker Night | Host approval, phone joining, [starting chip planner](docs/live.md#plan-starting-chips), buy-ins, stacks, pots, payouts and history | Account recovery and host transfer |
| Hand Analysis | Manual entry, simulator imports, street replay, equity and policy comparisons and [on-device neural card recognition](docs/vision.md) | Broader testing across decks and phones |

Live sessions are for table management. Strategy tools are reserved for simulated games and completed hands.

[Development roadmap](docs/roadmap.md) · [Architecture](docs/architecture.md) · [Rules and replay contract](docs/engine.md) · [Deployment tests](docs/deployment.md)

## Explore v1.0.0

![PokerNight lobby with live table controls, practice and analysis](docs/screenshots/home.png)

Follow the [local setup](docs/live.md), then open [Research](http://127.0.0.1:8000/#research) in the lobby. Each chart links to a study with reproducible commands or run details.

| Question | Result |
| --- | --- |
| [Does adaptation help?](docs/adaptive.md) | The adaptive selector gained 155.2 big blinds per 100 hands over the original network on three benchmark opponents. The gain from history alone remains uncertain. |
| [How accurate is sampled equity?](experiments/reference/README.md) | On one river, increasing the sample count from 32 to 2,048 reduced mean absolute error from 5.754 to 0.839 percentage points. |
| [Can a camera read a whole hand?](docs/vision.md) | The neural pipeline read 46 of 144 synthetic scenes exactly. Review each detected card before saving. |

## Play against AI

<img src="docs/screenshots/practice.png" width="300" alt="Heads-up practice on the flop with a check or adjustable bet">

After [local setup](docs/live.md), choose **Play against AI** in the lobby. Each opponent has a separate table on this browser. **Adaptive AI** learns your opening tendencies from completed practice hands. You can also play against the original self-play network, a rule-based player, a random player or a bot that always checks or calls.

For a first hand, select **Check / call**, call the small blind and check through the flop, turn and river. Choose **Save & review decisions** to see equity and compare your choices with the trained policy. Use the browser back button to return. **Next hand** replaces the previous deal, rotates the button and resets stacks to 40 chips. Hands, wins and net chips accumulate per opponent. Only saved hands enter the replay library.

## Track your results

Open **Player analytics** in the lobby or **View analytics** from practice. Filter completed hands by opponent and select the last 20, 100 or 500 hands. Move the slider under the chip chart to inspect each result. **Poker nights** shows your buy-ins, cash-outs and session results for closed tables on this browser.

<img src="docs/screenshots/analytics.png" width="300" alt="Mobile analytics dashboard illustrated with 20 synthetic practice results">

The example uses synthetic data. Earlier practice hands count toward lifetime totals. Detailed trends start with v0.9.0. See [metric definitions and a worked example](docs/analytics.md).

## Host a poker night

To review a finished hand, open **Hand analysis** in the lobby. Choose **Open example** to replay a flush draw, **Enter a hand** to record a game, or **Import JSON** to load a simulator export. Generate an importable example with `python examples/export_hand.py`. A finished live session also offers **Review a hand**. Enter its hand number and hand history to match the settled pot.

Each decision shows the cards available at that point. Equity assumes uniformly random opponents. Call values assume betting ends after the call. The heads-up model frequencies come from the v0.3.0 self-play experiment. Unknown opponent cards stay blank and can leave the final showdown result unresolved.

The [live session guide](docs/live.md) covers setup, sharing a table with phones and recovering from a connection drop. The React client and FastAPI service share one origin. PostgreSQL records each edit and checks that all chips balance.

![PokerNight host dashboard during a three-player session](docs/screenshots/table.png)

The offline engine, equity calculator, three baseline players and Kuhn solver use Python 3.11+ and the standard library. Neural self-play and plotting use optional PyTorch and Matplotlib packages.

## Research snapshot

The [adaptive strategy experiment](docs/adaptive.md) compares three policies against six simulated opponents. Across the three held-out policies the new selector earned +139.2 big blinds per 100 hands. A version trained without opponent history earned +136.5. The paired interval for the difference includes zero.

In a [heads-up self-play study](experiments/selfplay/README.md), the policy with three raise sizes improved from −28.9 to +17.4 big blinds per 100 hands across five fixed opponents. It still lost to both new opponents. Its final opening strategy treated pocket aces and seven-deuce offsuit almost alike. The [failure analysis](docs/learning.md) examines that result and the limits of the experiment.

![Kuhn strategy exploitability and Hold'em self-play returns](experiments/selfplay/curves.png)

In [12,000 simulated hands](experiments/reference/README.md), the fixed rule-based player finished ahead of both simpler baselines. The paired interval for random versus check/call included zero. This measures a specific three-player lineup with fresh stacks, and generalization to new opponents remains open.

![Simulation error across sample sizes on the turn and river](experiments/reference/accuracy.png)

See the [methods and reproduction guide](docs/experiments.md) for policy definitions, uncertainty calculations and limitations.

## Run the first hand

From the repository root in PowerShell, create a virtual environment and install the project with its development tools.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe examples/play_hand.py
```

On Linux or macOS use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

The [example](examples/play_hand.py) starts with stacks of 10, 20 and 50. Aces win the 30-chip main pot. Kings win the 20-chip side pot. The third player keeps the 30 uncommitted chips. The script then verifies that replaying the actions produces an identical final state.

## Train on CPU

After setup, run a small end-to-end training experiment with Python 3.11. Remove `--quick` for the full six-run study. The [research guide](docs/learning.md) also shows how to run the Kuhn solver alone and reload a saved policy.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[training]" -r experiments/requirements.txt
.\.venv\Scripts\python.exe -m experiments.learning --quick
```

## Compare an estimate with exact equity

Run these commands in the same PowerShell session. The first samples 2,048 possible rivers with replacement across trials. The second visits each of the 44 remaining cards once. The draw wins on 13 cards, giving **29.5455% equity**.

```powershell
.\.venv\Scripts\python.exe -m pokernight.equity --hero "Kh Qh" --board "Jh Th 2c 3s" --opponent "As Ad" --samples 2048 --seed 42
.\.venv\Scripts\python.exe -m pokernight.equity --hero "Kh Qh" --board "Jh Th 2c 3s" --opponent "As Ad" --exact
```

For the full study, install the plotting dependencies in a Python 3.11 environment and generate a local report under `runs/baselines/`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r experiments/requirements.txt
.\.venv\Scripts\python.exe -m experiments.run
```

## Use the engine

```python
from pokernight.engine import Action, Move, Table, replay, start_hand

hand = start_hand(Table((100, 100, 100)), seed=42)
hand = hand.apply(Action(0, Move.RAISE_TO, 6))
hand = hand.apply(Action(1, Move.FOLD))
hand = hand.apply(Action(2, Move.CALL))

view = hand.observe(2)
print(view.street.name, *view.board)
print(view.legal)
assert replay(hand.table, hand.deck, hand.history) == hand
```

Each action produces a new state. Seats are zero-based. A raise target is the player's total bet on the current street. Use `hand.legal` to inspect valid actions and `hand.result` for terminal payouts. Only the simulator should have access to the full deck.

## Verify

With the virtual environment active, run the following commands.

```sh
python -m pytest -q
python -m pytest -q -m exhaustive
python -m ruff check .
python -m ruff format --check .
```

The fast suite includes deterministic fixtures and 800 generated hands. It checks legal action sequences, chip conservation, information visibility and replay. The exhaustive suite enumerates all 2,598,960 five-card hands and compares each category frequency with a separate combinatorial calculation.

The evaluator uses every five-card subset of a holding, up to 21 subsets for seven cards. This provides a readable reference for testing future optimizations.

## License

[MIT](LICENSE)
