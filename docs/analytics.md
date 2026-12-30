# Player analytics

Open **Player analytics** from the lobby. The dashboard uses the same browser identity as practice and the session ledger. A fresh browser profile starts with its own history.

## Practice

The opponent filter applies before taking the most recent 20, 100 or 500 completed hands. The curve starts at zero for each selection. Drag the slider or use the arrow keys to read the running total and the individual change. The lifetime table always covers all opponents, including pre-v0.9.0 totals. Earlier versions retained only aggregate results and the latest deal per opponent, so detailed history starts when migration 005 runs.

| Metric | Calculation |
| --- | --- |
| Net chips | Sum of final stacks minus starting stacks |
| BB / 100 | Net chips divided by two chips per big blind, scaled to 100 hands |
| Win rate | Percentage of hands with positive net chips |
| VPIP | Percentage of hands with a voluntary preflop call or raise |
| Preflop raise | Percentage of hands with at least one preflop raise |
| Showdown | Percentage of hands settled without a fold |
| Chip SD | Sample standard deviation of net chips per hand, available after two hands |

All dealt hands that finish count in the rate denominators, including walks and ties. Mandatory blinds and checks contribute zero to VPIP. Heads-up, the dealer posts the small blind. The position table uses the same window as the chart.

For example, fold on the button for −1 chip, then win a checked-down four-chip pot from the big blind for +2. The running totals are −1 and +1. Win rate is 50%, VPIP is 0%, and the rate is +25 BB / 100. Two hands give a very noisy estimate.

The practice transaction writes one summary for each completed hand, keyed by device, opponent and hand number. Reopening a hand or saving its review adds no new result. The summary stores time, position, chip change and three betting flags. The history endpoint reads totals and summaries in one PostgreSQL snapshot.

## Poker nights

Only closed tables where the device was a host or approved player appear. Net chips equal total cash-outs minus buy-ins and rebuys. The closing ledger includes corrections, earlier partial cash-outs and the final payout. Each player receiving part of a split pot gets a win. Open a row to see the final standings. The graph uses chip counts across sessions even when blind sizes differ.
