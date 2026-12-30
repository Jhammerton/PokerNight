import { useEffect, useRef, useState, type ReactNode } from "react";
import { X } from "lucide-react";
import {
  fmt,
  key,
  type Table,
  type Operation,
  type Create,
  type Join,
} from "./api";

export type Modal =
  | "create"
  | "join"
  | "contribute"
  | "award"
  | "buy"
  | "cash"
  | "blinds"
  | "undo"
  | "close";
const titles: Record<Modal, string> = {
  create: "Start a table",
  join: "Join a table",
  contribute: "Add to pot",
  award: "Pay out pot",
  buy: "Buy-in or rebuy",
  cash: "Cash out",
  blinds: "Edit blinds",
  undo: "Reverse last edit",
  close: "End session",
};
type Props = {
  kind: Modal;
  table?: Table;
  cancel: () => void;
  submit: (body: Operation | Create | Join) => void;
  busy: boolean;
  offline: boolean;
  error: string;
};
function NumberField({
  name,
  title,
  value,
  min = 1,
  max = 1000000000,
}: {
  name: string;
  title: string;
  value?: number;
  min?: number;
  max?: number;
}) {
  return (
    <label>
      {title}
      <input
        name={name}
        type="number"
        min={min}
        max={max}
        step="1"
        inputMode="numeric"
        defaultValue={value}
        required={min > 0}
        placeholder="0"
      />
    </label>
  );
}
function Payout({ table }: { table: Table }) {
  const ledger = table.ledger!;
  const [split, setSplit] = useState(false);
  const [paid, setPaid] = useState(0);
  return (
    <>
      <p>
        Distribute <b>{fmt(ledger.pot)} chips</b> from hand {ledger.hands + 1}.
      </p>
      <div className="segments">
        <button
          type="button"
          aria-pressed={!split}
          onClick={() => setSplit(false)}
        >
          One winner
        </button>
        <button
          type="button"
          aria-pressed={split}
          onClick={() => {
            setSplit(true);
            setPaid(0);
          }}
        >
          Split pot
        </button>
      </div>
      {split ? (
        <div
          className="stack"
          onInput={(e) =>
            setPaid(
              Array.from(e.currentTarget.querySelectorAll("input")).reduce(
                (a, b) => a + Number(b.value),
                0,
              ),
            )
          }
        >
          {ledger.players.map((p) => (
            <NumberField
              key={p.id}
              name={p.id}
              title={p.name}
              min={0}
              max={ledger.pot}
            />
          ))}
          <small>{fmt(ledger.pot - paid)} chips remaining</small>
        </div>
      ) : (
        <Seats table={table} title="Winner" />
      )}
    </>
  );
}
function Seats({ table, title }: { table: Table; title: string }) {
  return (
    <label>
      {title}
      <select name="player" required>
        {table.ledger!.players.map((p) => (
          <option value={p.id} key={p.id}>
            {p.name} · {fmt(p.stack)}
          </option>
        ))}
      </select>
    </label>
  );
}

export function Form({
  kind,
  table,
  busy,
  offline,
  cancel,
  error,
  submit,
}: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [createKey] = useState(key);
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  const ledger = table?.ledger;
  const playerField = (
    <label>
      Your name
      <input
        name="name"
        required
        maxLength={32}
        autoComplete="given-name"
        placeholder="Player name"
      />
    </label>
  );
  const blinds = (
    <div className="pair">
      <NumberField
        name="small"
        title="Small blind"
        value={ledger?.blinds.small ?? 1}
      />
      <NumberField
        name="big"
        title="Big blind"
        value={ledger?.blinds.big ?? 2}
      />
    </div>
  );
  let fields: ReactNode;
  switch (kind) {
    case "create":
      fields = (
        <>
          <label>
            Table name
            <input
              name="title"
              maxLength={32}
              defaultValue="Friday Night"
              required
            />
          </label>
          {playerField}
          <NumberField
            name="buy_in"
            title="Starting chips per player"
            value={200}
          />
          {blinds}
          <small>
            Each approved player starts with this buy-in. You can record rebuys
            later.
          </small>
        </>
      );
      break;
    case "join":
      fields = (
        <>
          <label>
            Table code
            <input
              name="code"
              className="codeInput"
              autoCapitalize="characters"
              autoComplete="off"
              placeholder="ABC123"
              required
              minLength={6}
              maxLength={6}
            />
          </label>
          {playerField}
          <small>
            The host will approve your seat before you can see the table.
          </small>
        </>
      );
      break;
    case "award":
      fields = <Payout table={table!} />;
      break;
    case "blinds":
      fields = blinds;
      break;
    case "undo":
      fields = (
        <p>
          Reverse the latest ledger edit? The correction stays in your session
          history.
          <strong className="editLine">
            {
              table?.activity.find((e) => e.revision === ledger?.last_edit)
                ?.summary
            }
          </strong>
        </p>
      );
      break;
    case "close":
      fields = (
        <p>
          This cashes out every remaining stack and saves the final results. You
          cannot reopen a finished session.
        </p>
      );
      break;
    default:
      fields = (
        <>
          <Seats table={table!} title="Player" />
          <NumberField
            name="amount"
            title="Chips"
            value={kind === "buy" ? (table?.buy_in ?? undefined) : undefined}
          />
        </>
      );
  }
  function send(data: FormData) {
    const read = (k: string) => String(data.get(k) ?? "").trim();
    const name = read("name");
    const player = read("player");
    const blinds = { small: Number(read("small")), big: Number(read("big")) };
    switch (kind) {
      case "create":
        return submit({
          title: read("title"),
          name,
          buy_in: Number(read("buy_in")),
          blinds,
          key: createKey,
        });
      case "join":
        return submit({ name, code: read("code") });
      case "blinds":
        return submit({ kind, blinds });
      case "close":
        return submit({ kind });
      case "undo":
        return submit({ kind, target: ledger!.last_edit! });
      case "award":
        return submit({
          kind,
          shares: player
            ? [{ player, amount: ledger!.pot }]
            : ledger!.players
                .map((p) => ({ player: p.id, amount: Number(read(p.id)) }))
                .filter((s) => s.amount > 0),
        });
      default:
        return submit({ kind, player, amount: Number(read("amount")) });
    }
  }
  return (
    <dialog
      ref={dialog}
      aria-labelledby="modal-title"
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) cancel();
      }}
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(new FormData(e.currentTarget));
        }}
      >
        <div className="row">
          <h2 id="modal-title">{titles[kind]}</h2>
          <button
            type="button"
            className="icon"
            aria-label="Cancel"
            onClick={cancel}
            disabled={busy}
          >
            <X />
          </button>
        </div>
        <fieldset className="stack" disabled={busy}>
          {fields}
        </fieldset>
        {error && <div role="alert">{error}</div>}
        <button
          className={kind === "close" ? "danger" : "primary"}
          disabled={busy || offline}
        >
          {offline
            ? "Waiting for connection…"
            : busy
              ? "Saving…"
              : kind === "join"
                ? "Request seat"
                : kind === "blinds"
                  ? "Save blinds"
                  : kind === "close"
                    ? "End and cash out"
                    : titles[kind]}
        </button>
      </form>
    </dialog>
  );
}
