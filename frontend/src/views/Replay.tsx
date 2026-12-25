import { Comparison } from "./Evidence";
import { useState } from "react";
import raw from "../generated/replay.json?raw";
import { Panel, Picker, Button } from "../components/ui";
import Chart, { Key } from "../components/Chart";
import { num, pct } from "../domain";
import { useApp } from "../context";
type Row = {
  key: string;
  policy: string;
  fill: number;
  wasteRate: number;
  cost: number;
  service: number;
  end: number;
  pending: number;
  days: number[][];
};
const cube: Row[] = JSON.parse(raw);
const paths: Record<string, string> = {
  observed: "Observed sales",
  extra25: "Hidden sales · +25% of prior mean on flagged days",
  volatile: "Variation · ×0.5 or ×1.5",
  spike: "Spike · ×3 on 14 Jun",
  mask50: "Masked history · half on clear days",
  delay: "Delay · 12 Jun receipt +2 days",
  opening: "Extra opening · two days",
  holding: "Holding · 0.5 per night",
  terminal: "Terminal · 1 per unit left or due",
  ordering: "Ordering · 0.2 per unit",
};
const names = [
  "Closing inventory",
  "Expired",
  "Unmet",
  "Cost index",
  "Ordered",
  "Received",
];
const dates = Array.from({ length: 21 }, (_, i) => i + 5 + " Jun");
const base = "observed|2|1|2|1";
export function Replay() {
  const [key, setKey] = useState(base),
    [metric, setMetric] = useState("0"),
    [policy, setPolicy] = useState("Buffer");
  const { download } = useApp();
  const [path, ...params] = key.split("|");
  const rows = cube.filter((r) => r.key === key);
  const chosen = rows.find((r) => r.policy === policy) ?? rows[0];
  const ref = rows.find((r) => r.policy === "MA7")!;
  const anchor = cube.find((r) => r.key === base && r.policy === "MA7")!;
  const lines = [
    chosen,
    ...(chosen === ref ? [] : [ref]),
    ...(key === base ? [] : [anchor]),
  ];
  const label = (r: Row) => r.policy + (r.key === key ? "" : " · base");
  return (
    <Panel
      title="21-day inventory replay"
      sub="5–25 Jun 2024 · all cities · 50,000 pairs · normalized simulation"
      className="p3 lab"
    >
      <div className="lab-controls">
        <Picker
          label="Demand or cost scenario"
          value={path}
          options={Object.entries(paths)}
          onChange={(v) => setKey(v + "|2|1|2|1")}
        />
        {path === "observed" &&
          ["Life", "Lead", "Shortage", "Disposal"].map((name, i) => (
            <Picker
              key={name}
              label={name}
              value={params[i]}
              options={(path === "observed"
                ? [
                    [1, 2, 3],
                    [1, 2],
                    [1, 2, 5],
                    [0.5, 1, 2],
                  ][i]
                : [Number(params[i])]
              ).map((n) => [String(n), name + " · " + n + (i < 2 ? " d" : "")])}
              onChange={(v) => {
                const a = key.split("|");
                a[i + 1] = v;
                setKey(a.join("|"));
              }}
            />
          ))}
      </div>
      <p>
        {path === "observed"
          ? "Sales can be constrained. Change shelf life, transit and penalties to compare identical sales paths."
          : "Stress test at fixed base settings. Forecasts use prior sales only, with masked inputs in the mask test."}{" "}
        Base uses two selling days, next-day receipts, shortage 2, disposal 1
        and nightly holding 0.1.
      </p>
      {path === "opening" && (
        <p>
          <strong>Status excluded</strong> · Its starting inventory differed
          from the other policies. Rankings, charts and exports include matched
          openings only.
        </p>
      )}
      <Comparison rows={rows} chosen={chosen} />
      <div
        className="scroll"
        tabIndex={0}
        role="region"
        aria-label="Policy rankings"
      >
        <table className="compact">
          <thead>
            <tr>
              {[
                "Policy",
                "Cost index",
                "Fill",
                "Waste",
                "Service",
                "End",
                "Due",
              ].map((c) => (
                <th key={c}>{c}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.policy} className={chosen === r ? "picked" : ""}>
                <td>
                  <button
                    aria-pressed={chosen === r}
                    className="textlink"
                    onClick={() => setPolicy(r.policy)}
                  >
                    {r.policy}
                  </button>
                </td>
                <td>{num(r.cost)}</td>
                <td>{pct(r.fill)}</td>
                <td>{pct(r.wasteRate)}</td>
                <td>{pct(r.service)}</td>
                <td>{num(r.end)}</td>
                <td>{num(r.pending)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        Choose a policy above. Buffer adds half a day to MA7. Fixed repeats the
        opening weekly mean. Lag7 repeats last week’s sales. Empirical quantiles
        require one-day life and lead.
      </p>
      <div className="flex flex-wrap items-center gap-4">
        <Picker
          label="Daily metric"
          value={metric}
          options={names.map((n, i) => [String(i), n])}
          onChange={setMetric}
        />
        {lines.map((r, i) => (
          <Key
            key={label(r)}
            color={["brand", "blue", "violet"][i]}
            dashed={i > 0}
          >
            {label(r)}
          </Key>
        ))}
      </div>
      <Chart
        description={names[+metric] + " by day. See daily table below."}
        labels={dates}
        lines={lines.map((r, i) => ({
          name: label(r),
          color: ["brand", "blue", "violet"][i],
          dashed: i > 0,
          values: r.days.map((d) => d[+metric]),
        }))}
      />
      <details>
        <summary>Daily values · {names[+metric]}</summary>
        <div
          className="scroll"
          tabIndex={0}
          role="region"
          aria-label="Daily simulation"
        >
          <table className="compact">
            <thead>
              <tr>
                <th>June</th>
                {lines.map((r) => (
                  <th key={label(r)}>{label(r)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {dates.map((d, i) => (
                <tr key={d}>
                  <td>{d}</td>
                  {lines.map((r) => (
                    <td key={label(r)}>{num(r.days[i][+metric], 2)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      <p>
        Fill measures units served. Service counts pair-days without unmet
        sales. Waste divides expiry by opening plus receipts. Cost is
        hypothetical. When settings change, the base line keeps the original MA7
        scenario.
      </p>
      <Button
        onClick={() =>
          download("SIMULATION-development", [
            ["scenario", "policy", "date", ...names],
            ...rows.flatMap((r) =>
              r.days.map((d, i) => [key, r.policy, dates[i], ...d]),
            ),
          ])
        }
      >
        Export 21 days
      </Button>
    </Panel>
  );
}
