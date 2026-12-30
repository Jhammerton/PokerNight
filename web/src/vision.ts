/** Locate card faces and normalize indices for neural or baseline classification. */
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
  corners?: Point[];
}
type Point = { x: number; y: number };
const distance = (a: Point, b: Point) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

// Estimate a card quadrilateral using the longest diagonal and its two opposite extrema.
function outline(indices: Int32Array, width: number, centre: Point) {
  function extreme(score: (p: Point) => number) {
    let best = centre,
      max = -Infinity;
    for (const index of indices) {
      const p = { x: index % width, y: Math.floor(index / width) };
      const value = score(p);
      if (value > max) {
        max = value;
        best = p;
      }
    }
    return best;
  }
  const a = extreme((p) => distance(p, centre));
  const c = extreme((p) => distance(p, a));
  const cross = (p: Point) =>
    (p.x - a.x) * (c.y - a.y) - (p.y - a.y) * (c.x - a.x);
  const b = extreme(cross),
    d = extreme((p) => -cross(p));
  const points = [a, b, c, d];
  if (distance(a, b) + distance(c, d) > distance(b, c) + distance(d, a))
    return [b, c, d, a];
  return points;
}
const W = 16,
  H = 20;

function faces(
  gray: Uint8Array,
  width: number,
  height: number,
  printed = false,
): Face[] {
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
    if (
      w < 30 ||
      h < 48 ||
      w / h < 0.41 ||
      w / h > (printed ? 2.1 : 1.06) ||
      n / (w * h) < (printed ? 0.25 : 0.55)
    )
      continue;
    const cx = sx / n,
      cy = sy / n;
    const angle =
      Math.atan2(
        2 * (sxy / n - cx * cy),
        syy / n - cy * cy - (sxx / n - cx * cx),
      ) / 2;
    if (Math.abs(angle) > 0.45 && !printed) continue;
    const face: Face = { x: minX, y: minY, w, h, cx, cy, angle };
    if (printed && (Math.abs(angle) > 0.19 || w > h)) {
      face.corners = outline(queue.subarray(0, n), width, { x: cx, y: cy });
    }
    result.push(face);
  }
  const outer = printed
    ? result
        .sort((a, b) => b.w * b.h - a.w * a.h)
        .slice(0, 60)
        .filter(
          (face, i, all) =>
            !all
              .slice(0, i)
              .some(
                (p) =>
                  face.cx >= p.x &&
                  face.cx < p.x + p.w &&
                  face.cy >= p.y &&
                  face.cy < p.y + p.h,
              ),
        )
    : result;
  return outer.sort((a, b) => a.x - b.x).slice(0, 12);
}

// Fit the two leading edges from the paper outline, independent of the picture in the middle.
function printedCorner(
  gray: Uint8Array,
  width: number,
  face: Face,
  reverse = false,
) {
  const { x, y, w, h } = face;
  const pixel = (u: number, v: number) => {
    if (u < 0 || u >= w || v < 0 || v >= h) return 0;
    return gray[
      (y + (reverse ? h - 1 - v : v)) * width + x + (reverse ? w - 1 - u : u)
    ];
  };
  function edge(vertical: boolean) {
    const length = vertical ? h : w;
    const offsets = [];
    for (let i = 0; i < length; i++) {
      let j = 0;
      while (
        j < (vertical ? w : h) &&
        pixel(vertical ? j : i, vertical ? i : j) < 175
      )
        j++;
      if (j < (vertical ? w : h)) offsets.push({ i, j });
    }
    const a = offsets[Math.floor(offsets.length * 0.32)];
    const b = offsets[Math.floor(offsets.length * 0.68)];
    const slope = (b.j - a.j) / (b.i - a.i);
    return { slope, intercept: a.j - slope * a.i };
  }
  if (face.corners) {
    const points = face.corners;
    const i = reverse ? 2 : 0;
    const origin = points[i],
      across = points[i + 1],
      down = points[(i + 3) % 4];
    const patch = new Uint8Array(32 * 48);
    for (let row = 0; row < 48; row++)
      for (let col = 0; col < 32; col++) {
        const u = 0.003 + col * 0.0053,
          v = 0.01 + row * 0.0067;
        const px = Math.round(
          origin.x + u * (across.x - origin.x) + v * (down.x - origin.x),
        );
        const py = Math.round(
          origin.y + u * (across.y - origin.y) + v * (down.y - origin.y),
        );
        patch[row * 32 + col] = gray[py * width + px];
      }
    return thresholdCorner(patch);
  }
  const left = edge(true),
    top = edge(false);
  const ox =
    (left.intercept + left.slope * top.intercept) /
    (1 - left.slope * top.slope);
  const oy = top.intercept + top.slope * ox;
  const mask = new Uint8Array(32 * 48);
  const scale = h / (1 + Math.abs(top.slope) * 0.68);
  for (let row = 0; row < 48; row++)
    for (let col = 0; col < 32; col++) {
      const u = (0.013 + col * 0.0033) * scale,
        v = (0.019 + row * 0.0067) * scale;
      mask[row * 32 + col] = pixel(
        Math.round(ox + u + left.slope * v),
        Math.round(oy + v + top.slope * u),
      );
    }
  return thresholdCorner(mask);
}

function thresholdCorner(mask: Uint8Array) {
  const tones = mask.slice().sort();
  const threshold =
    tones[1300] - Math.max(20, (tones[1300] - tones[80]) * 0.45);
  return mask.map((v) => Number(v < threshold));
}

function corner(gray: Uint8Array, width: number, face: Face, adaptive = false) {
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
      mask[y * 32 + x] = at(u, v);
    }
  if (!adaptive) return mask.map((v) => Number(v < 145));
  // Estimate the local paper and ink tones even under uneven illumination.
  const tones = mask.slice().sort();
  const paper = tones[Math.floor(tones.length * 0.85)];
  const ink = tones[Math.floor(tones.length * 0.04)];
  const threshold = paper - Math.max(16, (paper - ink) * 0.42);
  return mask.map((v, i) =>
    Number(v < threshold && i % 32 < 25 && i < 32 * 42),
  );
}

function glyphs(mask: Uint8Array, separateTouching = false): string[] {
  const bands: [number, number][] = [];
  for (let y = 0; y < 48; y++) {
    let ink = 0;
    for (let x = 0; x < 32; x++) ink += mask[y * 32 + x];
    if (ink < 1 || ink > 30) continue;
    // A descender can end one row above a suit without a blank line in between.
    const detached =
      separateTouching &&
      y > 0 &&
      !mask
        .subarray(y * 32, (y + 1) * 32)
        .some((bit, x) => bit && mask[(y - 1) * 32 + x] === 1);
    if (!detached && bands.length && bands[bands.length - 1][1] === y - 1)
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

interface DenseLayer {
  scale: number;
  weights: number[][];
  bias: number[];
}
interface Network {
  labels: string;
  layers: DenseLayer[];
}

function dense(layer: DenseLayer, input: number[]) {
  return layer.weights.map((row, i) => {
    let dot = 0;
    for (let j = 0; j < row.length; j++) dot += row[j] * input[j];
    return dot * layer.scale + layer.bias[i];
  });
}

function infer(model: Network, bits: string, labels: string) {
  const hidden = dense(model.layers[0], Array.from(bits, Number)).map((v) =>
    Math.max(0, v),
  );
  const logits = dense(model.layers[1], hidden);
  const scores = Array.from(labels, (c) => logits[model.labels.indexOf(c)]);
  const best = Math.max(...scores);
  const probability =
    1 / scores.reduce((sum, v) => sum + Math.exp(v - best), 0);
  return { label: labels[scores.indexOf(best)], probability };
}

export function scan(
  gray: Uint8Array,
  width: number,
  height: number,
  model: Network,
): Detection[] {
  if (width * height !== gray.length || gray.length > 1600000)
    throw new Error("Unsupported image size");
  // Normalize dim captures using a sampled bright percentile.
  const samples = [];
  for (let i = 0; i < gray.length; i += 37) samples.push(gray[i]);
  samples.sort((a, b) => a - b);
  const white = samples[Math.floor(samples.length * 0.97)];
  const pixels =
    white && white < 195
      ? gray.map((v) => Math.min(255, Math.round((v * 225) / white)))
      : gray;
  return faces(pixels, width, height, true).map((face) => {
    const { x, y, w, h } = face;
    const first = printedCorner(pixels, width, face);
    const second = printedCorner(pixels, width, face, true);
    const candidates = [first, second].filter(
      (mask) => !mask.slice(43 * 32).some(Boolean) && glyphs(mask).length === 2,
    );
    // Compact double-ended indices can be read from either end of the card.
    if (!candidates.length || !second.some(Boolean)) {
      candidates.splice(
        0,
        candidates.length,
        corner(pixels, width, face, true),
      );
    }
    let best = { x, y, w, h, card: "", score: 0 };
    for (const mask of candidates) {
      const parts = glyphs(mask);
      const [rank, suit] = parts.length === 1 ? glyphs(mask, true) : parts;
      if (!rank || !suit) continue;
      const r = infer(model, rank, "23456789TJQKA");
      const s = infer(model, suit, "cdhs");
      const score = r.probability * s.probability;
      if (score > best.score)
        best = { x, y, w, h, card: r.label + s.label, score };
    }
    return best;
  });
}
