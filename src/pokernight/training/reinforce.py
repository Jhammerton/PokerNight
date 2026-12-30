"""CPU policy gradients for simulated heads-up games. Requires the optional torch extra."""

from collections import deque
from collections.abc import Iterator
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from random import Random

import torch
from torch import nn

from pokernight.engine import Action, Observation, Table, shuffled_deck

from .heads_up import FEATURES, SLOTS, Decision, decision, reward
from .simulation import play

TABLE = Table((40, 40))
BATCH = 64
SNAPSHOT_EVERY = 16
POOL_SIZE = 4


class PolicyNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.network = nn.Sequential(
            nn.Linear(len(FEATURES), 48),
            nn.Tanh(),
            nn.Linear(48, 32),
            nn.Tanh(),
            nn.Linear(32, len(SLOTS)),
        )

    def forward(self, features: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        return self.network(features).masked_fill(~mask, -torch.inf)


@dataclass(frozen=True)
class Player:
    model: PolicyNet
    shove_only: bool
    trace: list[tuple[Decision, int]] | None = None

    @torch.no_grad()
    def __call__(self, view: Observation, rng: Random) -> Action:
        state = decision(view, shove_only=self.shove_only)
        logits = self.model(torch.tensor(state.features), torch.tensor(state.mask))
        probabilities = logits.softmax(dim=-1).tolist()
        slot = rng.choices(range(len(SLOTS)), weights=probabilities)[0]
        if self.trace is not None:
            self.trace.append((state, slot))
        action = state.choices[slot]
        assert action is not None
        return action


def freeze(model: PolicyNet) -> PolicyNet:
    return deepcopy(model).eval().requires_grad_(False)


def load_player(path: Path) -> Player:
    """Restore a CPU policy from a locally generated experiment snapshot."""
    data = torch.load(path, map_location="cpu", weights_only=True)
    with torch.random.fork_rng(devices=[]):
        model = PolicyNet()
    model.load_state_dict(data["state"])
    return Player(model.eval().requires_grad_(False), data["shove_only"])


def _update(model, optimizer, batch):
    states, slots, returns = zip(*batch, strict=True)
    features = torch.tensor([state.features for state in states])
    masks = torch.tensor([state.mask for state in states])
    logits = model(features, masks)
    policy = torch.distributions.Categorical(logits=logits)
    # Sum the log probabilities of the learner's choices within each hand.
    objective = policy.log_prob(torch.tensor(slots)) * torch.tensor(returns)
    loss = -(objective + 0.005 * policy.entropy()).sum() / BATCH
    optimizer.zero_grad()
    loss.backward()
    nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0, error_if_nonfinite=True)
    optimizer.step()


def self_play(
    seed: int, shove_only: bool, checkpoints: tuple[int, ...]
) -> Iterator[tuple[int, PolicyNet]]:
    """Yield independent, frozen snapshots at the requested hand counts."""
    if (
        not checkpoints
        or tuple(sorted(set(checkpoints))) != checkpoints
        or any(h < 0 or h % BATCH for h in checkpoints)
    ):
        raise ValueError("Checkpoints must be increasing nonnegative multiples of the batch size")
    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(seed)
        model = PolicyNet()
    optimizer = torch.optim.Adam(model.parameters(), lr=0.003)
    pool = deque([freeze(model)], maxlen=POOL_SIZE)
    opponents = Random(f"pool/{seed}")
    actions = Random(f"actions/{seed}")
    if 0 in checkpoints:
        yield 0, freeze(model)
    for step in range(1, checkpoints[-1] // BATCH + 1):
        batch = []
        for index in range((step - 1) * BATCH, step * BATCH):
            seat = index % 2
            trace = []
            learner = Player(model, shove_only, trace)
            rival = Player(opponents.choice(pool), shove_only)
            players = (learner, rival) if seat == 0 else (rival, learner)
            deck = shuffled_deck((seed << 32) + index)
            hand = play(TABLE, deck, players, [actions.getrandbits(64) for _ in players])
            score = reward(hand, seat) / TABLE.stacks[seat]
            batch.extend((state, slot, score) for state, slot in trace)
        _update(model, optimizer, batch)
        if step % SNAPSHOT_EVERY == 0:
            pool.append(freeze(model))
        if step * BATCH in checkpoints:
            yield step * BATCH, freeze(model)
