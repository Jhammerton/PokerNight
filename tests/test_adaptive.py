from pokernight.engine import FULL_DECK, Action, Move, Table, parse_cards, start_hand
from pokernight.training.adaptive import PLANS, Profile, choose, features, weights


def test_profile_counts_one_public_response_per_hand():
    profile = Profile()
    assert profile.update((Action(1, Move.FOLD),), 0) == profile
    history = (
        Action(1, Move.CALL),
        Action(0, Move.RAISE_TO, 8),
        Action(1, Move.RAISE_TO, 40),
        Action(0, Move.FOLD),
    )
    updated = profile.update(history, 0)
    assert updated == Profile(1, 0, 1, 0)
    assert profile == Profile()
    assert updated.update((Action(0, Move.FOLD),), 0) == Profile(2, 1, 1, 0)


def test_selector_uses_only_own_cards_position_and_prior_profile():
    top = parse_cards("5h As 4s Ad")
    deck = top + tuple(c for c in FULL_DECK if c not in top)
    alternate = list(deck)
    alternate[0], alternate[2], alternate[5], alternate[6] = deck[5], deck[6], deck[0], deck[2]
    a, b = (start_hand(Table((40, 40)), deck=order).observe(0) for order in (deck, alternate))
    profile = Profile(30, 1, 28, 27)
    assert features(a, profile) == features(b, profile)
    assert features(a, profile) != features(a, Profile())
    assert features(a, profile, False) == features(a, Profile(), False)
    assert set(weights()) == set(PLANS)
    assert choose(a, profile, weights()) == choose(b, profile, weights())


def test_exported_model_responds_to_both_cards_and_public_history():
    def plan(cards, profile):
        high, low = cards.split()
        top = parse_cards(f"4h {high} 5s {low}")
        deck = top + tuple(c for c in FULL_DECK if c not in top)
        view = start_hand(Table((40, 40)), deck=deck).observe(0)
        return choose(view, profile, weights())

    assert plan("As Ad", Profile()) != plan("7s 2d", Profile())
    assert plan("Kh Qh", Profile(40)) != plan("Kh Qh", Profile(40, 0, 40, 40))
