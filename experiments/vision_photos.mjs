import { readFileSync, writeFileSync } from "node:fs";
import { recognize, scan } from "../web/src/vision.ts";

const folder = process.argv[2] ?? "runs/physical";
const json = (path) => JSON.parse(readFileSync(path, "utf8"));
const model = json("web/src/vision-model.json");
const templates = json("web/src/glyphs.json");
const photos = json(folder + "/photos.json");

const rows = photos.map(({ file, width, height, card }) => {
  const pixels = readFileSync(folder + "/" + file);
  return {
    card,
    baseline: recognize(pixels, width, height, templates).map((r) => r.card),
    neural: scan(pixels, width, height, model).map((r) => r.card),
  };
});
const singles = rows.filter((r) => r.card.length === 2);
const scenes = rows.filter((r) => r.card.length > 2);
const results = { photos: singles.length, scenes: scenes.length };
for (const method of ["baseline", "neural"]) {
  const correct = singles.filter(
    (r) => r[method].length === 1 && r[method][0] === r.card,
  ).length;
  const predicted = singles.filter(
    (r) => r[method].length === 1 && r[method][0],
  ).length;
  const labels = scenes.flatMap((r) => r.card.split(" "));
  const hits = scenes.reduce(
    (n, r) => n + r.card.split(" ").filter((c) => r[method].includes(c)).length,
    0,
  );
  const exactScenes = scenes.filter(
    (r) =>
      [...r[method]].sort().join(" ") === r.card.split(" ").sort().join(" "),
  ).length;
  results[method] = {
    correct,
    predicted,
    exact: correct / singles.length,
    sceneCards: labels.length,
    hits,
    exactScenes,
  };
}
console.log(results);
writeFileSync(
  "experiments/physical-results.json",
  JSON.stringify({ ...results, rows }, null, 2) + "\n",
);
