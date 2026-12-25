import { Versions } from "./Versions";
import { Bar } from "./Evidence";
import { useState } from "react";
import release from "../generated/p3.json";
import { useApp } from "../context";
import { cityName, num, pct } from "../domain";
import { Panel, Seg } from "../components/ui";

const labels: Record<string, string> = {
  naive: "Last close",
  lag7: "Same weekday",
  mean7: "7-day mean",
  median4: "Weekday median",
  ses: "Smoothing",
  status: "LightGBM · status",
  raw: "LightGBM · sales",
  recovered: "With recovery",
  promotion: "With promotions",
  weather: "With weather",
  no_ids: "Without IDs",
  no_calendar: "Without weekday",
  no_roll: "Without rolling sales",
  no_lags: "Without sales lags",
  zero: "Zero",
  profile: "Hourly profile",
  pool: "Pooled regression",
};
type Region = (typeof release.cities)["0"];
type Results = Region["scores"]["rollingobserved"];
function Grid({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  return (
    <div
      className="scroll"
      tabIndex={0}
      role="region"
      aria-label={head.join(", ")}
    >
      <table className="compact">
        <thead>
          <tr>
            {head.map((h) => (
              <th scope="col" key={h}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {row.map((v, j) => (
                <td key={j}>{v}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function PhaseThree({
  page,
  sample,
}: {
  page: string;
  sample?: string;
}) {
  const { city } = useApp();
  const [task, setTask] = useState("rolling");
  const region = (release.cities as Record<string, Region>)[city];
  const s = (region.scores as Record<string, Results>)[
    task + (sample === "clear" ? "clear" : "observed")
  ];
  const chosen = labels[release.selected];
  const [store, sku, area] = region.example;
  const scope = cityName(city) + " · 5–25 Jun 2024 · 06:00–22:00";
  if (page === "lost")
    return (
      <Panel
        title="Synthetic masking · lower MAE is better"
        sub={scope + " · fixed study period"}
        className="p3"
      >
        <p>
          We hid 2, 4 or 8 hours inside clear windows or at their end. Each
          method saw the same {num(+region.masked[0][3])} overlapping synthetic
          masks. These reuse observations. Lower MAE means closer to hidden
          sales.
        </p>
        {region.masked.map(([m, a]) => (
          <Bar
            key={m}
            name={labels[m]}
            value={+a}
            max={Math.max(...region.masked.map((r) => +r[1]))}
            label={num(+a, 5)}
            accent={m === "profile"}
          />
        ))}
        <p>
          Hourly profile reduced MAE by{" "}
          {pct(1 - Number(region.masked[1][1]) / Number(region.masked[0][1]))}{" "}
          versus predicting zero on the same synthetic masks. This measures
          performance on artificially hidden sales only.
        </p>
        <Grid
          head={["Mask test", "MAE", "Signed error"]}
          rows={region.masked.map(([m, a, b]) => [
            labels[m],
            num(+a, 5),
            num(+b, 5),
          ])}
        />
        <p>
          <strong>Scenario only</strong> · Pooled regression adds{" "}
          {num(region.extra, 1)} normalized quantity across flagged slots after
          subtracting recorded sales per slot, floored at zero. Real missed
          demand is unknown. Recovery failed the pooled MAE gate.
        </p>
      </Panel>
    );
  if (page === "forecast")
    return (
      <Panel
        title="Forecast replay · 19–25 Jun"
        className="p3"
        sub={
          "Phase 3 weekly refit · issued 18 Jun 2024 at close · " +
          cityName(area) +
          " · Store " +
          store +
          " · SKU " +
          sku
        }
      >
        <p>
          One pair near the median historical volume in {cityName(city)}. The
          development choice is <strong>{chosen}</strong>. The separate LightGBM
          status model supplies sorted quantiles with bounds adjusted on earlier
          errors.
        </p>
        <Grid
          head={[
            "Jun",
            "Observed",
            "Selected",
            "Status",
            "Low 10%*",
            "Median",
            "High 90%*",
            "Flag hours",
          ]}
          rows={region.week.map((r, i) => [
            19 + i,
            ...r.slice(0, 6).map((v) => num(v, 3)),
            r[6],
          ])}
        />
        <p>
          * Nominal 80% interval · {pct(region.scores.frozenobserved.coverage)}{" "}
          coverage on {num(region.scores.frozenobserved.n)} frozen pair-days in{" "}
          {cityName(city)}, 5–25 Jun. The reference projections below are
          historical examples issued at the 25 Jun cutoff.
        </p>
      </Panel>
    );
  return (
    <Panel
      title="Phase 3 · weekly refits"
      className="p3"
      sub={
        scope +
        (sample === "clear" ? " · clear windows" : " · all windows") +
        " · " +
        num(s.n) +
        " pair-days"
      }
      side={
        <Seg
          label="Forecast issue"
          active={task}
          onChange={setTask}
          options={[
            ["rolling", "Next day"],
            ["frozen", "Fixed week"],
          ]}
        />
      }
    >
      <p>
        Overall choice · <strong>{chosen}</strong> on all windows, next day.{" "}
        {task === "rolling"
          ? "History refreshes after each close."
          : "Each week uses only its opening history."}{" "}
        LightGBM status covers <strong>{pct(s.coverage)}</strong> at nominal 80%
        with mean width {num(s.width, 3)}. Positive bias means overprediction.
      </p>
      <Grid
        head={["Model", "WAPE", "Bias", "MAE", "RMSE"]}
        rows={s.models.map(([m, w, b, a, r]) => [
          labels[m],
          pct(+w),
          pct(+b),
          num(+a, 4),
          num(+r, 4),
        ])}
      />
      <Versions />
      <p>The charts below track the original two next-day rules.</p>
    </Panel>
  );
}
