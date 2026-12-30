# Rules and replay contract

PokerNight currently simulates a **single hand** of no-limit Texas Hold'em in integer chips. The caller seats 2–9 players with positive stacks and specifies a button and two blinds. Defaults are seat 0 and blinds of 1 and 2. A later session or experiment runner owns button rotation and rebuys.

## Dealing

- Seats are numbered clockwise starting at zero. Deal two rounds beginning left of the button. With two players the button posts the small blind, acts first preflop and acts last after the flop.
- Post at most the available stack. With multiple players still able to bet, a short big blind leaves the nominal big blind as the preflop price. A lone stack need only match actual chips.
- The first element of the deck is dealt first. Burn once before each of the flop, turn and river. Fold wins leave the remaining board undealt. All-ins run out automatically once no decisions remain.

## Betting

`hand.legal` describes the current actor's choices. `call_amount` is the extra chips required, capped by the stack. A free action permits checking. Folding is available only facing a wager. Use `Move.RAISE_TO` for opening bets as well as raises. Its target is the **total for that street**, including any blind already posted.

For example, facing a raise from 2 to 10, the last full increment is 8. The usual next minimum is 18. A player with only 13 total may go all-in for 13. An unacted player can now raise to 21. If the action comes back to the player who bet 10 facing just 3 extra chips, that player can only call or fold. Multiple short raises can reopen action once the total increase facing that player reaches 8.

The minimum opening bet is the big blind, except for a shorter all-in. The engine disallows raising into a side pot with no opponent able to respond. All-in calls use `Move.CALL`. An all-in bet or raise uses `Move.RAISE_TO` with the maximum legal target.

## Payouts

A unique highest contributor gets the unmatched excess back. Remaining commitments form a main pot and any side pots at changes of eligibility. Folded chips count toward the amounts. A folded player cannot win. Each pot is split independently among its best eligible hands, with remaining single chips going clockwise from left of the button.

At showdown, evaluate all five-card subsets. Compare category and then relevant ranks in descending significance. An ace can be low in A–2–3–4–5. Suits never break ties. A player can use zero, one or two hole cards.

Before settlement, stacks plus commitments equal starting chips. After settlement, `hand.stacks` includes both winnings and refunds. `hand.committed` remains as the cumulative record of chips paid in. Adding it again would double count.

## Replays and information boundaries

`replay(table, hand.deck, hand.history[:n])` reconstructs the state after n actions, including automatic transitions. Save the actual deck order for portable experiments. A seed is convenient within a pinned runtime. The shuffle is for local simulation.

Pass only `hand.observe(seat)` to a policy. The full state includes the deck and private cards. The simulator's replay function requires a complete deal and is unsuitable for importing real histories with unknown cards. A future review adapter will handle incomplete information explicitly.

## Scope

One board, no antes, straddles, rake, timeouts, live dealer disputes or tournament administration. These are simulator house rules. The [Poker TDA rules](https://www.pokertda.com/view-poker-tda-rules/) informed the heads-up order, odd chips and reopening conventions (rules 36C, 21 and 49).
