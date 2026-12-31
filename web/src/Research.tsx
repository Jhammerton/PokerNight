import { useState } from "react";
import { ArrowUpRight } from "lucide-react";
import "./portfolio.css";

const studies = [
  {
    name: "Strategy",
    title: "How does the adaptive AI fare?",
    method:
      "Each opponent played the adaptive AI on 960 deals, once in each seat. These three opponents were held out as standalone policies. Two also appeared in training mixtures.",
    metric: "Big blinds won per 100 hands",
    rows: [
      ["Minimum bet", 188.2],
      ["Maximum pressure", 117.8],
      ["Original network", 111.7],
    ],
    scale: 200,
    finding:
      "Across these matchups the adaptive AI earned 155.2 more big blinds per 100 hands than the original network. The paired 95% bootstrap interval ran from 114.0 to 194.9.",
    limit:
      "Removing opponent history reduced the average by only 2.7. The interval spans zero (−13.3 to 18.7), so the benefit of history remains uncertain.",
    source: "docs/adaptive.md",
  },
  {
    name: "Equity",
    title: "How many samples are enough?",
    method:
      "On one river, enumerating 990 possible holdings gave 70.5051% equity. Each row compares 100 independently seeded Monte Carlo estimates with that exact value.",
    metric: "Mean absolute error in percentage points",
    rows: [
      ["32 samples", 5.754],
      ["128 samples", 2.778],
      ["512 samples", 1.449],
      ["2,048 samples", 0.839],
    ],
    scale: 6,
    finding:
      "At 2,048 samples, average error fell below one percentage point. Median runtime grew from 3.70 to 177.44 ms.",
    limit:
      "Exact enumeration took just 75.81 ms on this river. Earlier streets have many more possible outcomes, so the tradeoff changes.",
    source: "experiments/reference/README.md",
  },
  {
    name: "Vision",
    title: "Can the camera read every card?",
    method:
      "The template matcher and neural pipeline processed the same 144 synthetic scenes. Recall measures the share of the 473 cards each system identified correctly.",
    metric: "Card recall (%)",
    rows: [
      ["Templates", 41.9],
      ["Neural model", 59.8],
    ],
    scale: 100,
    finding:
      "The neural pipeline read every card correctly in 46 scenes, up from 25 with templates.",
    limit:
      "Synthetic scenes cannot establish accuracy on a new phone or deck. Check the suggested cards before saving a completed hand.",
    source: "docs/vision.md",
  },
] as const;

export function Research() {
  const [study, setStudy] = useState<(typeof studies)[number]>(studies[0]);
  return (
    <section className="research">
      <h1>Research</h1>
      <div className="topics" role="group" aria-label="Experiment">
        {studies.map((s) => (
          <button
            key={s.name}
            aria-pressed={s === study}
            onClick={() => setStudy(s)}
          >
            {s.name}
          </button>
        ))}
      </div>
      <article className="panel study" aria-live="polite">
        <div>
          <h2>{study.title}</h2>
          <p>{study.method}</p>
          <p>{study.finding}</p>
          <p>{study.limit}</p>
        </div>
        <figure className="felt">
          <figcaption>{study.metric}</figcaption>
          {study.rows.map(([label, value]) => (
            <div key={label}>
              <div className="row">
                <span>{label}</span>
                <b>{value}</b>
              </div>
              <div className="track">
                <div style={{ width: (value / study.scale) * 100 + "%" }} />
              </div>
            </div>
          ))}
        </figure>
        <a
          className="studyLink"
          href={
            "https://github.com/Jhammerton/PokerNight/blob/main/" + study.source
          }
        >
          Read the full study <ArrowUpRight size={18} />
        </a>
      </article>
    </section>
  );
}
