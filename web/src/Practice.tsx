import { useState, useEffect } from "react";
import { Layers, ArrowRight } from "lucide-react";
import { Cards } from "./Replay";
import { request, delta } from "./api";
import type { components } from "./schema";
import "./practice.css";

type Models = components["schemas"];
type Command = Models["PracticeCommand"];
type Opponent = Command["opponent"];
export const opponents = {
  adaptive: "Adaptive AI",
  self_play: "Self-play AI",
  rule_based: "Rule-based",
  check_call: "Check / call",
  random: "Random",
};
const descriptions = {
  adaptive:
    "Chooses a strategy using its cards and your first action in past hands.",
  self_play: "A neural policy trained against earlier versions of itself.",
  rule_based: "Uses starting hands, made hands and the price to call.",
  check_call: "Checks when possible and calls every bet.",
  random: "Picks a legal move at random.",
};

export function Practice() {
  const [opponent, setOpponent] = useState<Opponent>(() => {
    const last = sessionStorage.getItem("practiceOpponent");
    return last && Object.hasOwn(opponents, last)
      ? (last as Opponent)
      : "adaptive";
  });
  const [hand, setHand] = useState<Models["PracticeState"]>();
  const [target, setTarget] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function send(command: Command["command"], bot = opponent) {
    setBusy(true);
    setError("");
    try {
      const next = await request<Models["PracticeState"]>("practice", {
        opponent: bot,
        command,
        revision: hand?.revision,
        target: command === "raise_to" ? target : null,
      });
      setHand(next);
      setTarget(next.minimum ?? 0);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Connection lost.");
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    void send("open");
  }, []);
  async function review() {
    if (!hand?.record) return;
    setBusy(true);
    setError("");
    try {
      const saved = await request<Models["Review"]>("reviews", {
        record: hand.record,
      });
      if (location.hash === "#practice")
        location.hash = "review/hand/" + saved.id;
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save review.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="practice">
      <div className="practiceHead">
        <h1>Heads-up practice</h1>
        <select
          aria-label="Opponent"
          disabled={busy}
          value={opponent}
          onChange={(e) => {
            const bot = e.target.value as Opponent;
            sessionStorage.setItem("practiceOpponent", bot);
            setOpponent(bot);
            setHand(undefined);
            void send("open", bot);
          }}
        >
          {Object.entries(opponents).map(([value, name]) => (
            <option key={value} value={value}>
              {name}
            </option>
          ))}
        </select>
      </div>
      {error && (
        <div role="alert">
          {error}{" "}
          <button disabled={busy} onClick={() => send("open")}>
            Resume hand
          </button>
        </div>
      )}
      {!hand && busy && <p role="status">Dealing…</p>}
      {hand && (
        <>
          <div className="practiceGrid">
            <div className="felt">
              <div className="seatName">
                {hand.button === 1 && <i aria-label="Dealer">D</i>}
                {opponents[opponent]} · {hand.stacks[1]}
              </div>
              <div className="opponentCards">
                <Cards
                  cards={hand.record?.holes[1]?.split(" ") ?? []}
                  count={2}
                />
              </div>
              <div className="potLine">
                <Layers size={17} />
                {hand.street} · Pot {hand.pot}
              </div>
              <Cards cards={hand.board} count={5} />
              <div className="actionNote" role="status">
                {hand.result ?? hand.events.at(-1) ?? "Blinds posted · 1 / 2"}
              </div>
              <Cards cards={hand.cards} count={2} />
              <div className="seatName">
                {hand.button === 0 && <i aria-label="Dealer">D</i>}You ·{" "}
                {hand.stacks[0]}
              </div>
            </div>
            <div className="panel practiceSide">
              {hand.record ? (
                <>
                  <h2>Hand complete</h2>
                  <button
                    className="primary"
                    disabled={busy}
                    onClick={() => send("next")}
                  >
                    Next hand <ArrowRight />
                  </button>
                  <button
                    className="secondary"
                    disabled={busy}
                    onClick={review}
                  >
                    Save & review decisions
                  </button>
                  {busy && <small role="status">Processing…</small>}
                </>
              ) : (
                <>
                  <div className="row">
                    <h2>Your turn</h2>
                    <small>
                      You bet {hand.bets[0]} / Bot {hand.bets[1]}
                    </small>
                  </div>
                  <div className="moveButtons">
                    {Boolean(hand.cost) && (
                      <button
                        className="secondary"
                        disabled={busy}
                        onClick={() => send("fold")}
                      >
                        Fold
                      </button>
                    )}
                    <button
                      className="primary"
                      disabled={busy}
                      onClick={() => send(hand.cost ? "call" : "check")}
                    >
                      {hand.cost ? "Call " + hand.cost : "Check"}
                    </button>
                  </div>
                  {hand.minimum !== null && hand.maximum !== null && (
                    <>
                      <input
                        type="range"
                        aria-label={hand.bets[1] ? "Raise to" : "Bet amount"}
                        min={hand.minimum}
                        max={hand.maximum}
                        value={target}
                        disabled={busy}
                        onChange={(e) => setTarget(Number(e.target.value))}
                      />
                      <div className="moveButtons">
                        <button
                          className="gold"
                          disabled={busy}
                          onClick={() => send("raise_to")}
                        >
                          {hand.bets[1] ? "Raise to " : "Bet "}
                          {target}
                        </button>
                        <button
                          className="secondary"
                          disabled={busy}
                          onClick={() => setTarget(hand.maximum!)}
                        >
                          Max
                        </button>
                      </div>
                    </>
                  )}
                </>
              )}
              <div className="practiceStats">
                <small>
                  Hands<b>{hand.hands}</b>
                </small>
                <small>
                  Wins<b>{hand.wins}</b>
                </small>
                <small>
                  Net chips<b>{delta(hand.net)}</b>
                </small>
              </div>
              {hand.profile && (
                <small>
                  First actions tracked: {hand.profile.observed} · Folds:{" "}
                  {hand.profile.folds} · Raises: {hand.profile.raises}
                </small>
              )}
              <small>
                {descriptions[opponent]} Each deal starts with 40 chips and 1 /
                2 blinds.
              </small>
            </div>
          </div>
          <a className="invite" href="#analytics">
            View analytics <ArrowRight />
          </a>
          <details className="panel">
            <summary>Action history · {hand.events.length}</summary>
            <p>
              You posted {hand.button === 0 ? 1 : 2} · Bot posted{" "}
              {hand.button === 0 ? 2 : 1}
            </p>
            {hand.events.map((event, i) => (
              <p key={i}>{event}</p>
            ))}
          </details>
        </>
      )}
    </section>
  );
}
