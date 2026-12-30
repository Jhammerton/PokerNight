import { readFileSync, writeFileSync } from "node:fs";
import { recognize, scan } from "../web/src/vision.ts";
const folder =
  process.argv.slice(2).find((arg) => !arg.startsWith("--")) ?? "runs/vision";
const neural = process.argv.includes("--neural");
const json = (path) => JSON.parse(readFileSync(path, "utf8"));
const manifest = json(folder + "/manifest.json"),
  templates = json("web/src/glyphs.json");
const model = neural ? json("web/src/vision-model.json") : null;
const rows = manifest.map((scene) => {
  const gray = readFileSync(folder + "/" + scene.file);
  const predictions = model
    ? scan(gray, scene.width, scene.height, model)
    : recognize(gray, scene.width, scene.height, templates);
  const seen = new Set();
  const observations = predictions.map((p) => {
    const match = scene.truth.findIndex(
      (t, i) =>
        !seen.has(i) &&
        t.cx >= p.x &&
        t.cx < p.x + p.w &&
        t.cy >= p.y &&
        t.cy < p.y + p.h,
    );
    if (match >= 0) seen.add(match);
    return {
      card: p.card,
      score: p.score,
      correct: match >= 0 && scene.truth[match].card === p.card,
    };
  });
  return { ...scene, observations };
});
const cuts = neural
  ? [0, 0.5, 0.8, 0.9, 0.97, 0.995, 1.01]
  : [0, 0.45, 0.55, 0.65, 0.75, 0.85, 1.01];
const bucket = (score) => cuts.findIndex((v, i) => i > 0 && score < v) - 1;
const calibration = rows
  .filter((r) => r.split === "calibration")
  .flatMap((r) => r.observations)
  .filter((p) => p.card);
const confidence = cuts.slice(1).map((_, i) => {
  const bin = calibration.filter((p) => bucket(p.score) === i);
  return (1 + bin.filter((p) => p.correct).length) / (2 + bin.length);
});
function metrics(rows) {
  const cards = rows.reduce((n, r) => n + r.truth.length, 0);
  const predicted = rows.flatMap((r) => r.observations).filter((p) => p.card);
  const correct = predicted.filter((p) => p.correct).length;
  const exact = rows.filter(
    (r) =>
      r.truth.length === r.observations.length &&
      r.observations.every((p, i) => p.correct && p.card === r.truth[i].card),
  ).length;
  let ece = 0;
  for (let i = 0; i < confidence.length; i++) {
    const bin = predicted.filter((p) => bucket(p.score) === i);
    ece += Math.abs(
      bin.filter((p) => p.correct).length - bin.length * confidence[i],
    );
  }
  return {
    scenes: rows.length,
    cards,
    predicted: predicted.length,
    correct,
    exact,
    precision: correct / (predicted.length || 1),
    recall: correct / cards,
    exact_hand_accuracy: exact / rows.length,
    expected_calibration_error: ece / (predicted.length || 1),
  };
}
const tests = rows.filter((r) => r.split === "test");
const result = {
  calibration_scenes: rows.length - tests.length,
  held_out_decks: [...new Set(tests.map((r) => r.deck))],
  all: metrics(tests),
  conditions: Object.fromEntries(
    ["clear", "glare", "occlusion"].map((c) => [
      c,
      metrics(tests.filter((r) => r.condition === c)),
    ]),
  ),
  by_card: Object.fromEntries(
    [...new Set(tests.flatMap((r) => r.truth.map((t) => t.card)))]
      .sort()
      .map((card) => {
        const truth = tests
          .flatMap((r) => r.truth)
          .filter((t) => t.card === card).length;
        const preds = tests
            .flatMap((r) => r.observations)
            .filter((t) => t.card === card),
          hits = preds.filter((t) => t.correct).length;
        return [
          card,
          {
            truth,
            predictions: preds.length,
            correct: hits,
            precision: preds.length ? hits / preds.length : null,
            recall: truth ? hits / truth : null,
          },
        ];
      }),
  ),
};
writeFileSync(
  neural ? "web/src/neural-confidence.json" : "web/src/vision-confidence.json",
  JSON.stringify({
    cuts,
    confidence,
    support: confidence.map(
      (_, i) => calibration.filter((p) => bucket(p.score) === i).length,
    ),
  }) + "\n",
);
writeFileSync(
  neural
    ? "experiments/neural-results.json"
    : "experiments/vision-results.json",
  JSON.stringify(result, null, 2) + "\n",
);
console.log(result.all, result.conditions);
