import { useState } from "react";
import { ArrowLeft, ArrowRight, Check, Download, Trash2 } from "lucide-react";
import type { components } from "./schema";
import { fmt, delta } from "./api";

type Models = components["schemas"];
type Review = Models["Review"];
type Metrics = Models["Metrics"];
const pct = (v: number) => (100 * v).toFixed(1) + "%";
const streets = ["Preflop", "Flop", "Turn", "River", "Result"];
const suits: Record<string, string> = { c: "♣", d: "♦", h: "♥", s: "♠" };

export function Cards({ cards, count }: { cards: string[]; count: number }) {
  return (
    <div className="playingCards">
      {Array.from({ length: count }, (_, i) => {
        const card = cards[i];
        const suit = card?.[1];
        return card ? (
          <span
            key={i}
            className={"playing " + ("hd".includes(suit) ? "red" : "")}
            aria-label={card}
          >
            {card[0] === "T" ? "10" : card[0]}
            <i>{suits[suit]}</i>
          </span>
        ) : (
          <span key={i} className="backCard" aria-label="Unknown card" />
        );
      })}
    </div>
  );
}

function Insight({ metrics: m, move }: { metrics: Metrics; move: string }) {
  const eq = m.equity;
  const [low, high] = eq.interval95;
  const explanation =
    m.threshold === null
      ? null
      : low > m.threshold
        ? "above"
        : high < m.threshold
          ? "below"
          : "overlapping";
  return (
    <>
      <div className="panel insights">
        <div className="row">
          <h2>Decision equity</h2>
          <small>{eq.seed === null ? "Exact" : "Monte Carlo"}</small>
        </div>
        <div className="measure">
          <div>
            <small>Pot share</small>
            <b>{pct(eq.equity)}</b>
          </div>
          <div>
            <small>To call</small>
            <b>{fmt(m.call)}</b>
          </div>
          <div>
            <small>Break-even</small>
            <b>{m.threshold === null ? "—" : pct(m.threshold)}</b>
          </div>
        </div>
        <div className="range" aria-hidden="true">
          <div
            className="band"
            style={{ left: pct(low), width: pct(high - low) }}
          />
          <i style={{ left: pct(eq.equity) }} />
          {m.threshold !== null && (
            <i className="marker" style={{ left: pct(m.threshold) }} />
          )}
        </div>
        <div className="row">
          <small>0%</small>
          <small>50%</small>
          <small>100%</small>
        </div>
        <div className="interpretation">
          <strong>
            {m.checkdown_ev === null
              ? "Unequal commitments"
              : (m.call ? "Call" : "Check") + " value if betting stops"}
          </strong>
          {m.checkdown_ev !== null && (
            <b>
              {m.checkdown_ev > 0 ? "+" : ""}
              {m.checkdown_ev.toFixed(2)} chips
            </b>
          )}
          <p>
            {m.checkdown_ev === null
              ? "One equity estimate cannot reliably price this pot with multiple eligibility levels."
              : m.call
                ? `The ${eq.seed === null ? "exact share" : "estimated range"} is ${explanation} the break-even price. Folding has zero additional chip cost.`
                : "Checking costs nothing. This value assumes no further bets."}
          </p>
        </div>
        <p className="note">
          Against {m.opponents} uniformly random{" "}
          {m.opponents === 1 ? "opponent" : "opponents"}. No future bets, folds
          or reads. The actual result is shown separately.
        </p>
        <table className="values">
          <caption>Equity calculation</caption>
          <tbody>
            <tr>
              <th scope="row">
                {eq.seed === null ? "Exact deals" : "Samples · seed " + eq.seed}
              </th>
              <td>{fmt(eq.samples)}</td>
            </tr>
            <tr>
              <th scope="row">
                {eq.seed === null ? "Exact share" : "95% interval"}
              </th>
              <td>
                {eq.seed === null
                  ? pct(eq.equity)
                  : pct(low) + " – " + pct(high)}
              </td>
            </tr>
            <tr>
              <th scope="row">Wins / ties / losses</th>
              <td>
                {fmt(eq.wins)} / {fmt(eq.ties)} / {fmt(eq.losses)}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div className="panel model">
        <h2>Model comparison</h2>
        {!m.distribution.length ? (
          <p>
            The self-play model was trained for two players. Multiway hands show
            equity only.
          </p>
        ) : (
          <>
            <p>
              How often the v0.3.0 policy would choose each available action.
            </p>
            <table className="values">
              <caption>Action probabilities at this decision</caption>
              <tbody>
                {m.distribution.map((d) => (
                  <tr key={d.label}>
                    <th scope="row">
                      {d.label}
                      {move === d.label && (
                        <Check aria-label="Recorded move" size={15} />
                      )}
                    </th>
                    <td className="prob">
                      <div className="track">
                        <div style={{ width: pct(d.probability) }} />
                      </div>
                    </td>
                    <td>{pct(d.probability)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <small>
              Recorded move · {move}
              {!m.distribution.some((d) => d.label === move)
                ? " (outside the model’s bet sizes)"
                : ""}
            </small>
            <p className="note">
              Experimental benchmark trained at 20 big blinds. It overuses
              all-in raises. Frequencies describe behavior, not the value of a
              move.
            </p>
          </>
        )}
      </div>
    </>
  );
}

export function Replay({
  review,
  remove,
}: {
  review: Review;
  remove: () => void;
}) {
  const { record: r, analysis: a } = review;
  const tabs = [
    ...streets.slice(0, [0, 3, 4, 5].indexOf(a.board.length) + 1),
    "Result",
  ];
  const [street, select] = useState(tabs[0]);
  const [index, setIndex] = useState<number>();
  const actions = a.steps
    .map((s, i) => ({ ...s, id: i }))
    .filter((s) => s.street === street);
  const picked =
    actions.find((s) => s.id === index) ??
    actions.find((s) => s.metrics) ??
    actions[0];
  const end = street === "Result";
  const active = tabs.indexOf(street);
  const shown =
    picked?.board ?? a.board.slice(0, [0, 3, 4, 5, 5][streets.indexOf(street)]);
  const go = (s: string) => {
    setIndex(undefined);
    select(s);
  };
  return (
    <div className="review">
      <div className="tableHead">
        <div>
          <div className="eyebrow">
            Hand replay · Seat {r.hero + 1} · {r.stacks.length} players
          </div>
          <h1>{review.title}</h1>
        </div>
        <a className="secondary" href="#review">
          Saved reviews
        </a>
      </div>
      <nav className="streetNav" aria-label="Replay street">
        {tabs.map((s) => (
          <button key={s} aria-pressed={street === s} onClick={() => go(s)}>
            {s}
          </button>
        ))}
      </nav>
      <section className="felt boardPanel">
        <div>
          <small>Your cards</small>
          <Cards count={2} cards={a.holes[r.hero]} />
        </div>
        <div>
          <small>{street} · Board</small>
          <Cards count={5} cards={shown} />
        </div>
        <div className="potSize">
          <small>
            {end ? "Final pot" : picked ? "Pot before action" : "Pot"}
          </small>
          <b>{fmt(picked?.pot ?? a.pot)}</b>
        </div>
      </section>
      <div className="row pageBar">
        <button
          className="secondary"
          disabled={active === 0}
          onClick={() => go(tabs[active - 1])}
        >
          <ArrowLeft />
          Previous
        </button>
        <small>
          Blinds {r.small_blind} / {r.big_blind}
        </small>
        <button
          className="secondary"
          disabled={end}
          onClick={() => go(tabs[active + 1])}
        >
          Next
          <ArrowRight />
        </button>
      </div>
      {end ? (
        <section className="panel outcome">
          <div className="row">
            <h2>Actual result</h2>
            <strong>
              {a.net === null ? "Unknown" : delta(a.net) + " chips"}
            </strong>
          </div>
          {a.final_stacks === null && (
            <p>Showdown cards are missing. Final stacks cannot be verified.</p>
          )}
          {a.holes.map((cards, i) => (
            <div key={i} className="row">
              <div>
                <b>
                  Seat {i + 1}
                  {i === r.hero ? " · You" : ""}
                </b>
                <small>{cards.length ? "Recorded holding" : "Unknown"}</small>
              </div>
              <Cards count={2} cards={cards} />
              <div>
                <small>Start → end</small>
                {fmt(r.stacks[i])} →{" "}
                {a.final_stacks ? fmt(a.final_stacks[i]) : "?"}
              </div>
            </div>
          ))}
        </section>
      ) : (
        <div className="reviewGrid">
          <section className="panel timeline">
            <div className="row">
              <h2>{street} actions</h2>
              <small>Button · Seat {r.button + 1}</small>
            </div>
            {actions.map((s) => (
              <button
                key={s.id}
                aria-pressed={s.id === picked?.id}
                onClick={() => setIndex(s.id)}
              >
                <span>
                  {s.id + 1}.{" "}
                  {s.seat === r.hero ? "You" : "Seat " + (s.seat + 1)}
                </span>
                <b>{s.label}</b>
              </button>
            ))}
            {!actions.length && (
              <p>Automatic runout. There was no further betting.</p>
            )}
            {!!picked && !picked.metrics && (
              <p>
                Opponent action. Select one of your decisions to review its
                equity.
              </p>
            )}
            {picked?.metrics && (
              <small>
                Estimates use only what was visible before the selected action.
              </small>
            )}
          </section>
          {picked?.metrics && (
            <Insight metrics={picked.metrics} move={picked.label} />
          )}
        </div>
      )}
      <div className="reviewActions">
        <a
          download="pokernight-hand.json"
          href={
            "data:application/json;charset=utf-8," +
            encodeURIComponent(JSON.stringify(r, null, 2))
          }
        >
          <Download size={17} /> Export hand
        </a>
        <button onClick={remove} className="loss">
          <Trash2 />
          Delete review
        </button>
      </div>
    </div>
  );
}
