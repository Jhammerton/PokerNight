"""Reference agents see a single seat's observation and a private random stream."""

from collections.abc import Callable
from random import Random

from pokernight.engine import Action, Category, LegalActions, Move, Observation, Street, evaluate

Policy = Callable[[Observation, Random], Action]


def _turn(view: Observation) -> LegalActions:
    if view.legal is None or view.seat != view.legal.seat:
        raise ValueError("Expected the acting player's observation")
    return view.legal


def random_legal(view: Observation, rng: Random) -> Action:
    """Uniform over move types, then uniform over legal integer raise targets."""
    legal = _turn(view)
    move = rng.choice(legal.moves)
    if move is Move.RAISE_TO:
        assert legal.min_raise_to is not None and legal.max_raise_to is not None
        return Action(view.seat, move, rng.randint(legal.min_raise_to, legal.max_raise_to))
    return Action(view.seat, move)


def check_call(view: Observation, rng: Random) -> Action:
    legal = _turn(view)
    return Action(view.seat, Move.CALL if legal.call_amount else Move.CHECK)


def _raise(legal: LegalActions, target: int) -> Action:
    assert legal.min_raise_to is not None and legal.max_raise_to is not None
    target = min(max(target, legal.min_raise_to), legal.max_raise_to)
    return Action(legal.seat, Move.RAISE_TO, target)


def rule_based(view: Observation, rng: Random) -> Action:
    """A fixed, intentionally simple benchmark with no draws or range inference."""
    legal = _turn(view)
    cost = legal.call_amount
    if view.street is Street.PREFLOP:
        bb = view.table.big_blind
        a, b = view.hole_cards
        high, low = max(a.rank, b.rank), min(a.rank, b.rank)
        pair = high == low
        suited = a.suit == b.suit
        premium = (pair and low >= 10) or (high == 14 and (low == 13 or (suited and low == 12)))
        playable = pair or low >= 10 or (suited and high - low == 1)
        if premium and max(view.bets) <= bb and Move.RAISE_TO in legal.moves:
            return _raise(legal, 3 * bb)
        continue_hand = premium or (playable and max(view.bets) <= 3 * bb)
    else:
        pot = sum(view.committed)
        rank = evaluate(view.hole_cards + view.board)
        plays_board = view.street is Street.RIVER and rank == evaluate(view.board)
        strong = rank.category >= Category.TWO_PAIR and not plays_board
        if strong and not cost and Move.RAISE_TO in legal.moves:
            return _raise(legal, pot // 2)
        continue_hand = strong or (rank.category >= Category.ONE_PAIR and 2 * cost <= pot)

    if cost and not continue_hand:
        return Action(view.seat, Move.FOLD)
    return check_call(view, rng)


BASELINES: dict[str, Policy] = {
    "random": random_legal,
    "check_call": check_call,
    "rule_based": rule_based,
}
