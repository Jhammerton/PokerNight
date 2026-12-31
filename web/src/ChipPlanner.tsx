import { useMemo, useState } from "react";
import { Coins, ChevronDown } from "lucide-react";
import { display, units } from "./amounts";
import { fmt } from "./api";
import {
  colors,
  distribute,
  validSet,
  styles,
  type Style,
  type Chip,
} from "./chips";
import "./chips.css";

const key = "pokernight.chipSet.v1";
const sample = colors.map((color, i) => ({
  color,
  value: [1, 5, 10, 25, 100, 500, 1000, 5000][i],
  stock: i === 0 ? 100 : i < 5 ? 50 : 0,
}));
function load(key: string, initial: Chip[]) {
  try {
    const saved = JSON.parse(localStorage.getItem(key) ?? "null");
    if (Array.isArray(saved) && validSet(saved)) return saved as Chip[];
  } catch {
    /* Storage may be disabled. */
  }
  return initial;
}
const dollarSample = sample.map((c, i) => ({
  ...c,
  value: [1, 2, 5, 10, 25, 50, 100, 500][i],
}));
function Planner({
  usd,
  seats,
  buyIn,
  small,
  big,
}: {
  usd: boolean;
  seats: number;
  buyIn: number;
  small: number;
  big: number;
}) {
  const [style, setStyle] = useState<Style>("Balanced");
  const [requested, setPlayers] = useState(2);
  const players = Math.max(requested, seats);
  const initial = usd ? dollarSample : sample;
  const storageKey = usd ? key + ".usd" : key;
  const money = display(usd);
  const [set, update] = useState(() => load(storageKey, initial));
  const [note, notify] = useState("");
  const [extra, showExtra] = useState(() => set.slice(5).some((c) => c.stock));
  const valid = validSet(set);
  const fiveIndex = set.findIndex((c) => c.value === 500);
  const five = set[fiveIndex];
  const fiveOptions =
    usd &&
    buyIn >= 500 &&
    five &&
    set.filter((c) => c.value === 500).length === 1;
  function countFives(stock: number) {
    const next = set.slice();
    next[fiveIndex] = { ...five, stock };
    update(next);
    notify("");
  }
  const plan = useMemo(
    () =>
      valid
        ? distribute(set, players, buyIn, small, big, style, usd)
        : {
            error: usd
              ? "Enter at least $0.01 per chip, up to two decimal places and whole counts from 0 to 9,999."
              : "Enter a positive whole value and a count from 0 to 9,999 for each color.",
          },
    [valid, set, players, buyIn, small, big, style, usd],
  );
  function save() {
    try {
      localStorage.setItem(storageKey, JSON.stringify(set));
      notify("Chip set saved on this device.");
    } catch {
      notify("Could not save on this device. You can still use the plan.");
    }
  }
  return (
    <div className="chipBody">
      <div>
        <label>
          Total players, including you
          <select
            value={players}
            onChange={(e) => setPlayers(Number(e.target.value))}
          >
            {Array.from({ length: 8 }, (_, i) => i + 2)
              .filter((n) => n >= seats)
              .map((n) => (
                <option key={n}>{n}</option>
              ))}
          </select>
        </label>
        <div
          className="stackStyles"
          role="group"
          aria-label="Chip distribution"
        >
          {(Object.keys(styles) as Style[]).map((option) => (
            <button
              key={option}
              aria-pressed={style === option}
              onClick={() => setStyle(option)}
            >
              {option}
            </button>
          ))}
        </div>
        <small>{styles[style]}</small>
        {fiveOptions && (
          <label className="fiveCount">
            {five.color} $5 chips in your case
            <select
              value={five.stock}
              onChange={(e) => countFives(Number(e.target.value))}
            >
              <option value={0}>None</option>
              <option value={players}>{players} total (1 per player)</option>
              <option value={2 * players}>
                {2 * players} total (2 per player)
              </option>
              {![0, players, 2 * players].includes(five.stock) && (
                <option value={five.stock}>
                  {Number.isNaN(five.stock)
                    ? "Enter count"
                    : fmt(five.stock) + " total"}
                </option>
              )}
            </select>
            <small>
              Only include chips you have. Edit the full set for other counts.
            </small>
          </label>
        )}
        <details className="inventory">
          <summary>
            Edit chip set ·{" "}
            {valid ? fmt(set.reduce((s, c) => s + c.stock, 0)) : "—"} chips
          </summary>
          <small>Enter the full case. Use 0 for unused colors.</small>
          <div className="chipFields">
            <b>Color</b>
            <b>{usd ? "Value ($)" : "Value"}</b>
            <b>Count</b>
          </div>
          {set.slice(0, extra ? set.length : 5).map((c, i) => (
            <div key={c.color} className="chipFields">
              <span>{c.color}</span>
              {(["value", "stock"] as const).map((field) => (
                <input
                  key={field}
                  aria-label={
                    c.color + (field === "value" ? " value" : " count")
                  }
                  type="number"
                  inputMode={field === "value" && usd ? "decimal" : "numeric"}
                  step={field === "value" && usd ? "0.01" : 1}
                  min={field === "value" ? (usd ? 0.01 : 1) : 0}
                  max={field === "value" ? (usd ? 1e7 : 1e9) : 9999}
                  value={
                    field === "stock"
                      ? Number.isNaN(c.stock)
                        ? ""
                        : c.stock
                      : undefined
                  }
                  defaultValue={
                    field === "stock"
                      ? undefined
                      : usd
                        ? (c.value / 100).toFixed(2)
                        : c.value
                  }
                  onChange={(e) => {
                    const next = set.slice();
                    next[i] = {
                      ...c,
                      [field]:
                        field === "value" && usd
                          ? units(e.target.value, true)
                          : e.target.valueAsNumber,
                    };
                    update(next);
                    notify("");
                  }}
                />
              ))}
            </div>
          ))}
          {!extra && (
            <button onClick={() => showExtra(true)}>+ More colors</button>
          )}
          <button className="primary" disabled={!valid} onClick={save}>
            Save chip set
          </button>
          <small role="status">{note}</small>
        </details>
        {set === initial && (
          <small>Sample 300-chip case. Adjust it to match yours.</small>
        )}
      </div>
      <div aria-live="polite">
        {plan.rows ? (
          <>
            <h2>{fmt(plan.count)} chips per player</h2>
            <p>
              Stack value {money(buyIn)} · Blinds {money(small)} / {money(big)}
            </p>
            <table aria-label="Starting chip distribution">
              <thead>
                <tr>
                  <th>Chip</th>
                  <th>Each</th>
                  <th>Total needed</th>
                  <th>Remaining</th>
                </tr>
              </thead>
              <tbody>
                {plan.rows.map((c) => (
                  <tr key={c.color}>
                    <th scope="row">
                      <span
                        className="disc"
                        style={{ backgroundColor: c.color.toLowerCase() }}
                      />
                      {c.color} · {money(c.value)}
                    </th>
                    <td>{c.each}</td>
                    <td>{fmt(c.total)}</td>
                    <td>{fmt(c.bank)}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr>
                  <th>Total</th>
                  <td>{fmt(plan.count)}</td>
                  <td>{fmt(plan.count * players)}</td>
                  <td>{fmt(plan.rows.reduce((s, c) => s + c.bank, 0))}</td>
                </tr>
              </tfoot>
            </table>
            {usd && plan.minimumOnes > 3 && (
              <small className="mixNote">
                With this set each player needs at least {plan.minimumOnes} x
                $1.
                {fiveOptions &&
                  five.stock < players * 2 &&
                  " If you have more $5 chips, include them above to reduce the number of $1 chips."}
              </small>
            )}
            {!plan.change && (
              <p role="alert">
                You may need change to post the blinds. Include more low-value
                chips.
              </p>
            )}
            <small>
              Make {players} identical stacks. Keep the remaining chips for
              change and rebuys. Planning leaves balances unchanged.
            </small>
          </>
        ) : (
          <p role="alert">{plan.error}</p>
        )}
      </div>
    </div>
  );
}

export function ChipPlanner(props: Parameters<typeof Planner>[0]) {
  const [open, toggle] = useState(false);
  return (
    <section className="panel chipPlanner">
      <button
        className="chipToggle"
        aria-expanded={open}
        onClick={() => toggle(!open)}
      >
        <Coins />
        Plan starting chips
        <ChevronDown />
      </button>
      <div hidden={!open}>
        <Planner {...props} />
      </div>
    </section>
  );
}
