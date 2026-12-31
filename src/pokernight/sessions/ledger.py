"""Validated integer transfers at a physical table. No cards or betting advice."""

from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Chips = Annotated[int, Field(strict=True, gt=0, le=1_000_000_000)]
Name = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=32, pattern=r"^[^\x00-\x1f\x7f]+$"
    ),
]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Blinds(Strict):
    small: Chips
    big: Chips

    @model_validator(mode="after")
    def validate_blinds(self) -> Self:
        if self.small >= self.big:
            raise ValueError("Big blind must exceed small blind")
        return self


class Player(Strict):
    id: UUID
    name: Name
    stack: int = 0
    bought: int = 0
    cashed: int = 0
    wins: int = 0


class Ledger(Strict):
    blinds: Blinds
    players: list[Player]
    pot: int = 0
    hands: int = 0
    volume: int = 0
    last_edit: int | None = None

    def check(self) -> None:
        issued = sum(p.bought for p in self.players)
        held = sum(p.stack + p.cashed for p in self.players)
        if (
            issued != held + self.pot
            or self.pot < 0
            or any(min(p.stack, p.bought, p.cashed) < 0 for p in self.players)
        ):
            raise ValueError("Chip ledger does not balance")
        if issued > 1_000_000_000:
            raise ValueError("Table chip limit exceeded")


class Admission(Strict):
    kind: Literal["approve", "reject"]
    player: UUID


class Transfer(Strict):
    kind: Literal["buy", "cash", "contribute"]
    player: UUID
    amount: Chips


class Share(Strict):
    player: UUID
    amount: Chips


class Award(Strict):
    kind: Literal["award"]
    shares: list[Share] = Field(min_length=1, max_length=9)


class ChangeBlinds(Strict):
    kind: Literal["blinds"]
    blinds: Blinds


class Undo(Strict):
    kind: Literal["undo"]
    target: int = Field(strict=True, gt=0)


class Close(Strict):
    kind: Literal["close"]


class Command(Strict):
    key: UUID
    expected: int = Field(strict=True, ge=0)
    operation: Annotated[
        Admission | Transfer | Award | ChangeBlinds | Undo | Close, Field(discriminator="kind")
    ]


def display_amount(value: int, usd: bool) -> str:
    return f"${value // 100:,}.{value % 100:02d}" if usd else f"{value:,}"


def apply(
    current: Ledger,
    operation: Transfer | Award | ChangeBlinds | Close,
    revision: int,
    *,
    usd: bool = False,
) -> tuple[Ledger, str]:
    """Create a new ledger. The store handles membership, revisions and correction records."""
    state = current.model_copy(deep=True)
    seats = {player.id: player for player in state.players}
    state.last_edit = revision
    if isinstance(operation, Transfer):
        if operation.player not in seats:
            raise ValueError("Unknown seat")
        player = seats[operation.player]
        amount = operation.amount
        if operation.kind == "buy":
            label = "rebought" if player.bought else "bought in for"
            player.bought += amount
            player.stack += amount
        else:
            if amount > player.stack:
                raise ValueError("Amount exceeds this stack")
            player.stack -= amount
            if operation.kind == "cash":
                label = "cashed out"
                player.cashed += amount
            else:
                label = "added to the pot"
                state.pot += amount
        summary = f"{player.name} {label} {display_amount(amount, usd)}"
    elif isinstance(operation, Award):
        if sum(s.amount for s in operation.shares) != state.pot:
            raise ValueError("Payouts must add up to the current pot")
        winners = {share.player for share in operation.shares}
        if not winners <= seats.keys() or len(winners) != len(operation.shares):
            raise ValueError("Each payout needs a different seated player")
        payouts = []
        for share in operation.shares:
            player = seats[share.player]
            player.stack += share.amount
            player.wins += 1
            payouts.append(f"{player.name} +{display_amount(share.amount, usd)}")
        state.hands += 1
        state.volume += state.pot
        state.pot = 0
        summary = f"Hand {state.hands} · " + ", ".join(payouts)
    elif isinstance(operation, ChangeBlinds):
        state.blinds = operation.blinds
        small = display_amount(state.blinds.small, usd)
        big = display_amount(state.blinds.big, usd)
        summary = f"Blinds set to {small} / {big}"
    elif isinstance(operation, Close):
        if state.pot:
            raise ValueError("Award the remaining pot before closing")
        for player in state.players:
            player.cashed += player.stack
            player.stack = 0
        state.last_edit = None
        summary = "Session closed · all stacks cashed out"
    else:
        raise ValueError("Unsupported operation")
    state.check()
    return state, summary
