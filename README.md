# PokerNight

PokerNight is a Texas Hold'em research and training project. The first milestone is a playable Python rules engine for simulated hands. It runs locally with Python 3.11+ and has no runtime dependencies.

| Mode | Available now | Planned |
| --- | --- | --- |
| AI Training | Single-hand simulation, legal moves, player observations and reproducible deals | Monte Carlo equity, baseline opponents, game theory and PyTorch self-play |
| Poker Night | Design proposal | Phone-based joining, buy-ins, stacks, pots and session history |
| Hand Analysis | Replay of simulated hands with a known deck | Completed-hand entry, decision review, charts and photo import |

Live sessions are for table management. Strategy tools are reserved for simulated games and completed hands.

[Development roadmap](docs/roadmap.md) · [Proposed architecture](docs/architecture.md) · [Rules and replay contract](docs/engine.md)

## Run the first hand

From the repository root in PowerShell, create a virtual environment and install the project with its development tools.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe examples/play_hand.py
```

On Linux or macOS use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

The [example](examples/play_hand.py) starts with stacks of 10, 20 and 50. Aces win the 30-chip main pot. Kings win the 20-chip side pot. The third player keeps the 30 uncommitted chips. The script then verifies that replaying the actions produces an identical final state.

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
