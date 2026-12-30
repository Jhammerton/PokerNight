import type { components } from "./schema";
type Models = components["schemas"];
export type Table = Models["Snapshot"];
export type Info = Models["TableInfo"];
export type Operation = Models["Command"]["operation"];
export type Create = Models["Create"];
export type Join = Models["Join"];

// getRandomValues also works on an HTTP development server on a private LAN.
export function key() {
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 15) | 64;
  b[8] = (b[8] & 63) | 128;
  return Array.from(
    b,
    (x, i) =>
      ([4, 6, 8, 10].includes(i) ? "-" : "") + x.toString(16).padStart(2, "0"),
  ).join("");
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function request<T>(
  path: string,
  body?:
    | Models["PracticeCommand"]
    | Create
    | Join
    | Models["Command"]
    | Models["Submission"],
): Promise<T> {
  const res = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    headers: { "X-PokerNight": "1", "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(path === "reviews" ? 60000 : 9000),
  });
  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail;
    throw new ApiError(
      res.status,
      typeof detail === "string"
        ? detail
        : detail?.[0]?.msg?.replace("Value error, ", "") ||
            "Could not save changes. Please retry.",
    );
  }
  return res.json();
}

export const fmt = (n: number) => n.toLocaleString("en-US");
export const delta = (n: number) => (n > 0 ? "+" + fmt(n) : fmt(n));
