import { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowLeft,
  ArrowRight,
  ChartNoAxesCombined,
  ChartColumn,
  Check,
  ChevronRight,
  Clock,
  Coins,
  Copy,
  Crown,
  History,
  LayoutGrid,
  LogIn,
  Minus,
  Pencil,
  Plus,
  Spade,
  Trophy,
  Undo2,
  WifiOff,
  X,
} from "lucide-react";
import "@fontsource/dm-sans/latin-400.css";
import "@fontsource/dm-sans/latin-600.css";
import "@fontsource/dm-sans/latin-700.css";
import "@fontsource/fraunces/latin-600.css";
import "./style.css";
import { Art, Chips } from "./Art";
import { display, signed } from "./amounts";
import { ChipPlanner } from "./ChipPlanner";
import { Analytics } from "./Analytics";
import { Research } from "./Research";
import { Practice } from "./Practice";
import { Reviews } from "./Reviews";
import { Form, type Modal } from "./Forms";
import {
  ApiError,
  key,
  request,
  type Info,
  type Table,
  type Create,
  type Join,
  type Operation,
} from "./api";

type Open = (kind: Modal) => void;
const date = (s: string) =>
  new Date(s).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
function Lobby({
  tables,
  open,
  disabled,
}: {
  tables: Info[];
  open: Open;
  disabled: boolean;
}) {
  return (
    <>
      <section className="hero felt">
        <div>
          <div className="eyebrow">Texas Hold'em</div>
          <h1>Game night</h1>
          <p>
            Host a table with friends. Track buy-ins, <br /> pots and payouts
            from every phone.
          </p>
          <div className="actions">
            <button
              className="gold"
              disabled={disabled}
              onClick={() => open("create")}
            >
              <Plus />
              Start a table
            </button>
            <button
              className="outline"
              disabled={disabled}
              onClick={() => open("join")}
            >
              <LogIn />
              Join with code
            </button>
          </div>
        </div>
        <Art />
      </section>
      <div className="sectionTitle">
        <h2>Practice &amp; review</h2>
        <a className="studyLink" href="#research">
          Research <ArrowRight size={16} />
        </a>
      </div>
      <nav className="modes" aria-label="Practice and review">
        <a className="panel sessionLink" href="#practice">
          <div className="tile">
            <Spade fill="currentColor" />
          </div>
          <div className="grow">
            <b>Play against AI</b>
            <small>Face five opponents in heads-up play.</small>
          </div>
          <ArrowRight />
        </a>
        <a className="panel sessionLink" href="#analytics">
          <div className="tile">
            <ChartColumn />
          </div>
          <div className="grow">
            <b>Player analytics</b>
            <small>See trends across hands and sessions.</small>
          </div>
          <ArrowRight />
        </a>
        <a className="panel sessionLink" href="#review">
          <div className="tile">
            <ChartNoAxesCombined />
          </div>
          <div className="grow">
            <b>Hand analysis</b>
            <small>Replay a hand and check your equity.</small>
          </div>
          <ArrowRight />
        </a>
      </nav>
      <section>
        <div className="sectionTitle">
          <h2>Your sessions</h2>
          <small>On this device</small>
        </div>
        <div className="panel sessions">
          {tables.length === 0 ? (
            <div className="empty">
              <div className="tile">
                <History size={26} />
              </div>
              <div>
                <b>No sessions yet</b>
                <p>Tables you host or join will appear here.</p>
              </div>
            </div>
          ) : (
            tables.map((t) => (
              <a key={t.id} href={"#" + t.id} className="sessionLink">
                <div className="tile">
                  {t.closed ? <Trophy /> : <Spade fill="currentColor" />}
                </div>
                <div className="grow">
                  <b>{t.title}</b>
                  <small>
                    {date(t.created)} · {t.role === "host" ? "Host" : "Player"}
                  </small>
                </div>
                <span className={"tag " + (t.closed ? "" : "live")}>
                  {t.closed
                    ? "Finished"
                    : t.role === "pending"
                      ? "Pending"
                      : "Live"}
                </span>
                <ChevronRight />
              </a>
            ))
          )}
        </div>
      </section>
    </>
  );
}

function Code({ code }: { code: string }) {
  const [note, setNote] = useState("");
  return (
    <div>
      <button
        className="invite"
        aria-label={"Copy table code " + code}
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(code);
            setNote("Copied");
          } catch {
            setNote("Share this code with players");
          }
          setTimeout(() => setNote(""), 3000);
        }}
      >
        <span>Table code</span>
        <b>{code}</b>
        {note === "Copied" ? <Check /> : <Copy />}
      </button>
      {note && <small role="status">{note}</small>}
    </div>
  );
}

function Live({
  table: t,
  open,
  send,
  disabled,
}: {
  table: Table;
  open: Open;
  send: (op: Operation) => void;
  disabled: boolean;
}) {
  const l = t.ledger;
  const fmt = display(t.usd),
    delta = signed(t.usd);
  const suffix = t.usd ? "" : " chips";
  const host = t.role === "host" && !t.closed;
  const issued = l?.players.reduce((a, p) => a + p.bought, 0) ?? 0;
  const cash = l?.players.reduce((a, p) => a + p.cashed, 0) ?? 0;
  const current = t.closed
    ? "Final results"
    : t.role === "host"
      ? "Host view"
      : "Player view";
  return (
    <>
      <div className="tableHead">
        <div>
          <div className="eyebrow">
            {current} · {date(t.created)}
          </div>
          <h1>{t.title}</h1>
        </div>
        {t.code && <Code code={t.code} />}
        {t.closed && l && l.hands > 0 && (
          <a className="invite" href={"#review/session/" + t.id}>
            Review a hand <ArrowRight />
          </a>
        )}
      </div>
      {!l ? (
        <div className="panel empty">
          <div className="tile">
            <Clock />
          </div>
          {t.role === "pending" ? (
            <div>
              <b>Waiting for host approval</b>
              <p>Your stack will appear here once you’re seated.</p>
            </div>
          ) : (
            <div>
              <b>Seat unavailable</b>
              <p>The host declined this request or the session ended.</p>
            </div>
          )}
        </div>
      ) : (
        <>
          {t.requests.length > 0 && (
            <div className="panel requests">
              <h2>Seat requests</h2>
              {t.requests.map((p) => (
                <div className="row" key={p.id}>
                  <div className="grow">
                    <b>{p.name}</b>
                    <small>
                      {fmt(t.buy_in!)}
                      {suffix}
                    </small>
                  </div>
                  <button
                    disabled={disabled}
                    className="icon"
                    aria-label={"Decline " + p.name}
                    onClick={() => send({ kind: "reject", player: p.id })}
                  >
                    <X />
                  </button>
                  <button
                    className="primary"
                    disabled={disabled}
                    onClick={() => send({ kind: "approve", player: p.id })}
                  >
                    <Check />
                    Approve
                  </button>
                </div>
              ))}
            </div>
          )}
          {host && t.buy_in && (
            <ChipPlanner
              key={t.id}
              seats={l.players.length}
              usd={t.usd}
              buyIn={t.buy_in}
              small={l.blinds.small}
              big={l.blinds.big}
            />
          )}
          <div className="dashboard">
            <section className="felt summary">
              <div className="potLabel">
                <div className="eyebrow">
                  {t.closed ? "Total paid out in pots" : "Current pot"}
                </div>
                <div className="pot">
                  {fmt(t.closed ? l.volume : l.pot)}{" "}
                  {!t.usd && <span>chips</span>}
                </div>
              </div>
              <svg className="miniArt" aria-hidden="true" viewBox="0 0 240 140">
                <Chips x={148} y={96} count={8} color="#b04a40" scale={0.92} />
                <Chips x={80} y={110} count={4} color="#ca8c34" scale={0.87} />
              </svg>
              <div className="stats">
                <div>
                  <small>Blinds</small>
                  <b>
                    {fmt(l.blinds.small)} / {fmt(l.blinds.big)}
                  </b>
                </div>
                <div>
                  <small>Hands played</small>
                  <b>{l.hands}</b>
                </div>
                <div>
                  <small>Players</small>
                  <b>{l.players.length} / 9</b>
                </div>
              </div>
              {host && (
                <div className="actions">
                  <button
                    className="gold"
                    disabled={disabled}
                    onClick={() => open("contribute")}
                  >
                    <Plus />
                    Add to pot
                  </button>
                  <button
                    className="outline"
                    disabled={disabled || !l.pot}
                    onClick={() => open("award")}
                  >
                    <Trophy />
                    Pay out pot
                  </button>
                </div>
              )}
            </section>
            <section className="panel seats">
              <div className="row">
                <h2>{t.closed ? "Standings" : "Players"}</h2>
                <small>{t.closed ? "Settled" : t.usd ? "USD" : "Chips"}</small>
              </div>
              <div className="player fields">
                <span>Player</span>
                <span>In / Out</span>
                <span>{t.closed ? "Wins" : "Stack"}</span>
                <span>Net</span>
              </div>
              {l.players.map((p, i) => (
                <div className="player" key={p.id}>
                  <div className="identity">
                    <div className={"avatar a" + (i % 4)}>
                      {p.name[0].toUpperCase()}
                    </div>
                    <div>
                      <b>
                        {p.name}
                        {p.id === t.me ? " (you)" : ""}
                      </b>
                      <small>
                        {i === 0 && <Crown size={13} />}{" "}
                        {t.closed
                          ? i === 0
                            ? "Host"
                            : "Player"
                          : `${p.wins} ${p.wins === 1 ? "win" : "wins"}`}
                      </small>
                    </div>
                  </div>
                  <span>
                    {fmt(p.bought)} / {fmt(p.cashed)}
                  </span>
                  <b>{t.closed ? p.wins : fmt(p.stack)}</b>
                  <strong
                    className={p.stack + p.cashed < p.bought ? "loss" : ""}
                  >
                    {delta(p.stack + p.cashed - p.bought)}
                  </strong>
                </div>
              ))}
              <div className="totals">
                <span>
                  Buy-ins <b>{fmt(issued)}</b>
                </span>
                <span>
                  Cash-outs <b>{fmt(cash)}</b>
                </span>
                <span>
                  In play <b>{fmt(issued - cash)}</b>
                </span>
              </div>
            </section>
            {host && (
              <section className="panel controls">
                <h2>Manage table</h2>
                <div className="tools">
                  <button disabled={disabled} onClick={() => open("buy")}>
                    <Coins />
                    Buy-in or rebuy
                  </button>
                  <button disabled={disabled} onClick={() => open("cash")}>
                    <Minus />
                    Cash out
                  </button>
                  <button disabled={disabled} onClick={() => open("blinds")}>
                    <Pencil />
                    Edit blinds
                  </button>
                  <button
                    disabled={disabled || !l.last_edit}
                    onClick={() => open("undo")}
                  >
                    <Undo2 />
                    Reverse last edit
                  </button>
                </div>
                <button
                  disabled={disabled || !!l.pot}
                  className="end"
                  onClick={() => open("close")}
                >
                  End session
                  <ArrowRight />
                </button>
                {!!l.pot && (
                  <small>Pay out the pot before ending the session.</small>
                )}
              </section>
            )}
            <section className="panel activity">
              <div className="row">
                <h2>Activity</h2>
                <History size={20} />
              </div>
              {t.activity.map((a) => (
                <div className="entry" key={a.revision}>
                  <span>{a.summary}</span>
                  <small>
                    {new Date(a.recorded).toLocaleTimeString([], {
                      hour: "numeric",
                      minute: "2-digit",
                    })}
                  </small>
                </div>
              ))}
              {t.activity.length < 40 && (
                <div className="entry">
                  Table opened with {fmt(t.buy_in!)}
                  {suffix}
                </div>
              )}
            </section>
          </div>
        </>
      )}
    </>
  );
}

function App() {
  const [page, setPage] = useState(location.hash.slice(1));
  const reviewing =
    page === "research" ||
    page === "analytics" ||
    page === "practice" ||
    page === "review" ||
    page.startsWith("review/");
  const [tables, setTables] = useState<Info[]>([]);
  const [table, setTable] = useState<Table>();
  const [modal, setModal] = useState<{ kind: Modal; table?: Table }>();
  const [online, setOnline] = useState<boolean>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const saving = useRef(false),
    sequence = useRef(0),
    ready = useRef(false);
  const refresh = useCallback(async () => {
    if (saving.current) return;
    const seq = ++sequence.current;
    try {
      if (!ready.current || !page) {
        const list = await request<Info[]>("tables");
        if (seq !== sequence.current) return;
        ready.current = true;
        setTables(list);
      }
      if (page && !reviewing) {
        const latest = await request<Table>(
          "tables/" + encodeURIComponent(page),
        );
        if (seq !== sequence.current) return;
        setTable(latest);
      }
      setOnline(true);
    } catch (e) {
      if (seq !== sequence.current) return;
      if (e instanceof ApiError && e.status < 500) {
        setError(e.message);
        setOnline(true);
      } else setOnline(false);
    }
  }, [page, reviewing]);
  useEffect(() => {
    const change = () => {
      sequence.current++;
      setPage(location.hash.slice(1));
      setModal(undefined);
      setError("");
      setTable(undefined);
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  useEffect(() => {
    let active = true,
      timer = 0;
    async function loop() {
      if (!document.hidden) await refresh();
      if (active && !reviewing)
        timer = window.setTimeout(loop, page ? 2000 : 8000);
    }
    loop();
    const resume = () => {
      if (!document.hidden) refresh();
    };
    window.addEventListener("online", resume);
    document.addEventListener("visibilitychange", resume);
    return () => {
      active = false;
      clearTimeout(timer);
      window.removeEventListener("online", resume);
      document.removeEventListener("visibilitychange", resume);
    };
  }, [page, refresh, reviewing]);
  const open: Open = (kind) => {
    setError("");
    setModal({ kind, table });
  };
  const retry = useRef<{ signature: string; key: string } | null>(null);
  async function submit(value: Operation | Create | Join) {
    if (saving.current) return;
    saving.current = true;
    setBusy(true);
    setError("");
    const seq = ++sequence.current;
    const current = modal?.table ?? table;
    try {
      let result: Table;
      if ("kind" in value && current) {
        const signature = JSON.stringify([current.id, current.revision, value]);
        if (retry.current?.signature !== signature)
          retry.current = { signature, key: key() };
        result = await request<Table>("tables/" + current.id + "/events", {
          operation: value,
          key: retry.current.key,
          expected: current.revision,
        });
      } else if ("name" in value) {
        result = await request<Table>(
          "code" in value ? "join" : "tables",
          value,
        );
      } else return;
      if (seq !== sequence.current) return;
      retry.current = null;
      setOnline(true);
      setModal(undefined);
      setTable(result);
      if (page !== result.id) location.hash = result.id;
    } catch (e) {
      if (seq !== sequence.current) return;
      if (e instanceof ApiError) {
        setError(e.message);
        if (e.status === 409 && page) setModal(undefined);
      } else {
        setError("Connection lost. Check the table before retrying.");
        setOnline(false);
      }
    } finally {
      saving.current = false;
      setBusy(false);
    }
  }
  const disabled = busy || !online;
  return (
    <>
      <header>
        <div className="wrap bar">
          <a className="brand" href="#">
            <Spade fill="currentColor" />
            PokerNight
          </a>
          <div className="status" role="status">
            {online === false ? (
              <WifiOff size={16} />
            ) : (
              <i className={online ? "on" : ""} />
            )}
            {busy
              ? "Saving…"
              : online === undefined
                ? "Connecting"
                : online
                  ? "Connected"
                  : "Reconnecting"}
          </div>
        </div>
      </header>
      <main className="wrap">
        {page && (
          <a href="#" className="back">
            <ArrowLeft /> All sessions
          </a>
        )}
        {error && !modal && <div role="alert">{error}</div>}
        {online === false && (
          <p className="offline">
            Unable to sync. Changes are paused until you reconnect.
          </p>
        )}
        {page === "research" ? (
          <Research />
        ) : page === "analytics" ? (
          online && <Analytics />
        ) : page === "practice" ? (
          online && <Practice />
        ) : reviewing ? (
          online && <Reviews key={page} page={page} />
        ) : page ? (
          table ? (
            <Live table={table} open={open} send={submit} disabled={disabled} />
          ) : (
            !error && <p>Connecting to table…</p>
          )
        ) : (
          <Lobby tables={tables} open={open} disabled={disabled} />
        )}
        {modal && (
          <Form
            kind={modal.kind}
            table={modal.table}
            submit={submit}
            cancel={() => {
              setModal(undefined);
              setError("");
            }}
            busy={busy}
            offline={online === false}
            error={error}
          />
        )}
      </main>
      {!page && (
        <footer className="wrap">
          <LayoutGrid size={15} /> PokerNight <span>·</span> v1.0.0
        </footer>
      )}
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
