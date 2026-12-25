import { useState } from "react";
import data from "../generated/rc2.json";
import { useApp } from "../context";
import { Panel, Seg, Button, Picker } from "../components/ui";
import { num, pct, cityName } from "../domain";

const pp = (x: number) => pct(x, 2);
const signed = (x: number) => (x > 0 ? "+" : "") + pp(x);
const model = (x: string) => (x === "Status" ? "LightGBM Status" : x);
export function Bar({
  name,
  value,
  max,
  label,
  note,
  accent = false,
}: {
  name: string;
  value: number;
  max: number;
  label: string;
  note?: string;
  accent?: boolean;
}) {
  return (
    <div className="measure">
      <div>
        <strong>{name}</strong> {note && <small>{note}</small>}
        <b>{label}</b>
      </div>
      <div aria-hidden="true">
        <i
          style={{
            width: (value / max) * 100 + "%",
            background: accent ? "var(--brand)" : "var(--blue)",
          }}
        />
      </div>
    </div>
  );
}
export function Scores({
  sample = "all",
  monitor = false,
}: {
  sample?: string;
  monitor?: boolean;
}) {
  const { city, download } = useApp();
  const [phase, setPhase] = useState("final"),
    [issue, setIssue] = useState("rolling");
  const final = phase === "final",
    track = issue + (sample === "clear" ? "-clear" : "-observed");
  const all = (final ? data.final : data.development).filter(
    (r) => r.track === track,
  );
  const rows = all.filter(
    (r) => r.area === (city < 0 ? "all" : "city-" + city),
  );
  const ma = rows.find((r) => r.model === "MA7");
  const best = rows.reduce((a, b) => (a.wape < b.wape ? a : b), rows[0]);
  const metrics = ["wape", "mae", "bias"] as const;
  const fmt = (x: number, i: number) =>
    i === 1 ? num(x, 4) : i === 2 ? signed(x) : pp(x);
  return (
    <section className="evidence">
      <div className="switches">
        <Seg
          label="Evaluation period"
          active={phase}
          onChange={setPhase}
          options={[
            ["development", "Development"],
            ["final", "Final Holdout"],
          ]}
        />
        <Seg
          label="History update"
          active={issue}
          onChange={setIssue}
          options={[
            ["rolling", "Rolling"],
            ["frozen", "Frozen"],
          ]}
        />
      </div>
      {ma ? (
        <>
          <Panel
            title={
              monitor
                ? "Model monitoring · observed sales"
                : "Forecast accuracy · lower WAPE is better"
            }
            sub={[
              cityName(city),
              final
                ? "Final holdout · 26 Jun – 2 Jul 2024 · Status fixed at 25 Jun"
                : "RC1 rehearsal · 5–25 Jun 2024 · Status fixed at 4 Jun",
              num(ma.rows) +
                " " +
                (sample === "clear" ? "clear " : "") +
                "pair-days",
              issue === "rolling"
                ? "Daily history update"
                : "History fixed at weekly origin",
            ].join(" · ")}
          >
            <div className="compare">
              <div>
                {rows.map((r) => (
                  <Bar
                    key={r.model}
                    name={model(r.model)}
                    label={pp(r.wape)}
                    value={r.wape}
                    max={Math.max(0.5, ...rows.map((x) => x.wape))}
                    accent={r === ma}
                    note={[
                      r === ma ? "Selected" : "",
                      r === best ? "Lowest WAPE" : "",
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  />
                ))}
              </div>
              <aside>
                <strong>MA7 vs Lag7</strong>
                <h2>
                  {pp(Math.abs(ma.wapeRelative))}{" "}
                  {ma.wapeRelative < 0 ? "lower" : "higher"} WAPE
                </h2>
                <p>
                  {signed(ma.bias)} bias · {pp(ma.coverage)} coverage
                </p>
                <p>
                  MA7 was selected before final evaluation. In Phase 3, LightGBM
                  Status had lower rolling WAPE but greater absolute bias than
                  MA7, the best baseline. It failed the prespecified rule across
                  all cities and windows.
                </p>
              </aside>
            </div>
          </Panel>
          <Panel
            title="Error and coverage"
            sub={
              ma.ci.length
                ? "95% bootstrap confidence intervals · 2,000 paired store resamples · uncertainty in metrics"
                : "City estimates · no pooled intervals applied"
            }
            side={
              <Button
                onClick={() =>
                  download(phase + "-" + track, [
                    [
                      "area",
                      "track",
                      "model",
                      "rows",
                      "wape",
                      "mae",
                      "bias",
                      "coverage",
                    ],
                    ...rows.map((r) => [
                      r.area,
                      track,
                      r.model,
                      r.rows,
                      r.wape,
                      r.mae,
                      r.bias,
                      r.coverage,
                    ]),
                  ])
                }
              >
                Export scores
              </Button>
            }
          >
            <div className="scoreRows">
              {rows.map((r) => (
                <div key={r.model}>
                  <strong>{model(r.model)}</strong>
                  {metrics.map((m, i) => (
                    <span key={m}>
                      <small>{m.toUpperCase()}</small>
                      {fmt(r[m], i)}
                      {r.ci[i] && (
                        <small>
                          {r.ci[i].map((x) => fmt(x, i)).join(" to ")}
                        </small>
                      )}
                    </span>
                  ))}
                  <span>
                    <small>Coverage</small>
                    {pp(r.coverage)}
                  </span>
                </div>
              ))}
            </div>
            <p>
              MAE uses normalized sales. Positive bias means overforecasting.
              Coverage counts scored observations.
            </p>
          </Panel>
          <details>
            <summary>City breakdown · {issue} WAPE across all cities</summary>
            <div className="scroll" tabIndex={0}>
              <table>
                <thead>
                  <tr>
                    {["City", "Rows", ...rows.map((r) => model(r.model))].map(
                      (x) => (
                        <th key={x}>{x}</th>
                      ),
                    )}
                  </tr>
                </thead>
                <tbody>
                  {Array.from({ length: data.cities }, (_, i) => {
                    const group = all.filter((x) => x.area === "city-" + i);
                    return (
                      <tr key={i}>
                        <td>{cityName(i)}</td>
                        <td>{group[0]?.rows}</td>
                        {rows.map((r) => (
                          <td key={r.model}>
                            {pp(group.find((x) => x.model === r.model)!.wape)}
                          </td>
                        ))}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </details>
        </>
      ) : (
        <p>No saved results for this selection.</p>
      )}
    </section>
  );
}
type Policy = {
  policy: string;
  cost: number;
  service: number;
  wasteRate: number;
  fill: number;
};
export function Comparison({
  rows,
  chosen,
}: {
  rows: Policy[];
  chosen: Policy;
}) {
  const ref = rows.find((x) => x.policy === "MA7")!;
  return (
    <div className="trade">
      {(["fill", "wasteRate", "service", "cost"] as const).map((k, i) => {
        const cost = k === "cost",
          delta = chosen[k] - ref[k];
        return (
          <section key={k}>
            <strong>
              {
                [
                  "Fill rate",
                  "Waste rate",
                  "Service level",
                  "Cost index · points",
                ][i]
              }
            </strong>
            {[ref, ...(chosen === ref ? [] : [chosen])].map((r) => (
              <Bar
                name={r.policy}
                key={r.policy}
                accent={r === ref}
                value={r[k]}
                max={cost ? Math.max(ref.cost, chosen.cost) : 1}
                label={cost ? num(r.cost) : pp(r[k])}
              />
            ))}
            <small>
              Δ {delta > 0 ? "+" : ""}
              {cost ? num(delta, 1) + " pts" : num(delta * 100, 2) + " pp"}
            </small>
          </section>
        );
      })}
    </div>
  );
}
const keys = [...new Set(data.grid.map((r) => r.key))];
export function Simulation() {
  const { download } = useApp();
  const [key, setKey] = useState("2|1|2|1"),
    [choice, setChoice] = useState("Buffer");
  const rows = data.grid
    .filter((x) => x.key === key)
    .sort((a, b) => a.rank - b.rank);
  const selected =
    rows.find((x) => x.policy === choice) ??
    rows.find((x) => x.policy === "Buffer")!;
  return (
    <Panel
      title="Simulated inventory results"
      sub={
        "26 Jun – 2 Jul 2024 · all cities · " +
        data.grid.length +
        " policy–scenario combinations"
      }
      className="p3"
    >
      <div className="scenarioFields">
        {["Shelf Life", "Lead Time", "Shortage Weight", "Disposal Weight"].map(
          (label, i) => (
            <div key={label}>
              <strong>{label}</strong>
              <Picker
                label={label}
                value={key.split("|")[i]}
                options={[...new Set(keys.map((k) => k.split("|")[i]))]
                  .sort((a, b) => +a - +b)
                  .map((x) => [
                    x,
                    x +
                      (i < 2
                        ? x === "1"
                          ? " day"
                          : " days"
                        : x === "1"
                          ? " point"
                          : " points"),
                  ])}
                onChange={(x) => {
                  const parts = key.split("|");
                  parts[i] = x;
                  const next = parts.join("|");
                  setKey(next);
                  if (
                    !data.grid.some(
                      (r) => r.key === next && r.policy === choice,
                    )
                  )
                    setChoice("Buffer");
                }}
              />
            </div>
          ),
        )}
        <div>
          <strong>Comparison policy</strong>
          <Picker
            label="Comparison policy"
            value={selected.policy}
            options={rows.map((r) => [r.policy, r.policy])}
            onChange={setChoice}
          />
        </div>
      </div>
      <div className="switches">
        <Button
          disabled={key === "2|1|2|1" && choice === "Buffer"}
          onClick={() => {
            setKey("2|1|2|1");
            setChoice("Buffer");
          }}
        >
          Reset to primary scenario
        </Button>
        <span>
          {key === "2|1|2|1" ? "Primary scenario" : "Adjusted scenario"}
        </span>
      </div>
      <p>
        Weights are hypothetical points per unmet or expired unit. Holding costs
        0.1 point per unit overnight.
      </p>
      <div role="status" className="policyStatus">
        {!rows.some((r) => r.policy === "Status") &&
          "Status unavailable · requires one-day lead time. "}
        {!rows.some((r) => r.policy === "Quantile") &&
          "Quantile unavailable · requires one-day shelf life and one-day lead time. "}
        <strong>Comparing {selected.policy} with MA7.</strong>
      </div>
      <Comparison rows={rows} chosen={selected} />
      <p>
        <strong>{signed(selected.relative)} simulated cost vs MA7.</strong>{" "}
        Hypothetical points only. Buffer passed {data.wins} of {keys.length}{" "}
        settings requiring lower cost, equal or higher fill and equal or lower
        waste together.
      </p>
      <p>
        Fill measures volume served. Service counts pair-days without shortage.
        Waste measures expired supply. A larger buffer can improve service while
        increasing expiry.
      </p>
      <Button
        onClick={() =>
          download("simulation-" + key.replaceAll("|", "-"), [
            Object.keys(rows[0]),
            ...rows.map((r) => Object.values(r)),
          ])
        }
      >
        Export scenario
      </Button>
    </Panel>
  );
}
