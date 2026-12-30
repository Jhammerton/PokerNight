import { useEffect, useRef, useState } from "react";
import { Camera, Plus, X, ArrowUp, Trash2 } from "lucide-react";
import { recognize, type Detection } from "./vision";
import glyphs from "./glyphs.json";
import calibration from "./vision-confidence.json";
import "./photo.css";

type Props = {
  names: string[];
  values: string[];
  apply: (index: number, cards: string) => void;
  disabled: boolean;
};
type Candidate = {
  box: number | null;
  key: number;
  card: string;
  confidence: number | null;
};
const labels = "23456789TJQKA",
  suits = "cdhs";
const options = Array.from(labels).flatMap((r) =>
  Array.from(suits, (s) => r + s),
);
const symbol = (s: string) => ({ c: "♣", d: "♦", h: "♥", s: "♠" })[s] ?? "";
const display = (code: string) => code[0].replace("T", "10") + symbol(code[1]);

export function PhotoImport({ names, values, apply, disabled }: Props) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        className="secondary"
        disabled={disabled}
        onClick={() => setOpen(true)}
      >
        <Camera />
        Read cards from photo
      </button>
      {open && (
        <PhotoDialog
          names={names}
          values={values}
          apply={apply}
          close={() => setOpen(false)}
        />
      )}
    </>
  );
}
function PhotoDialog({
  names,
  values,
  apply,
  close,
}: Omit<Props, "disabled"> & { close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null),
    camera = useRef<HTMLInputElement>(null),
    preview = useRef<HTMLCanvasElement>(null),
    request = useRef(0),
    serial = useRef(0);
  const [rows, setRows] = useState<Candidate[]>([]),
    [destination, setDestination] = useState(0);
  const [loaded, setLoaded] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  useEffect(() => {
    dialog.current?.showModal();
    return () => {
      request.current++;
    };
  }, []);
  function readSelection(input: HTMLInputElement) {
    const photo = input.files?.[0];
    input.value = "";
    if (photo) read(photo);
  }
  async function read(source: Blob | Promise<Blob>) {
    const token = ++request.current;
    setBusy(true);
    setLoaded(false);
    setError("");
    setRows([]);
    let bitmap: ImageBitmap | undefined;
    try {
      const blob = await source;
      if (
        ![
          "image/jpeg",
          "image/png",
          "image/webp",
          "image/heic",
          "image/heif",
        ].includes(blob.type) ||
        blob.size > 12 * 1024 * 1024
      )
        throw Error("Choose a JPEG, PNG or WebP image up to 12 MB.");
      bitmap = await createImageBitmap(blob);
      if (request.current !== token) return;
      const scale = Math.min(1, 1200 / Math.max(bitmap.width, bitmap.height));
      const canvas = preview.current!,
        w = (canvas.width = Math.max(1, Math.round(bitmap.width * scale))),
        h = (canvas.height = Math.max(1, Math.round(bitmap.height * scale)));
      const ctx = canvas.getContext("2d", { willReadFrequently: true })!;
      ctx.drawImage(bitmap, 0, 0, w, h);
      const rgba = ctx.getImageData(0, 0, w, h).data,
        gray = new Uint8Array(w * h);
      for (let i = 0; i < gray.length; i++)
        gray[i] = Math.round(
          (299 * rgba[i * 4] + 587 * rgba[i * 4 + 1] + 114 * rgba[i * 4 + 2]) /
            1000,
        );
      const boxes = recognize(gray, w, h, glyphs);
      boxes.forEach((p, i) => outline(ctx, p, i + 1));
      setRows(
        boxes.map((p, index) => {
          const bin =
            calibration.cuts.findIndex((v, i) => i > 0 && p.score < v) - 1;
          return {
            box: index + 1,
            key: ++serial.current,
            card: p.card,
            confidence:
              p.card && calibration.support[bin]
                ? calibration.confidence[bin]
                : null,
          };
        }),
      );
      setLoaded(true);
      if (!boxes.length)
        setError(
          "No separate card faces found. Add cards below or choose another photo.",
        );
    } catch (e) {
      if (token === request.current)
        setError(
          e instanceof Error && e.message.includes("Choose")
            ? e.message
            : "Could not read this image. Try a JPEG or enter cards manually.",
        );
    } finally {
      bitmap?.close();
      if (token === request.current) setBusy(false);
    }
  }
  const others = values
    .filter((_, i) => i !== destination)
    .join(" ")
    .trim()
    .toLowerCase()
    .split(/\s+/);
  const duplicates = rows.some(
    (r, i) =>
      r.card &&
      (others.includes(r.card.toLowerCase()) ||
        rows.slice(0, i).some((q) => q.card === r.card)),
  );
  const countOK =
    destination === names.length - 1
      ? [3, 4, 5].includes(rows.length)
      : rows.length === 2;
  const valid =
    loaded &&
    !busy &&
    countOK &&
    !duplicates &&
    rows.every((r) => options.includes(r.card));
  return (
    <dialog
      className="photoDialog"
      ref={dialog}
      aria-labelledby="photoTitle"
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
    >
      <div className="row">
        <h2 id="photoTitle">Read a card photo</h2>
        <button
          type="button"
          className="icon"
          aria-label="Close photo import"
          onClick={close}
        >
          <X />
        </button>
      </div>
      <p>
        Use one row of upright, separated cards on a darker surface. The photo
        stays on this device.
      </p>
      <input
        hidden
        ref={camera}
        type="file"
        accept="image/*"
        capture="environment"
        aria-label="Rear camera"
        onChange={(event) => readSelection(event.currentTarget)}
      />
      <button
        type="button"
        className="primary"
        onClick={() => camera.current?.click()}
      >
        <Camera />
        {loaded ? "Retake photo" : "Take photo"}
      </button>
      <label>
        Choose photo
        <input
          aria-label="Choose card photo"
          type="file"
          accept="image/jpeg,image/png,image/webp"
          onChange={(event) => readSelection(event.currentTarget)}
        />
      </label>
      <button
        className="secondary"
        type="button"
        onClick={() => read(fetch("/sample-cards.jpg").then((r) => r.blob()))}
      >
        Try sample photo
      </button>
      <canvas
        ref={preview}
        hidden={!loaded}
        aria-label="Photo with numbered card detections"
      />
      {busy && <small role="status">Reading card corners…</small>}
      {error && <p role="status">{error}</p>}
      {loaded && (
        <>
          <label>
            Place cards in
            <select
              value={destination}
              onChange={(e) => setDestination(Number(e.target.value))}
            >
              {names.map((n, i) => (
                <option key={n} value={i}>
                  {n}
                </option>
              ))}
            </select>
          </label>
          <small>
            Check each label and the deal order. Percentages estimate accuracy
            on synthetic images.
          </small>
          {rows.map((r, i) => (
            <div className="photoRow" key={r.key}>
              <label>
                {r.box === null ? "Added" : "Box " + r.box}
                <select
                  aria-label={"Card " + (i + 1)}
                  value={r.card}
                  onChange={(e) =>
                    setRows(
                      rows.map((q) =>
                        q.key === r.key
                          ? { ...q, card: e.target.value, confidence: null }
                          : q,
                      ),
                    )
                  }
                >
                  <option value="">Choose card</option>
                  {options.map((code) => (
                    <option value={code} key={code}>
                      {display(code)}
                    </option>
                  ))}
                </select>
              </label>
              <small>
                {r.confidence === null
                  ? "Review"
                  : Math.round(100 * r.confidence) + "%"}
              </small>
              <button
                type="button"
                className="icon"
                aria-label={"Move card " + (i + 1) + " earlier"}
                disabled={i === 0}
                onClick={() => {
                  const next = [...rows];
                  [next[i - 1], next[i]] = [next[i], next[i - 1]];
                  setRows(next);
                }}
              >
                <ArrowUp />
              </button>
              <button
                type="button"
                className="icon"
                aria-label={"Remove card " + (i + 1)}
                onClick={() => setRows(rows.filter((q) => q.key !== r.key))}
              >
                <Trash2 />
              </button>
            </div>
          ))}
          <button
            type="button"
            className="secondary"
            disabled={rows.length >= 12}
            onClick={() =>
              setRows([
                ...rows,
                {
                  box: null,
                  key: ++serial.current,
                  card: "",
                  confidence: null,
                },
              ])
            }
          >
            <Plus />
            Add missing card
          </button>
          {duplicates && (
            <p role="alert">
              Duplicate card. Check these labels and the other holdings.
            </p>
          )}
          {!countOK && (
            <small>
              {destination === names.length - 1
                ? "Select three, four or five board cards."
                : "Select two hole cards."}
            </small>
          )}
          <button
            type="button"
            disabled={!valid}
            className="primary"
            onClick={() => {
              apply(destination, rows.map((r) => r.card).join(" "));
              close();
            }}
          >
            Confirm {names[destination].toLowerCase()}
            {values[destination]?.trim() ? " · replace" : ""}
          </button>
        </>
      )}
    </dialog>
  );
}
function outline(ctx: CanvasRenderingContext2D, p: Detection, n: number) {
  const unit = Math.max(15, Math.round(ctx.canvas.width * 0.032));
  ctx.strokeStyle = "#1ce5ab";
  ctx.lineWidth = Math.max(2, unit / 9);
  ctx.strokeRect(p.x, p.y, p.w, p.h);
  ctx.fillStyle = "#12493e";
  ctx.fillRect(p.x + p.w - unit, p.y, unit, unit);
  ctx.fillStyle = "white";
  ctx.font = `bold ${Math.floor(unit * 0.75)}px sans-serif`;
  ctx.fillText(String(n), p.x + p.w - unit + 2, p.y + unit * 0.8);
}
