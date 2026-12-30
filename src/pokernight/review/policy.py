"""Small, read-only inference adapter for PokerNight's v0.3.0 CPU policy."""

import json
from functools import cache
from importlib.resources import files
from math import exp, tanh

from pokernight.engine import Action, Observation
from pokernight.training.heads_up import FEATURES, SLOTS, decision


@cache
def _layers():
    model = json.loads(files(__package__).joinpath("full-101.json").read_text(encoding="utf8"))
    if tuple(model["features"]) != FEATURES or tuple(model["slots"]) != SLOTS:
        raise ValueError("Policy export and observation schema disagree")
    return model["layers"]


def probabilities(view: Observation) -> list[tuple[Action, float]]:
    """Evaluate the masked 22 → 48 → 32 → 5 network without requiring Torch on the server."""
    state = decision(view)
    values = state.features
    layers = _layers()
    for i, layer in enumerate(layers):
        linear = tuple(
            bias + sum(x * w for x, w in zip(values, weights, strict=True))
            for weights, bias in zip(layer["weights"], layer["bias"], strict=True)
        )
        values = linear if i == len(layers) - 1 else tuple(map(tanh, linear))
    legal = [
        (action, z) for action, z in zip(state.choices, values, strict=True) if action is not None
    ]
    maximum = max(z for _, z in legal)
    denom = sum(exp(z - maximum) for _, z in legal)
    return [(action, exp(z - maximum) / denom) for action, z in legal]
