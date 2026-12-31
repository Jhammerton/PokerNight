import { useState, useEffect, useRef, type FormEvent } from "react";
import {
  ChartNoAxesCombined,
  ChevronRight,
  FileUp,
  Plus,
  Trash2,
  Play,
  ArrowLeft,
} from "lucide-react";
import { request, ApiError } from "./api";
import type { components } from "./schema";
import { Replay } from "./Replay";
import { PhotoImport } from "./PhotoImport";
import "./review.css";

type Schema = components["schemas"];
type History = Schema["History"];
type Action = Schema["LoggedAction"];
type Summary = Schema["Summary"];
type Review = Schema["Review"];

function Entry({
  busy,
  submit,
  cancel,
}: {
  busy: boolean;
  submit: (h: History) => void;
  cancel: () => void;
}) {
  const [count, setCount] = useState(2);
  const [holdings, setHoldings] = useState<string[]>(Array(9).fill(""));
  const [board, setBoard] = useState("");
  function setHolding(index: number, text: string) {
    setHoldings((previous) =>
      previous.map((value, i) => (i === index ? text : value)),
    );
  }
  const [actions, setActions] = useState<Action[]>([]);
  const seats = Array.from({ length: count }, (_, i) => i);
  const options = seats.map((i) => (
    <option key={i} value={i}>
      Seat {i + 1}
    </option>
  ));
  function change(i: number, next: Partial<Action>) {
    setActions((rows) => rows.map((a, j) => (i === j ? { ...a, ...next } : a)));
  }
  function add() {
    const last = actions.at(-1);
    setActions([
      ...actions,
      {
        seat: last ? (last.seat + 1) % count : count === 2 ? 0 : 3 % count,
        move: "check",
      },
    ]);
  }
  function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    const text = (k: string) => String(data.get(k) ?? "").trim();
    submit({
      title: text("title"),
      hero: Number(text("hero")),
      button: Number(text("button")),
      stacks: seats.map((i) => Number(text("stack" + i))),
      small_blind: Number(text("small")),
      big_blind: Number(text("big")),
      holes: seats.map((i) => text("cards" + i) || null),
      board: text("board"),
      actions,
    });
  }
  return (
    <form className="panel record" onSubmit={save}>
      <div className="row">
        <h2>Completed hand</h2>
        <button type="button" disabled={busy} onClick={cancel}>
          Cancel
        </button>
      </div>
      <fieldset className="stack" disabled={busy}>
        <label>
          Hand title
          <input
            name="title"
            required
            maxLength={64}
            placeholder="Friday night, hand 4"
          />
        </label>
        <div className="inputGrid">
          <label>
            Players
            <select
              value={count}
              onChange={(e) => {
                const n = Number(e.target.value);
                setCount(n);
                setActions((a) =>
                  a.map((x) => ({ ...x, seat: Math.min(x.seat, n - 1) })),
                );
              }}
            >
              {Array.from({ length: 8 }, (_, i) => (
                <option key={i}>{i + 2}</option>
              ))}
            </select>
          </label>
          <label>
            Your seat<select name="hero">{options}</select>
          </label>
          <label>
            Button<select name="button">{options}</select>
          </label>
          <label>
            Small blind
            <input
              name="small"
              type="number"
              min="1"
              defaultValue="1"
              required
            />
          </label>
          <label>
            Big blind
            <input name="big" type="number" min="2" defaultValue="2" required />
          </label>
        </div>
        <div>
          <h3>Cards & stacks</h3>
          <small>
            Seats run clockwise. Enter starting chips before blinds and cards
            like Kh Qh. Leave unseen opponents blank.
          </small>
        </div>
        <PhotoImport
          names={[...seats.map((i) => "Seat " + (i + 1)), "Board"]}
          values={[...holdings.slice(0, count), board]}
          disabled={busy}
          apply={(i, cards) =>
            i === count ? setBoard(cards) : setHolding(i, cards)
          }
        />
        {seats.map((i) => (
          <div className="pair" key={i}>
            <label>
              Seat {i + 1} chips
              <input
                type="number"
                min="1"
                name={"stack" + i}
                defaultValue="40"
                required
              />
            </label>
            <label>
              Seat {i + 1} cards
              <input
                name={"cards" + i}
                value={holdings[i]}
                onChange={(e) => setHolding(i, e.target.value)}
                placeholder={i ? "Unknown" : "Kh Qh"}
                maxLength={16}
                autoComplete="off"
              />
            </label>
          </div>
        ))}
        <label>
          Board in deal order
          <input
            name="board"
            value={board}
            onChange={(e) => setBoard(e.target.value)}
            maxLength={40}
            placeholder="Jh Th 2c 3s 9h"
            autoComplete="off"
          />
        </label>
        <div>
          <h3>Action history</h3>
          <small>
            Skip blind posts. Enter every action in order through the end of the
            hand. A bet or raise is the total for that street.
          </small>
        </div>
        {actions.map((a, i) => (
          <div key={i} className="actionEdit">
            <span>{i + 1}</span>
            <select
              aria-label={"Actor " + (i + 1)}
              value={a.seat}
              onChange={(e) => change(i, { seat: Number(e.target.value) })}
            >
              {options}
            </select>
            <select
              aria-label={"Move " + (i + 1)}
              value={a.move}
              onChange={(e) =>
                change(i, {
                  move: e.target.value as Action["move"],
                  target: null,
                })
              }
            >
              <option value="check">Check</option>
              <option value="call">Call</option>
              <option value="raise_to">Bet / raise to</option>
              <option value="fold">Fold</option>
            </select>
            {a.move === "raise_to" && (
              <input
                className="wager"
                aria-label={"Target " + (i + 1)}
                placeholder="Chips"
                type="number"
                value={a.target ?? ""}
                min="1"
                required
                onChange={(e) =>
                  change(i, {
                    target:
                      e.target.value === "" ? null : Number(e.target.value),
                  })
                }
              />
            )}
            <button
              className="icon"
              type="button"
              aria-label={"Remove action " + (i + 1)}
              onClick={() => setActions(actions.filter((_, j) => i !== j))}
            >
              <Trash2 />
            </button>
          </div>
        ))}
        <button
          className="secondary"
          type="button"
          disabled={actions.length >= 160}
          onClick={add}
        >
          <Plus />
          Add action
        </button>
        <button className="primary" type="submit">
          {busy ? "Analyzing…" : "Analyze and save"}
        </button>
      </fieldset>
    </form>
  );
}

export function Reviews({ page }: { page: string }) {
  const session = page.startsWith("review/session/")
    ? page.split("/")[2]
    : undefined;
  const id = page.startsWith("review/hand/") ? page.split("/")[2] : undefined;
  const [library, setLibrary] = useState<Summary[]>([]);
  const [review, setReview] = useState<Review>();
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(!!session);
  const [busy, setBusy] = useState(false);
  const [number, setNumber] = useState("1");
  const upload = useRef<HTMLInputElement>(null);
  const alert = useRef<HTMLDivElement>(null);
  const report = (err: unknown) => {
    setError(
      err instanceof ApiError
        ? err.message
        : err instanceof SyntaxError
          ? "Choose a valid JSON hand file."
          : "Could not finish the request. Check your connection and retry.",
    );
    requestAnimationFrame(() =>
      alert.current?.scrollIntoView({ block: "nearest" }),
    );
  };
  useEffect(() => {
    if (id)
      request<Review>("reviews/" + encodeURIComponent(id))
        .then(setReview)
        .catch(report);
    else request<Summary[]>("reviews").then(setLibrary).catch(report);
  }, [id]);
  async function submit(record: History) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const result = await request<Review>("reviews", {
        record,
        session_id: session,
        hand_number: session ? Number(number) : undefined,
      });
      location.hash = "review/hand/" + result.id;
      window.scrollTo(0, 0);
    } catch (e) {
      report(e);
    } finally {
      setBusy(false);
    }
  }
  async function demo() {
    try {
      await submit(await (await fetch("/example-hand.json")).json());
    } catch (e) {
      report(e);
    }
  }
  async function remove() {
    if (!review || !confirm("Delete this saved review from your library?"))
      return;
    try {
      const response = await fetch("/api/reviews/" + review.id, {
        method: "DELETE",
        headers: { "X-PokerNight": "1" },
      });
      if (!response.ok) throw new Error();
      location.hash = "review";
    } catch (e) {
      report(e);
    }
  }
  if (id)
    return (
      <>
        {error && <div role="alert">{error}</div>}
        {review ? (
          <Replay review={review} remove={remove} />
        ) : (
          !error && <p>Opening hand…</p>
        )}
        {error && (
          <a className="back" href="#review">
            Return to analysis
          </a>
        )}
      </>
    );
  return (
    <div className="review">
      <div className="tableHead">
        <div>
          <div className="eyebrow">Completed hands only</div>
          <h1>Hand analysis</h1>
        </div>
        {session && (
          <a className="back" href={"#" + session}>
            <ArrowLeft />
            Final results
          </a>
        )}
      </div>
      {session && (
        <label className="panel">
          Hand number from the finished session
          <input
            type="number"
            min="1"
            value={number}
            onChange={(e) => setNumber(e.target.value)}
          />
          <small>
            Enter the actual cards and actions separately. We’ll check the
            recorded pot against your replay. For dollar tables, enter amounts
            in cents (10 for $0.10).
          </small>
        </label>
      )}
      {!editing && (
        <section className="felt analysisIntro">
          <div className="eyebrow">Example replay</div>
          <h2>Hearts on the river</h2>
          <p>Follow a flush draw from the first raise to showdown.</p>
          <button className="gold" disabled={busy} onClick={demo}>
            <Play />
            Open example
          </button>
          <div className="previewCards" aria-hidden="true">
            <b>K♥</b>
            <b>Q♥</b>
          </div>
        </section>
      )}
      <div className="reviewActions">
        {!editing && (
          <button
            className="primary"
            disabled={busy}
            onClick={() => {
              setEditing(true);
              setError("");
            }}
          >
            <Plus />
            Enter a hand
          </button>
        )}
        <button
          className="secondary"
          disabled={busy}
          onClick={() => upload.current?.click()}
        >
          <FileUp />
          Import JSON
        </button>
        <input
          type="file"
          aria-label="Import completed hand"
          hidden
          accept=".json,application/json"
          ref={upload}
          onChange={async (e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (!file) return;
            if (file.size > 256000) {
              setError("Choose a single hand smaller than 256 KB.");
              return;
            }
            try {
              await submit(JSON.parse(await file.text()));
            } catch (err) {
              report(err);
            }
          }}
        />
        <a href="/example-hand.json" download>
          Download example
        </a>
      </div>
      {editing && (
        <Entry
          busy={busy}
          submit={submit}
          cancel={() => {
            setEditing(false);
            setError("");
            if (session) location.hash = session;
          }}
        />
      )}
      {busy && (
        <p role="status">Replaying the completed hand and estimating equity…</p>
      )}
      {error && (
        <div ref={alert} role="alert">
          {error}
        </div>
      )}
      <div className="sectionTitle">
        <h2>Saved reviews</h2>
        <small>Private to this browser</small>
      </div>
      <section className="panel sessions">
        {!library.length && (
          <div className="empty">
            <ChartNoAxesCombined />
            <p>Completed reviews will appear here.</p>
          </div>
        )}
        {library.map((row) => (
          <a
            key={row.id}
            className="sessionLink"
            href={"#review/hand/" + row.id}
          >
            <div className="tile">
              <ChartNoAxesCombined />
            </div>
            <div className="grow">
              <b>{row.title}</b>
              <small>
                {row.hand_number ? "Hand " + row.hand_number + " · " : ""}
                {new Date(row.created).toLocaleDateString()}
              </small>
            </div>
            <ChevronRight />
          </a>
        ))}
      </section>
    </div>
  );
}
