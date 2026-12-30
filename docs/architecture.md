# Proposed architecture

Use a modular monolith with one Python rules package and an independently built mobile-first React client. Start with a local library. Add network and database boundaries when there is shared state to manage. Keep training and expensive simulations outside the API process.

```mermaid
flowchart TB
    UI[React + TypeScript] -->|HTTP snapshots and commands| API[FastAPI]
    API --> Live[Session management]
    Live --> DB[(PostgreSQL)]
    API --> Review[Completed-hand review]
    Review -->|authorized completed records| DB
    Review --> Jobs[Offline analysis worker]
    Jobs --> Equity[Equity]
    Jobs --> Policy[Frozen policies]
    Lab[Experiment runner] --> Training[Agents + PyTorch training]
    Training --> Sim[Simulation environment]
    Sim --> Engine[Python engine]
    Equity --> Engine
    Jobs --> Engine
    Training -->|versioned artifacts| Policy
```

## Boundaries and ownership

| Proposed location | Responsibility | Constraint |
| --- | --- | --- |
| `src/pokernight/engine/` | Cards, scoring, legal actions, transitions, pots, settlement | Python standard library only. No I/O or implicit shared RNG. |
| `src/pokernight/equity/` | Enumerators, sampling and uncertainty | Accept explicit visible cards and assumptions. Reuse ranking. |
| `src/pokernight/training/` | Environments, observations, policies, CFR and RL | A policy receives only its observation and legal moves. |
| `experiments/` | Configurations, benchmark runners, reports | Version inputs and compact summaries. Keep large checkpoints outside Git. |
| `src/pokernight/sessions/` | Membership, chip ledger, blinds, statistics | No imports from training, equity or review. Physical cards stay at the table. |
| `src/pokernight/review/` | Completed hand validation, replay, analysis jobs | Require a finished record. Never fill missing cards from a simulator seed. |
| `src/pokernight/api/` | FastAPI routes, authentication, persistence adapters | Authorize every command and broadcast only permitted fields. |
| `web/` | React, TypeScript, accessible charts, touch controls | Generate client types from OpenAPI. The server owns shared state. |

## Hand contract

Model a single hand as immutable state plus validated actions. Seats are clockwise indices. A starting configuration contains stacks, button and blinds. Store the initial deck in deal order for exact local replay, including burns. The ordered actions identify the acting seat and any wager target. A terminal state records payouts and final stacks. Version the rules and replay format before persisting histories.

The authoritative simulator sees every card. Its seat view exposes only the player's cards, board, public history, position, stacks, contributions and available actions. Never send a full simulation state, deck seed or another seat's private cards to an agent. When replaying decisions, construct each view at the corresponding prefix of the action history. Test for leakage by varying hidden cards.

## Live session consistency

The in-person table is a chip ledger. A host records outcomes without entering private cards. PostgreSQL stores `sessions`, `memberships` and append-only `ledger_events`. Each session contains a bounded snapshot of up to nine seats. Award events represent completed hands. Integer transfers move chips among seats, the pot and cash-out totals. Corrections reference original events. Chips in play plus chips cashed out must equal chips issued. Keep any monetary denomination separate.

For each host command, check membership, lock the session row, validate the host role, check an idempotency key and expected revision, then write the event and advance the revision in one transaction. The client polls for fresh role-specific snapshots every two seconds while visible. On reconnect, a full snapshot replaces the stale state. This keeps recovery independent of an in-memory connection registry. A rate-limited join code grants a pending request only. See the [live session guide](live.md) for limits and deployment assumptions.

## Strategy boundary

Use separate routes and response schemas for live management and review. Live endpoints accept administrative events only. Review of a session hand requires a server-verified terminal status and access rights. Manual imports must describe a completed hand. Reject incomplete histories and avoid arbitrary live advice endpoints. Analysis jobs use immutable snapshots and save input assumptions, model version and results. A live client has no subscription to job output. A simulator can calculate equity and run policies during synthetic play.

## Reproducibility and testing

Record commit, rules version, dependency lock, configuration, hardware, data split, independent deck/agent/training seeds and checkpoint digest for each experiment. Keep evaluation seeds out of training and tuning. Save per-deal returns and group identifiers to reproduce paired statistics. Document nondeterministic operations and measure throughput before optimizing evaluation.

Test pure rules and generated legal traces first. Add statistical reference cases, API contracts, database concurrency and browser tests as the relevant modules arrive. Run expensive exhaustive checks separately. Examples and reports should specify the exact command to regenerate them.
