"""Export a reproducible completed simulation for the Hand Analysis importer."""

import json

from pokernight.engine import FULL_DECK, Action, Move, Table, parse_cards, replay
from pokernight.review.export import export_hand


def example():
    top = parse_cards("As Kh Ad Qh 4c Jh Th 2c 5c 3s 6c 9h")
    order = top + tuple(card for card in FULL_DECK if card not in top)
    return replay(
        Table((40, 40)),
        order,
        [
            Action(0, Move.RAISE_TO, 6),
            Action(1, Move.CALL),
            Action(1, Move.RAISE_TO, 6),
            Action(0, Move.CALL),
            Action(1, Move.RAISE_TO, 12),
            Action(0, Move.CALL),
            Action(1, Move.CHECK),
            Action(0, Move.RAISE_TO, 16),
            Action(1, Move.CALL),
        ],
    )


if __name__ == "__main__":
    print(json.dumps(export_hand(example(), 0, "Hearts on the river"), indent=2))
