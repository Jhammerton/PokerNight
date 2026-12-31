export const colors = [
  "White",
  "Red",
  "Blue",
  "Green",
  "Black",
  "Purple",
  "Yellow",
  "Orange",
];
export const styles = {
  Compact: "Fewer chips while favoring small denominations.",
  Balanced: "A practical mix of small and large chips.",
  Deep: "More chips for frequent betting.",
};
export type Style = keyof typeof styles;
export type Chip = { color: string; value: number; stock: number };

export function validSet(set: Chip[]) {
  return (
    set.length > 0 &&
    set.length <= colors.length &&
    set.every(
      (c, i) =>
        c?.color === colors[i] &&
        Number.isInteger(c.value) &&
        c.value > 0 &&
        c.value <= 1e9 &&
        Number.isInteger(c.stock) &&
        c.stock >= 0 &&
        c.stock <= 9999,
    )
  );
}

function gcd(a: number, b: number): number {
  return b ? gcd(b, a % b) : a;
}

// Cap each stocked color by every cheaper color, including any that
// cannot supply even one chip per seat. Zero is allowed at the high end.
function stackLimits(set: Chip[], players: number) {
  const chips = set
    .filter((c) => c.stock > 0)
    .map((c) => ({ ...c, stock: Math.floor(c.stock / players) }))
    .sort((a, b) => a.value - b.value);
  for (const chip of chips) {
    for (const lower of chips) {
      if (lower.value >= chip.value) break;
      chip.stock = Math.min(chip.stock, Math.max(0, lower.stock - 1));
    }
  }
  return chips.filter((c) => c.stock > 0).reverse();
}

// Search large denominations first. Suffix capacity and divisibility rule
// out impossible branches before we try individual counts.
function search(
  chips: Chip[],
  target: number,
  preferred: number[],
  budget: { left: number },
  style: Style = "Balanced",
  usd = false,
  accept?: (counts: number[], score: number) => boolean,
) {
  const n = chips.length;
  const capacity = Array(n + 1).fill(0),
    divisor = Array(n + 1).fill(0);
  for (let i = n - 1; i >= 0; i--) {
    const { stock, value } = chips[i];
    capacity[i] = capacity[i + 1] + stock * value;
    divisor[i] = gcd(divisor[i + 1], value);
  }
  // Keep currency preferences ahead of the size tiebreaker.
  const weight =
    1 + chips.reduce((sum, c) => sum + (c.stock ** 2 + c.stock + 200), 0);
  const counts = Array<number>(n).fill(0);
  let best: number[] | undefined,
    cost = Infinity;
  function visit(i: number, left: number, score: number) {
    if (--budget.left < 0 || score >= cost || left > capacity[i]) return;
    if (i === n) {
      if (left !== 0) return;
      if (usd) {
        const ones = chips.reduce(
          (sum, c, j) => sum + (c.value === 100 ? counts[j] : 0),
          0,
        );
        score += weight * Math.max(0, ones - 3);
      }
      if (score < cost && (!accept || accept(counts, score))) {
        best = counts.slice();
        cost = score;
      }
      return;
    }
    if (left % divisor[i]) return;
    const { stock, value } = chips[i];
    let low = Math.max(0, Math.ceil((left - capacity[i + 1]) / value));
    // The stack search visits larger chips first. Blind payments are subsets
    // of a legal stack, so they do not have to follow its quantity rule.
    if (accept) {
      for (let j = 0; j < i; j++) {
        if (chips[j].value > value && counts[j] > 0)
          low = Math.max(low, counts[j] + 1);
      }
    }
    const high = Math.min(stock, Math.floor(left / value));
    if (low > high) return;
    const ideal = preferred[i] ?? 0;
    const pivot =
      style === "Compact"
        ? high
        : style === "Deep"
          ? low
          : Math.min(high, Math.max(low, ideal));
    for (let d = 0; d <= Math.max(pivot - low, high - pivot); d++) {
      for (const k of d ? [pivot - d, pivot + d] : [pivot]) {
        if (k < low || k > high) continue;
        counts[i] = k;
        // Compact minimizes bulk among stacks that meet the same constraints.
        // Balanced targets a descending mix. Deep maximizes physical chips.
        const penalty =
          style === "Compact"
            ? k
            : style === "Deep"
              ? stock - k
              : (k - ideal) ** 2;
        visit(i + 1, left - k * value, score + penalty);
        if (budget.left <= 0 || cost === 0 || (!accept && best)) return;
      }
    }
  }
  visit(0, target, 0);
  return best;
}

export function distribute(
  set: Chip[],
  players: number,
  buyIn: number,
  small: number,
  big: number,
  style: Style = "Balanced",
  usd = false,
) {
  const chips = stackLimits(set, players);
  const maximum = chips.reduce((sum, c) => sum + c.stock * c.value, 0);
  // Favor change for the blinds and progressively fewer large chips.
  const preferred = [14, 8, 6, 4];
  const goals = chips.map((c, i) =>
    Math.min(c.stock, preferred[chips.length - i - 1] ?? 0),
  );
  const budget = { left: 150000 };
  // Keep an exact fallback when no stack can post both blinds separately.
  // Share the work limit across all change checks for custom inventories.
  let fallback: number[] | undefined;
  let fallbackCost = Infinity;
  const payable = search(
    chips,
    buyIn,
    goals,
    budget,
    style,
    usd,
    (candidate, score) => {
      if (score < fallbackCost) {
        fallback = candidate.slice();
        fallbackCost = score;
      }
      const stacks = chips
        .map((c, i) => ({ ...c, stock: candidate[i] }))
        .filter((c) => c.stock);
      return [small, big].every((blind) => search(stacks, blind, [], budget));
    },
  );
  const counts = payable ?? fallback;
  if (!counts)
    return {
      maximum,
      error:
        budget.left <= 0
          ? "This set is too complex to search. Try fewer denominations."
          : "No identical stacks fit this buy-in with fewer chips at each higher value.",
    };
  const stacks = chips
    .map((c, i) => ({ ...c, stock: counts[i] }))
    .filter((c) => c.stock);
  const change = Boolean(payable);
  const rows = set
    .filter((c) => c.stock)
    .map((c) => {
      const each = stacks.find((s) => s.color === c.color)?.stock ?? 0;
      return {
        ...c,
        each,
        total: each * players,
        bank: c.stock - each * players,
      };
    });

  return {
    rows,
    change,
    count: counts.reduce((a, b) => a + b, 0),
  };
}
