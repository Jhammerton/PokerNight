import { fmt } from "./api";

const dollars = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});
export const display = (usd: boolean) =>
  usd ? (value: number) => dollars.format(value / 100) : fmt;
export const signed = (usd: boolean) => (value: number) =>
  (value > 0 ? "+" : "") + display(usd)(value);

// Convert a decimal input directly to integer cents without rounding sub-cent amounts.
export function units(raw: string, usd: boolean) {
  if (!usd) return Number(raw);
  if (!raw) return 0;
  if (!/^(?:\d+(?:\.\d{0,2})?|\.\d{1,2})$/.test(raw)) return NaN;
  const [whole, fraction = ""] = raw.split(".");
  return Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
}
