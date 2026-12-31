import { useEffect, useState } from "react";
import { ArrowRight } from "lucide-react";
import { display, signed } from "./amounts";
import { delta, fmt, request } from "./api";
import type { components } from "./schema";
import { opponents } from "./Practice";
import "./analytics.css";

type Report = components["schemas"]["Analytics"];
type Result = Report["results"][number];
const nameOf = (id: string) => opponents[id as keyof typeof opponents] ?? id;
const date = (value: string) =>
  new Date(value).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
const total = (values: number[]) => values.reduce((sum, x) => sum + x, 0);
const rate = (count: number, n: number) =>
  n ? ((100 * count) / n).toFixed(1) + "%" : "—";

function Metrics({ items }: { items: Record<string, string | number> }) {
  return (
    <div className="metrics">
      {Object.entries(items).map(([label, value]) => (
        <div key={label}>
          <small>{label}</small>
          <b>{value}</b>
        </div>
      ))}
    </div>
  );
}

function Trend({
  gains,
  labels,
  usd = false,
}: {
  gains: number[];
  labels: string[];
  usd?: boolean;
}) {
  const delta = signed(usd);
  const [selected, select] = useState<number>();
  const index = Math.min(selected ?? gains.length, gains.length);
  const values = [0];
  for (const gain of gains) values.push(values[values.length - 1] + gain);
  const high = Math.max(...values),
    low = Math.min(...values);
  const x = (i: number) => (i * 600) / gains.length;
  const y = (v: number) =>
    high === low ? 80 : 150 - ((v - low) * 140) / (high - low);
  const line = values.map((v, i) => x(i) + "," + y(v)).join(" ");
  return (
    <div className="trend">
      <div className="row">
        <h2>Cumulative {usd ? "USD" : "chips"}</h2>
        <strong>{delta(values[index])}</strong>
      </div>
      <svg
        viewBox="0 0 600 160"
        role="img"
        aria-label={
          "Cumulative change from zero to " +
          delta(values.at(-1)!) +
          (usd ? "" : " chips")
        }
      >
        <line
          x2="600"
          y1={y(0)}
          y2={y(0)}
          stroke="#ffffff80"
          strokeDasharray="5 6"
        />
        <polygon points={line + " 600,160 0,160"} fill="#a9f5d520" />
        <polyline
          points={line}
          stroke="#9ceecb"
          strokeWidth="3"
          fill="none"
          strokeLinejoin="round"
        />
        <line x1={x(index)} x2={x(index)} y2="160" stroke="#ffcf73" />
        <circle cx={x(index)} cy={y(values[index])} r="6" fill="#ffcf73" />
      </svg>
      <input
        aria-label="Explore results"
        type="range"
        min="0"
        max={gains.length}
        value={index}
        onChange={(e) => select(Number(e.target.value))}
      />
      <div className="row" aria-live="polite">
        <span>{index ? labels[index - 1] : "Start"}</span>
        <b>{index ? delta(gains[index - 1]) : 0}</b>
      </div>
    </div>
  );
}

function Breakdown({ rows }: { rows: Result[] }) {
  const net = total(rows.map((r) => r.gain));
  const n = rows.length;
  const sd =
    n > 1
      ? Math.sqrt(total(rows.map((r) => (r.gain - net / n) ** 2)) / (n - 1))
      : null;
  return (
    <>
      <Metrics
        items={{
          Hands: n,
          "Net chips": delta(net),
          "BB / 100": ((net * 50) / n).toFixed(1),
          "Win rate": rate(rows.filter((r) => r.gain > 0).length, n),
        }}
      />
      <div className="analysisColumns">
        <Trend
          gains={rows.map((r) => r.gain)}
          labels={rows.map(
            (r) =>
              nameOf(r.opponent) +
              " #" +
              r.hand_number +
              " · " +
              date(r.completed),
          )}
        />
        <div className="panel tendencies">
          <h2>Playing style</h2>
          <Metrics
            items={{
              VPIP: rate(rows.filter((r) => r.vpip).length, n),
              "Preflop raise": rate(rows.filter((r) => r.pfr).length, n),
              Showdown: rate(rows.filter((r) => r.showdown).length, n),
              "Chip SD": sd === null ? "—" : sd.toFixed(1),
            }}
          />
          <small>
            VPIP counts hands where you called or raised preflop. Chip SD
            measures the spread of your per-hand results.
          </small>
        </div>
      </div>
      <div className="panel">
        <h2>By position</h2>
        <table aria-label="Position results">
          <thead>
            <tr>
              <th>Seat</th>
              <th>Hands</th>
              <th>VPIP</th>
              <th>Net</th>
            </tr>
          </thead>
          <tbody>
            {[true, false].map((button) => {
              const group = rows.filter((r) => r.button === button);
              return (
                <tr key={String(button)}>
                  <td>{button ? "Button / SB" : "Big blind"}</td>
                  <td>{group.length}</td>
                  <td>
                    {rate(group.filter((r) => r.vpip).length, group.length)}
                  </td>
                  <td>
                    {group.length
                      ? delta(total(group.map((r) => r.gain)))
                      : "—"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}

function TrainingStats({ data }: { data: Report }) {
  const [opponent, setOpponent] = useState("");
  const [limit, setLimit] = useState(100);
  const rows = data.results
    .filter((r) => !opponent || r.opponent === opponent)
    .slice(-limit);
  return (
    <>
      <div className="filters">
        <select
          aria-label="Filter opponent"
          value={opponent}
          onChange={(e) => setOpponent(e.target.value)}
        >
          <option value="">All opponents</option>
          {data.totals.map((t) => (
            <option key={t.opponent} value={t.opponent}>
              {nameOf(t.opponent)}
            </option>
          ))}
        </select>
        <select
          aria-label="Hand window"
          value={limit}
          onChange={(e) => setLimit(Number(e.target.value))}
        >
          {[20, 100, 500].map((n) => (
            <option key={n} value={n}>
              Last {n} hands
            </option>
          ))}
        </select>
      </div>
      {rows.length ? (
        <Breakdown key={opponent + limit} rows={rows} />
      ) : (
        <div className="panel">
          <h2>Start a new trend</h2>
          <p>
            Finish a practice hand to see your chip curve and playing style.
          </p>
          <a className="invite" href="#practice">
            Play against AI <ArrowRight />
          </a>
        </div>
      )}
      {data.totals.length > 0 && (
        <div className="panel">
          <h2>Lifetime by opponent</h2>
          <small>Includes hands played before detailed tracking began.</small>
          <table aria-label="Lifetime results">
            <thead>
              <tr>
                <th>Opponent</th>
                <th>Hands</th>
                <th>Wins</th>
                <th>Net</th>
              </tr>
            </thead>
            <tbody>
              {data.totals.map((t) => (
                <tr key={t.opponent}>
                  <td>{nameOf(t.opponent)}</td>
                  <td>{fmt(t.hands)}</td>
                  <td>{fmt(t.wins)}</td>
                  <td>{delta(t.net)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

function Nights({ nights }: { nights: Report["nights"] }) {
  if (!nights.length)
    return (
      <div className="panel">
        <h2>No finished sessions yet</h2>
        <p>Results appear here when your host closes a poker night.</p>
      </div>
    );
  const chips = nights.filter((n) => !n.usd),
    cash = nights.filter((n) => n.usd);
  return (
    <>
      {cash.length > 0 && <NightGroup nights={cash} usd={true} />}
      {chips.length > 0 && <NightGroup nights={chips} usd={false} />}
    </>
  );
}

function NightGroup({
  nights,
  usd,
}: {
  nights: Report["nights"];
  usd: boolean;
}) {
  const fmt = display(usd),
    delta = signed(usd);
  const gains = nights.map((n) => n.cashed - n.bought);
  return (
    <>
      <Metrics
        items={{
          [usd ? "Dollar sessions" : "Sessions"]: nights.length,
          [usd ? "Net USD" : "Net chips"]: delta(total(gains)),
          "Bought in": fmt(total(nights.map((n) => n.bought))),
          "Cashed out": fmt(total(nights.map((n) => n.cashed))),
        }}
      />
      <Trend
        gains={gains}
        usd={usd}
        labels={nights.map((n) => n.title + " · " + date(n.closed))}
      />
      <div className="panel">
        <h2>{usd ? "Finished dollar sessions" : "Finished sessions"}</h2>
        {[...nights].reverse().map((n) => (
          <a className="nightRow row" key={n.id} href={"#" + n.id}>
            <div>
              <b>{n.title}</b>
              <small>
                {date(n.closed)} · {n.wins} {n.wins === 1 ? "pot" : "pots"} won
              </small>
              <small>
                In {fmt(n.bought)} · Out {fmt(n.cashed)}
              </small>
            </div>
            <strong>{delta(n.cashed - n.bought)}</strong>
            <ArrowRight />
          </a>
        ))}
      </div>
    </>
  );
}

export function Analytics() {
  const [data, setData] = useState<Report>();
  const [error, setError] = useState(false);
  const [nights, setNights] = useState(false);
  function load() {
    setError(false);
    request<Report>("analytics")
      .then(setData)
      .catch(() => setError(true));
  }
  useEffect(load, []);
  return (
    <section className="analytics">
      <div className="analysisHeading">
        <h1>Player analytics</h1>
        <div className="switchMode">
          {["AI practice", "Poker nights"].map((label, i) => (
            <button
              key={label}
              aria-pressed={nights === Boolean(i)}
              onClick={() => setNights(Boolean(i))}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      {error ? (
        <div role="alert">
          Couldn’t load results. <button onClick={load}>Retry</button>
        </div>
      ) : !data ? (
        <p role="status">Loading results…</p>
      ) : nights ? (
        <Nights nights={data.nights} />
      ) : (
        <TrainingStats data={data} />
      )}
    </section>
  );
}
