# PokerNight development roadmap

PokerNight has three modes. Training runs simulated games, Poker Night manages an in-person table, and Hand Analysis reviews finished hands. The first release unit is one fully testable hand. A hand is small enough to replay exactly and exercises the rules that every later experiment depends on.

## 1. Establish a rules engine (complete)

Build a standalone Python package for 2–9 player no-limit Texas Hold'em. Start with valid cards and best-five ranking, then add dealing, betting and settlement. Use integer chips, an explicit button, configurable blinds and a reproducible deal. Document house rules.

**Exit criteria**

- Reproduce a hand from the starting configuration, ordered deck and action log.
- Reject illegal moves without mutating the hand. Cover heads-up order, short blinds, incomplete raises, folds, all-ins, side pots, ties and odd chips.
- Test chip and card invariants over generated hands. Verify the five-card evaluator against all 2,598,960 combinations separately from the fast test suite.
- Provide a runnable example and continuous integration. Keep runtime dependencies empty.

## 2. Measure equity and build baselines (complete)

[Methods and commands](experiments.md) · [Reference results](../experiments/reference/README.md)

Build an offline equity calculator for a known hero hand, known board and either known opponents or uniformly sampled legal holdings. Define equity as expected fractional pot share, counting a three-way tie as one third. Sample without replacement. Add weighted ranges later with explicit blocker handling.

- Compute exact small cases by enumeration. Compare Monte Carlo estimates to exact river and turn fixtures. Track sample count, seed, runtime and uncertainty. Test empirical coverage over independent seeds and record absolute error against sample size.
- Implement random-legal, check/call and documented rule-based players using the same seat observations. Define how bet sizes are sampled.
- Play duplicate deals with seats rotated, reset stacks per hand and report net big blinds per 100 hands (bb/100), paired differences and confidence intervals resampled by deal group. Retain machine-readable results and raw hand logs.

**Exit criteria** A documented command reproduces a baseline report. Include an accuracy versus runtime plot and tests proving hidden cards cannot affect an agent's observation at a fixed public history.

## 3. Train and evaluate policies (complete)

[Methods and failure analysis](learning.md) · [Self-play results](../experiments/selfplay/README.md)

First solve a small imperfect-information game such as Kuhn poker with counterfactual regret minimization (CFR). Compare its average strategy to a known game value and calculate exploitability in that small game. Then create a heads-up Hold'em environment with discrete legal bet sizes, masked actions and terminal chip-delta rewards. Train a PyTorch policy with self-play against a pool of frozen opponents. Start on CPU.

**Exit criteria** Compare checkpoints with every baseline and held-out opponents on disjoint deal seeds. Publish learning curves, uncertainty across training seeds, compute cost, a bet-size ablation and a failure analysis. Distinguish empirical win rates from equilibrium guarantees. Record negative results.

## 4. Deliver Poker Night on phones (complete)

[Setup, controls and verification](live.md)

Build the first FastAPI, PostgreSQL and React vertical slice. A host opens a table, shares a short join code or QR link and approves seats. Record buy-ins, rebuys, stacks, blind changes, pots, payouts and cash-outs. Derive session statistics and historical results from reconciled events. Use a mobile layout with large controls, visible connection status and clear pending actions.

**Exit criteria** Two phones can join, reconnect and finish a session. Retried writes have one effect, concurrent edits conflict safely, unauthorized users cannot change stacks, and totals reconcile after a correction. Exercise migrations and API tests against PostgreSQL. Verify that live endpoints expose no strategic assistance.

## 5. Deliver completed-hand analysis (complete)

Support manual entry and import of completed simulated hands. Validate card uniqueness and action order, flag missing information and step through a street at a time. Let the user compare equity, pot odds and model action distributions with visible assumptions. Separate estimated action values from the realized result. Render confidence intervals and accessible tabular equivalents on mobile.

**Exit criteria** Replay a saved fixture and match engine results. Changing the river cannot change a flop estimate with the same inputs and seed. Live sessions cannot submit hands to review before closure of the relevant hand. Unknown cards remain unknown.

## 6. Explore photo import (v0.6.0 prototype)

The [browser prototype and synthetic benchmark](vision.md) are available. Validation on physical decks remains open.

Use consented or synthetic photographs for offline, completed-hand entry. Split data by physical deck and capture session. Measure per-card precision/recall, exact full-hand accuracy and calibration under glare and occlusion. Require user confirmation, flag duplicates and provide manual fallback. Avoid retaining raw photos by default.

## 7. Play against AI (v0.7.0)

The browser practice table uses the heads-up simulator, four selectable opponents and the completed-hand review library. PostgreSQL stores the current deal and cumulative results per device and opponent. The API tests cover isolation, stale actions and settlement. The browser test covers reconnecting on the flop, moving all-in, saving the review and returning to the next deal. See the [worked example](../README.md#play-against-ai).

## 8. Model opponents in heads-up practice (v0.8.0)

The [adaptive strategy study](adaptive.md) evaluates a contextual bandit against the original self-play network and an ablation without opponent history. The practice table keeps a separate public-action profile for Adaptive AI. Generalization to human opponents and longer sessions is open.

## 9. Track performance across games (v0.9.0)

[Player analytics](analytics.md) provides rolling practice results, position and preflop statistics, lifetime totals by opponent and a separate history of closed poker nights. Migration 005 stores one result per completed practice hand. API and mobile tests cover privacy, corrected payouts, filtering and chart navigation.

## 10. Neural card recognition (v0.10.0)

The camera workflow now runs a compact PyTorch-trained classifier in the browser. [Vision experiments](vision.md) compare the original templates with neural recognition on synthetic scenes and a public collection of physical card photographs. Evaluation on independent phone captures and other deck designs remains open.

## 11. Prepare and test deployment (v0.11.0)

Build one container for the React client and FastAPI service, verify a clean PostgreSQL migration, and exercise the packaged models, static assets and readiness endpoint in CI. The [deployment guide](deployment.md) covers the optional Render configuration and the checks that require a running host.

## 12. Portfolio release (v1.0.0)

The lobby connects the live table manager to practice, completed-hand review and analytics. Open **Research** to compare policy returns, Monte Carlo error and card recognition with the published experiments. Browser tests cover the mobile layout and navigation back to the lobby. Public deployment remains optional.

## Delivery sequence

Milestones 2 and 3 form the research track. Session management can start after milestone 1, independently of training. Review depends on the replay and equity interfaces, and can ship before a learned policy is ready. For each milestone publish the scope, reproducible commands, tests, limitations and one worked example in the repository.
