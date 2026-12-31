# Poker Night on phones

Start a table, share its six-character code and approve people you recognize. The host keeps the chip ledger. Players follow balances and results without sharing their cards.

<p><img src="screenshots/lobby.png" alt="Mobile lobby with host and join buttons" width="300"> <img src="screenshots/results.png" alt="Final standings and activity after correcting a payout" width="300"></p>

## Play with cents

Choose **Dollars ($)** when starting a new table. The defaults are a $0.10 buy-in and $0.01 / $0.02 blinds. Enter amounts in dollars with up to two decimal places. In **Plan starting chips**, open **Edit chip set** and use 0.10 for a ten-cent chip. Counts are always whole numbers. The browser saves a separate chip set for dollar tables.

The table unit stays fixed. Existing tables keep their original whole chips. The API uses integer cents for every amount when `usd` is true, including buy-ins, blinds, transfers and payouts. For a linked hand review, enter amounts in cents (10 for $0.10). Analytics groups dollar and chip sessions separately.

## Plan starting chips

After creating a table, open **Plan starting chips** under the table code. Select the total number of players including yourself (2 to 9). You can plan before everyone joins. The minimum rises as seats fill.

Open **Edit chip set** and enter each color's value in table units and its count in your full case. Set unused colors to zero. **Save chip set** remembers the inventory in this browser for future games. The headcount resets on reload.

Choose **Compact** for fewer chips with a supply of small change, **Balanced** for a mix weighted toward smaller denominations or **Deep** for more physical chips. Each style favors stacks that can post either blind without change. Dollar tables aim to use at most three $1 chips and one $5 chip per player, with additional $5 chips preferred when they save several $1 chips. The case and buy-in can limit the choices. The sample whole-chip case with six players, a 200 buy-in and 1/2 blinds gives 24, 27 and 33 chips per player respectively.

**Each** is the number per player. **Total needed** is the number to take from the case for everyone. **Remaining** is the count left for change and rebuys.

For [four players with a $20 buy-in](screenshots/four-stacks.png), $0.05/$0.10 blinds and 50 each of nickels, dimes, quarters, half-dollars and dollars, each player can receive at most $10.80 in smaller chips. Use the $5 selector to enter the actual count in the case. It updates the same inventory as **Edit chip set**. Changing the number of players never changes how many chips you own.

| Available $5 chips | $1 chips per player in Balanced | Compact stack | Balanced stack | Deep stack |
| --- | --- | --- | --- | --- |
| None | 10 | 52 chips | 53 chips | 55 chips |
| 4 | 5 | 48 chips | 49 chips | 51 chips |
| 8 | 3 | 38 chips | 41 chips | 46 chips |

If you have four $5 chips and **60** half-dollars instead of 50, Balanced can use one $5 chip and three $1 chips per player.

For [six players with the sample case](screenshots/chip-plan.png), a 200 buy-in and 1/2 blinds, **Balanced** gives each person 10 white ones, 8 red fives, 5 blue tens and 4 green twenty-fives. Take 60 white, 48 red, 30 blue and 24 green chips. That leaves 138 chips in the bank.

Each color's limit is its count divided by the player count, rounded down. The planner searches for an exact buy-in within those limits, favoring a mix with extra small chips. It checks whether a player can post each blind separately and warns if change may be needed. The search has a work limit for large custom sets. The planner only describes starting stacks. It never seats players, changes the ledger or tracks physical chips after play begins.

## Run locally

Use Python 3.11, Node.js 24 and a PostgreSQL 17 database. The database role needs permission to create tables in its own schema. Run from the repository root in PowerShell. Replace the example connection string with one for an empty database you control.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,live]"
npm.cmd --prefix web ci
npm.cmd --prefix web run build
$env:POKERNIGHT_DATABASE_URL = "postgresql://USER:PASSWORD@127.0.0.1:5432/pokernight"
.\scripts\start-live.ps1
```

For macOS or Linux use `.venv/bin/python`, `npm` and the equivalent `export POKERNIGHT_DATABASE_URL=...`. Launch with `python -m uvicorn pokernight.api.main:app --host 127.0.0.1 --port 8000` from the activated environment. Numbered SQL migrations run inside a transaction at startup. The server serves the built client from `web/dist`. Rebuild after changing the client.

Open [the lobby](http://127.0.0.1:8000). Use a separate browser profile or private window for a second device on one computer. Tabs sharing cookies represent the same player.

The Windows helper also supports an existing private connection string in `data/local/database.url`. On a workstation provisioned with the local PostgreSQL binaries under `.venv/pg` and an initialized `pgdata` cluster, it can restart that cluster on loopback port 55481. Keep the data directory and credentials private. The script never initializes or resets a database.

### Connect phones

The default server listens on this computer only. To use a trusted private Wi-Fi network, stop the loopback web server and restart it with the computer's private IPv4 address. For example, if `ipconfig` shows `192.168.1.24`, run the following command.

```powershell
.\scripts\start-live.ps1 -ListenAddress 192.168.1.24
```

Open `http://192.168.1.24:8000` on the host and each phone, substituting the actual address. Start the table at that address. Browser cookies are scoped to the host, so switching between localhost and an IP creates separate identities. Devices must be able to reach each other. Guest network isolation or a firewall may prevent this.

This is a local-development setup. Plain HTTP exposes session traffic to the network. Use HTTPS for shared deployments, keep PostgreSQL private and avoid exposing this development server to the Internet. There are no accounts, payments or host recovery tools.

## Run a session

1. Choose **Start a table**. Enter the table name, host name, starting chips and blinds. The host takes the first seat.
2. Share the table address and code. Players choose **Join with code** and enter a name. Only the host sees pending requests. Approval issues the displayed buy-in. There are nine seats including the host.
3. Record actual chip movements. **Add to pot** transfers chips from one stack. Include blinds manually. Editing blind sizes only changes the displayed level. **Buy-in or rebuy** issues additional chips. **Cash out** removes chips from play without deleting a seat.
4. Use **Pay out pot** after a hand. Choose one winner or enter exact split amounts, including any side-pot allocations from the physical table. All payouts together must equal the pot. One payout increments the hand count once. Every player receiving part of that pot gets a win.
5. **Reverse last edit** appends a correction and restores the previous ledger snapshot. You can work backward through chip and blind edits up to the last seat approval. Requests and approvals cannot be undone through this control.
6. Once the pot is empty, **End session** cashes out all remaining stacks and locks the results. Net chips equal stack plus previous cash-outs minus total buy-ins. At closing, all net changes sum to zero. The lobby lists active and finished sessions for this browser. The table shows the latest 40 activity entries.

## Reliability and boundaries

A random HTTP-only, SameSite Strict device cookie is the access credential. Its digest is stored with each membership. Losing or clearing the cookie can permanently lose host access. A join code alone cannot read balances. Pending or declined devices do not receive the roster or ledger. The service limits requests to 30 join attempts per client address per calendar minute. All API calls require a custom header and the web app uses same-origin requests.

The client fetches table snapshots about every two seconds when visible and refreshes when connectivity returns. It does not queue offline edits. Repeated commands with the same key have one effect. An edit based on a stale revision fails with HTTP 409. Check the new balances before resubmitting. The ledger enforces positive integer amounts, nonnegative stacks and conservation of issued chips. One table supports up to one billion issued chips.

The live API accepts no cards, models or strategy requests. Offline equity, hand simulation and learning remain separate. There is no automatic strategic review or automatic dealing in this mode.

## Developer checks

Use a **separate test database**. API tests create and remove temporary schemas. The browser test creates sample sessions in the test database. Activate the virtual environment so Playwright starts the correct Python interpreter.

```powershell
.\.venv\Scripts\Activate.ps1
$env:POKERNIGHT_TEST_DATABASE_URL = "postgresql://USER:PASSWORD@127.0.0.1:5432/pokernight_test"
python -m pytest -q tests/test_sessions.py
python -m pokernight.api.schema
Set-Location web
npm.cmd run types
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd test
```

The generated TypeScript definitions come from FastAPI's OpenAPI schema. The Playwright test starts a temporary server on port 8144 and uses a host plus two mobile browser contexts. It checks request approval, a dropped connection, a reversal, split payout, cash-out and history. The screenshots in this guide use simulated players and test data. These tests emulate phones, without testing a physical wireless network.
