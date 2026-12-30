"""Replay a simulated three-way pot with a short stack and two winners."""

from pokernight.engine import (
    FULL_DECK,
    Action,
    Move,
    Table,
    evaluate,
    parse_cards,
    replay,
    start_hand,
)


def main() -> None:
    # Order is clockwise from the small blind, then burn/flop, burn/turn, burn/river.
    top = parse_cards("Kh Qh Ah Kd Qd Ad 9s 2c 3s 7h Ts 8c Js 4d")
    deck = top + tuple(card for card in FULL_DECK if card not in top)
    table = Table((10, 20, 50))
    hand = start_hand(table, deck=deck)
    print("Starting stacks", table.stacks)
    print("Blinds posted", hand.bets)
    for action in (
        Action(0, Move.RAISE_TO, 10),
        Action(1, Move.RAISE_TO, 20),
        Action(2, Move.CALL),
    ):
        hand = hand.apply(action)
        print(f"Seat {action.seat} {action.move.value:<8}  committed {hand.committed}")

    assert hand.result is not None
    print("Board", *hand.board)
    for seat in range(len(table.stacks)):
        cards = hand.hole_cards(seat)
        rank = evaluate(cards + hand.board)
        print(f"Seat {seat}", *cards, rank.category.name, rank.tiebreak)
    for i, pot in enumerate(hand.result.pots):
        print(f"Pot {i} has {pot.amount} chips, won by seats {pot.winners}")
    print("Final stacks", hand.stacks)
    assert replay(table, deck, hand.history) == hand


if __name__ == "__main__":
    main()
