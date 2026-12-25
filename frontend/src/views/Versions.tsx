import saved from "../generated/rc2.json";
import research from "../generated/p3.json";
import { pct } from "../domain";
const pooled = (phase: "development" | "final") =>
  saved[phase].find(
    (r) =>
      r.track === "rolling-observed" &&
      r.area === "all" &&
      r.model === "Status",
  )!.wape;
const weekly = Number(
  research.cities["-1"].scores.rollingobserved.models.find(
    (m) => m[0] === "status",
  )![1],
);
export function Versions() {
  return (
    <section className="versions">
      <h3>LightGBM Status · three training schedules</h3>
      <p>
        Fixed reference values below show rolling WAPE across all cities and all
        observed windows. They stay the same when filters change.
      </p>
      {[
        [
          "Phase 3 · weekly refits",
          pct(weekly, 4),
          "5–25 Jun · refitted through 4, 11 and 18 Jun for each following week.",
        ],
        [
          "RC1 · fixed model rehearsal",
          pct(pooled("development"), 4),
          "5–25 Jun · one model trained through 4 Jun (69 days).",
        ],
        [
          "Final holdout",
          pct(pooled("final"), 4),
          "26 Jun – 2 Jul · one model trained through 25 Jun (90 days).",
        ],
      ].map(([title, value, detail]) => (
        <div key={title}>
          <strong>{title}</strong>
          <b>{value}</b>
          <span>{detail}</span>
        </div>
      ))}
      <p>
        All training histories start 28 March 2024. Rolling updates sales
        history daily. Frozen holds history at each weekly origin. Neither
        setting triggers daily refitting.
      </p>
      <p>
        Phase 3 required absolute pooled bias no greater than the strongest
        baseline. The 5% absolute bias limit applied only to the final MA7
        acceptance check.
      </p>
    </section>
  );
}
