/** Connected card faces, deskewed corner indices and binary glyph template matching. */
export interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}
export interface Detection extends Box {
  card: string;
  score: number;
}
export type Templates = Record<string, string[]>;
interface Face extends Box {
  cx: number;
  cy: number;
  angle: number;
}
const W = 16,
  H = 20;

function faces(gray: Uint8Array, width: number, height: number): Face[] {
  const seen = new Uint8Array(gray.length),
    queue = new Int32Array(gray.length);
  const result: Face[] = [];
  for (let start = 0; start < gray.length; start++) {
    if (seen[start] || gray[start] < 175) continue;
    let n = 1,
      head = 0,
      minX = width,
      maxX = 0,
      minY = height,
      maxY = 0;
    let sx = 0,
      sy = 0,
      sxx = 0,
      syy = 0,
      sxy = 0;
    queue[0] = start;
    seen[start] = 1;
    while (head < n) {
      const pos = queue[head++],
        x = pos % width,
        y = Math.floor(pos / width);
      sx += x;
      sy += y;
      sxx += x * x;
      syy += y * y;
      sxy += x * y;
      minX = Math.min(minX, x);
      maxX = Math.max(maxX, x);
      minY = Math.min(minY, y);
      maxY = Math.max(maxY, y);
      for (const next of [
        x > 0 ? pos - 1 : -1,
        x + 1 < width ? pos + 1 : -1,
        pos - width,
        pos + width,
      ]) {
        if (
          next >= 0 &&
          next < gray.length &&
          !seen[next] &&
          gray[next] >= 175
        ) {
          queue[n++] = next;
          seen[next] = 1;
        }
      }
    }
    const w = maxX - minX + 1,
      h = maxY - minY + 1;
    if (w < 30 || h < 48 || w / h < 0.41 || w / h > 1.06 || n / (w * h) < 0.55)
      continue;
    const cx = sx / n,
      cy = sy / n;
    const angle =
      Math.atan2(
        2 * (sxy / n - cx * cy),
        syy / n - cy * cy - (sxx / n - cx * cx),
      ) / 2;
    if (Math.abs(angle) > 0.45) continue;
    result.push({ x: minX, y: minY, w, h, cx, cy, angle });
  }
  return result.sort((a, b) => a.x - b.x).slice(0, 12);
}

function corner(gray: Uint8Array, width: number, face: Face) {
  const c = Math.cos(face.angle),
    s = Math.sin(face.angle);
  // Find the actual bounds along the card's axes using the light face near its centre lines.
  const at = (u: number, v: number) => {
    const x = Math.round(face.cx + c * u + s * v),
      y = Math.round(face.cy - s * u + c * v);
    return x < 0 || x >= width || y < 0 || y >= gray.length / width
      ? 0
      : gray[y * width + x];
  };
  function edge(axis: 0 | 1, dir: number) {
    const limit = Math.ceil(axis === 0 ? face.w * 0.7 : face.h * 0.7);
    for (let t = limit; t > 0; t--) {
      const x = face.cx + (axis === 0 ? c : s) * dir * t,
        y = face.cy + (axis === 0 ? -s : c) * dir * t;
      if (
        x < face.x ||
        x >= face.x + face.w ||
        y < face.y ||
        y >= face.y + face.h
      )
        continue;
      if (at(axis === 0 ? t * dir : 0, axis === 1 ? t * dir : 0) >= 175)
        return t * dir;
    }
    return 0;
  }
  const left = edge(0, -1),
    right = edge(0, 1),
    top = edge(1, -1),
    bottom = edge(1, 1);
  const mask = new Uint8Array(32 * 48);
  for (let y = 0; y < 48; y++)
    for (let x = 0; x < 32; x++) {
      const u = left + (right - left) * (0.02 + x * 0.012),
        v = top + (bottom - top) * (0.016 + y * 0.009);
      mask[y * 32 + x] = Number(at(u, v) < 145);
    }
  return mask;
}

function glyphs(mask: Uint8Array): string[] {
  const bands: [number, number][] = [];
  for (let y = 0; y < 48; y++) {
    let ink = 0;
    for (let x = 0; x < 32; x++) ink += mask[y * 32 + x];
    if (ink < 1 || ink > 30) continue;
    if (bands.length && bands[bands.length - 1][1] === y - 1)
      bands[bands.length - 1][1] = y;
    else bands.push([y, y]);
  }
  return bands
    .filter(([a, b]) => b - a >= 2)
    .slice(0, 2)
    .map(([a, b]) => {
      let left = 32,
        right = -1;
      for (let y = a; y <= b; y++)
        for (let x = 0; x < 32; x++)
          if (mask[y * 32 + x]) {
            left = Math.min(left, x);
            right = Math.max(right, x);
          }
      let bits = "";
      for (let y = 0; y < H; y++)
        for (let x = 0; x < W; x++) {
          const row = a + Math.floor(((y + 0.5) * (b - a + 1)) / H),
            col = left + Math.floor(((x + 0.5) * (right - left + 1)) / W);
          bits += mask[row * 32 + col];
        }
      return bits;
    });
}

function classify(bits: string, labels: string, templates: Templates) {
  const ranked = Array.from(labels, (label) => {
    let best = 0;
    for (const ref of templates[label]) {
      let overlap = 0,
        ink = 0;
      for (let i = 0; i < bits.length; i++) {
        if (bits[i] === "1") {
          ink++;
          if (ref[i] === "1") overlap++;
        }
        if (ref[i] === "1") ink++;
      }
      best = Math.max(best, (2 * overlap) / (ink || 1));
    }
    return { label, best };
  }).sort((a, b) => b.best - a.best);
  const first = ranked[0];
  return {
    label: first.label,
    score: first.best * Math.min(1, 0.55 + 2 * (first.best - ranked[1].best)),
  };
}

export function recognize(
  gray: Uint8Array,
  width: number,
  height: number,
  templates: Templates,
): Detection[] {
  if (width * height !== gray.length || gray.length > 1600000)
    throw new Error("Unsupported image size");
  return faces(gray, width, height).map((face) => {
    const [rank, suit] = glyphs(corner(gray, width, face));
    let card = "",
      score = 0;
    if (rank && suit) {
      const r = classify(rank, "23456789TJQKA", templates),
        s = classify(suit, "cdhs", templates);
      card = r.label + s.label;
      score = Math.min(r.score, s.score);
    }
    return { x: face.x, y: face.y, w: face.w, h: face.h, card, score };
  });
}
