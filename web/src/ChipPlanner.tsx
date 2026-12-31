import { useMemo, useState } from "react";
import { Coins, ChevronDown } from "lucide-react";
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
function load() {
  try {
    const saved = JSON.parse(localStorage.getItem(key) ?? "null");
    if (Array.isArray(saved) && validSet(saved)) return saved as Chip[];
  } catch {
    /* Storage may be disabled. */
  }
  return sample;
}
function Planner({
  seats,
  buyIn,
  small,
  big,
}: {
  seats: number;
  buyIn: number;
  small: number;
  big: number;
}) {
  const [style, setStyle] = useState<Style>("Balanced");
  const [requested, setPlayers] = useState(2);
  const players = Math.max(requested, seats);
  const [set, update] = useState(load);
  const [note, notify] = useState("");
  const [extra, showExtra] = useState(() => set.slice(5).some((c) => c.stock));
  const valid = validSet(set);
  const plan = useMemo(
    () =>
      valid
        ? distribute(set, players, buyIn, small, big, style)
        : {
            error:
              "Enter a positive whole value and a count from 0 to 9,999 for each color.",
          },
    [valid, set, players, buyIn, small, big, style],
  );
  function save() {
    try {
      localStorage.setItem(key, JSON.stringify(set));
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
        <details className="inventory">
          <summary>
            Edit chip set ·{" "}
            {valid ? fmt(set.reduce((s, c) => s + c.stock, 0)) : "—"} chips
          </summary>
          <small>Enter the full case. Use 0 for unused colors.</small>
          <div className="chipFields">
            <b>Color</b>
            <b>Value</b>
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
                  inputMode="numeric"
                  min={field === "value" ? 1 : 0}
                  max={field === "value" ? 1e9 : 9999}
                  value={Number.isNaN(c[field]) ? "" : c[field]}
                  onChange={(e) => {
                    const next = set.slice();
                    next[i] = { ...c, [field]: e.target.valueAsNumber };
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
        {set === sample && (
          <small>Sample 300-chip case. Adjust it to match yours.</small>
        )}
      </div>
      <div aria-live="polite">
        {plan.rows ? (
          <>
            <h2>{fmt(plan.count)} chips per player</h2>
            <p>
              Stack value {fmt(buyIn)} · Blinds {fmt(small)} / {fmt(big)}
            </p>
            <table aria-label="Starting chip distribution">
              <thead>
                <tr>
                  <th>Chip</th>
                  <th>Each</th>
                  <th>Pull</th>
                  <th>Bank</th>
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
                      {c.color} · {fmt(c.value)}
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
            {!plan.change && (
              <p role="alert">
                You may need change to post the blinds. Include more low-value
                chips.
              </p>
            )}
            <small>
              Make {players} identical stacks. Keep the bank for change and
              rebuys. Planning leaves balances unchanged.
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
