"""Portable JSON-compatible hand histories from completed PokerNight simulations."""

from dataclasses import asdict

from pokernight.engine import Hand


def export_hand(hand: Hand, hero: int, title: str = "Simulated hand") -> dict:
    if hand.result is None:
        raise ValueError("Finish the hand before exporting")
    hand.hole_cards(hero)
    return {
        "title": title,
        "hero": hero,
        **asdict(hand.table),
        "holes": [" ".join(map(str, hand.hole_cards(i))) for i in range(len(hand.stacks))],
        "board": " ".join(map(str, hand.board)),
        "actions": [asdict(a) for a in hand.history],
        "final_stacks": hand.stacks,
    }
