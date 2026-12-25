import { Scores } from "./Evidence";
import { PhaseThree } from "./PhaseThree";
import { useState } from "react";
import {
  ArrowRight,
  Download,
  FlaskConical,
  CalendarDays,
  Clock3,
  Activity,
  Database,
  ShieldCheck,
  Sigma,
  TrendingUp,
} from "lucide-react";
import { snapshot } from "../data";
import {
  avg,
  total,
  num,
  code,
  pct,
  day,
  cityName,
  getDays,
  getHours,
  performance,
  projection,
} from "../domain";
import { useApp } from "../context";
import Chart, { Key } from "../components/Chart";
import {
  Title,
  Metric,
  Panel,
  City,
  Period,
  Button,
  Badge,
  Seg,
  Picker,
  DataList,
} from "../components/ui";

const forecastDates = [
  "26 Jun",
  "27 Jun",
  "28 Jun",
  "29 Jun",
  "30 Jun",
  "1 Jul",
  "2 Jul",
];
export function Forecast() {
  const { city, download, go } = useApp();
  const [type, setType] = useState("mean");
  const days = getDays(snapshot, city, 28);
  const future = projection(
    days.map((d) => d.win),
    type === "repeat",
  );
  const observed = days.slice(-14);
  const next = future.map((p) => p.value);
  const mean = avg(next),
    max = Math.max(...next);
  const last = observed.at(-1)!.win;
  const labels = [...observed.map((x) => day(x.date)), ...forecastDates];
  const method = type === "repeat" ? "Same weekday" : "Seven-day mean";
  const rows = future.map((p, i) => [
    forecastDates[i],
    num(observed[7 + i].win, 3),
    num(p.value, 3),
    num(p.low, 3),
    num(p.high, 3),
  ]);
  const headings = [
    "Target date",
    "7 days earlier",
    "Baseline",
    "4-week low",
    "4-week high",
  ];
  return (
    <>
      <Title
        title="Demand forecast"
        tag={<Badge tone="blue">RC2</Badge>}
        sub="Observed sales proxy · 06:00–22:00 · saved results"
      >
        <City />
      </Title>
      <Scores />
      <details className="archive">
        <summary>
          Development replay and historical forecast preview · 25 Jun origin
        </summary>
        <Button
          variant="primary"
          onClick={() =>
            download("forecast-" + type, [
              ["method", "scope", "origin", ...headings],
              ...rows.map((r) => [method, cityName(city), "25 Jun 2024", ...r]),
            ])
          }
        >
          <Download size={16} />
          Export preview
        </Button>
        <PhaseThree page="forecast" />
        <div className="three">
          <Metric
            label="Next day"
            value={num(next[0], 3)}
            note="26 Jun · normalized per pair"
            Icon={TrendingUp}
          />
          <Metric
            label="7-day mean"
            value={num(mean, 3)}
            note="26 Jun – 2 Jul"
            tone="blue"
            Icon={Sigma}
            values={next}
          />
          <Metric
            label="Highest projection"
            value={num(max, 3)}
            note={
              max === Math.min(...next)
                ? "Same level on all days"
                : forecastDates[next.indexOf(max)] + " · " + method
            }
            tone="violet"
            Icon={CalendarDays}
          />
        </div>
        <Panel
          title="Observed and projected sales"
          sub="Mean per store–SKU pair during 06:00–22:00"
          side={
            <Seg
              label="Forecast method"
              active={type}
              onChange={setType}
              options={[
                ["repeat", "Same weekday"],
                ["mean", "7-day mean"],
              ]}
            />
          }
        >
          <div className="legend">
            <Key>Observed</Key>
            <Key color="blue" dashed>
              {method}
            </Key>
          </div>
          <Chart
            height={262}
            labels={labels}
            description="Fourteen observed days and seven reference projections. Exact values in chart data."
            decimals={3}
            mark={13}
            lines={[
              {
                name: "Observed",
                values: [...observed.map((v) => v.win), ...Array(7).fill(null)],
                fill: true,
                dots: true,
              },
              {
                name: "Baseline",
                values: [...Array(13).fill(null), last, ...next],
                color: "blue",
                dashed: true,
                dots: true,
              },
            ]}
          />
          <div className="chart-foot">
            <span>From 26 Jun onward, only historical inputs are used.</span>
            <DataList
              headers={["Date", "Series", "Normalized mean"]}
              rows={labels.map((l, i) => [
                l,
                i < 14 ? "Observed" : "Baseline",
                num(i < 14 ? observed[i].win : next[i - 14], 3),
              ])}
            />
          </div>
        </Panel>
        <div className="columns">
          <Panel
            title="Seven-day outlook"
            sub="Range across the four prior matching weekdays"
            className="queue-panel"
          >
            <div
              className="scroll"
              tabIndex={0}
              role="region"
              aria-label="Data table"
            >
              <table>
                <thead>
                  <tr>
                    {headings.map((h) => (
                      <th key={h}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r[0]}>
                      {r.map((v, i) => (
                        <td
                          key={i}
                          className={i === 2 ? "ink-brand font-semibold" : ""}
                        >
                          {v}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
          <Panel title="Reading this forecast" className="explain">
            <span className="tile-icon">
              <FlaskConical size={22} />
            </span>
            <h3>{method}</h3>
            <p>
              {type === "repeat"
                ? "Repeat the value observed exactly one week earlier for each of the next seven dates."
                : "Use the last seven days’ observed mean for each future date. This smooths weekday differences."}
            </p>
            <p>
              The historical range describes past variation. It cannot establish
              a prediction interval or account for all missing demand.
            </p>
            <button className="textlink" onClick={() => go("monitoring")}>
              Compare one-day errors <ArrowRight size={15} />
            </button>
          </Panel>
        </div>
      </details>
    </>
  );
}

export function Lost() {
  const { city, period, download } = useApp();
  const [extra, setExtra] = useState(0.02);
  const hours = getHours(snapshot, city, period);
  const flagged = total(hours.map((v) => v.flagged)),
    mixed = total(hours.map((v) => v.mixed));
  const late = total(hours.slice(-4).map((v) => v.flagged));
  const rows = hours.map((v) => [
    code(v.h) + ":00",
    v.n,
    v.flagged,
    v.flagged - v.mixed,
    v.mixed,
    pct(v.rate),
  ]);
  const headers = [
    "Hour",
    "Slots",
    "Flagged",
    "No sale",
    "With sales",
    "Flag rate",
  ];
  return (
    <>
      <Title
        title="Lost sales"
        tag={<Badge tone="amber">Mask study</Badge>}
        sub="Observed stockout flags and what they can tell us about missed demand."
      >
        <City />
        <Period />
      </Title>
      <div className="path3">
        <div>
          <strong>Observed sales</strong>
          <p>{num(mixed)} flagged hours still recorded sales.</p>
        </div>
        <div>
          <strong>Stockout exposure</strong>
          <p>{num(flagged)} flagged hours in the selected period.</p>
        </div>
        <div>
          <strong>Hidden demand</strong>
          <p>
            Limited availability can censor sales. Unserved demand remains
            unknown.
          </p>
        </div>
      </div>
      <PhaseThree page="lost" />
      <div className="three">
        <Metric
          label="Flagged hours"
          Icon={Clock3}
          value={num(flagged)}
          note="All monitored store–SKU hours"
        />
        <Metric
          label="Flags with a sale"
          Icon={Activity}
          value={num(mixed)}
          note={pct(mixed / flagged) + " of all flagged hours"}
          tone="blue"
        />
        <Metric
          label="Evening share"
          Icon={TrendingUp}
          value={pct(late / flagged)}
          note="Share of flags from 18:00 to 22:00"
          tone="amber"
        />
      </div>
      <div className="columns">
        <Panel
          title="Where sales become harder to read"
          sub="Share of monitored hours, split by recorded sales"
        >
          <div className="legend">
            <Key>Flagged without sales</Key>
            <Key color="amber">Flagged with sales</Key>
          </div>
          <Chart
            height={272}
            labels={hours.map((v) => code(v.h) + ":00")}
            lines={[
              {
                name: "Flag without sale",
                bar: true,
                stack: "flags",
                values: hours.map((v) => (100 * (v.flagged - v.mixed)) / v.n),
              },
              {
                name: "Flag with sale",
                bar: true,
                stack: "flags",
                color: "amber",
                values: hours.map((v) => (100 * v.mixed) / v.n),
              },
            ]}
            unit="%"
            description="Stacked share of monitored hours by sales status. Counts below."
          />
          <div className="chart-foot">
            <span>Measured slots only · {period} days</span>
            <DataList headers={headers} rows={rows} />
          </div>
        </Panel>
        <Panel
          title="Sensitivity check"
          side={<Badge tone="violet">What if</Badge>}
          className="assumptions"
        >
          <p>
            What if each flagged hour hid the same additional quantity? Change
            the assumption to see the scale.
          </p>
          <label className="slider">
            <span>
              Extra per flag <b>{num(extra, 3)}</b>
            </span>
            <input
              type="range"
              min="0"
              max="0.1"
              step="0.005"
              value={extra}
              onChange={(e) => setExtra(+e.target.value)}
            />
          </label>
          <div className="estimate">
            <span>Hypothetical extra quantity</span>
            <strong>{num(flagged * extra, 1)}</strong>
            <small>
              {num(flagged)} × {num(extra, 3)} · normalized
            </small>
          </div>
          <p className="fine">
            A user assumption, separate from recorded sales. Actual missed
            demand is unknown.
          </p>
        </Panel>
      </div>
      <Panel
        title="Hourly evidence"
        sub="Each flagged hour belongs to one of the two sales groups."
        side={
          <Button
            onClick={() =>
              download("hourly-exposure", [
                ["scope", "days", ...headers],
                ...rows.map((r) => [cityName(city), period, ...r]),
              ])
            }
          >
            <Download size={16} />
            Export CSV
          </Button>
        }
        className="queue-panel"
      >
        <div
          className="scroll"
          tabIndex={0}
          role="region"
          aria-label="Data table"
        >
          <table>
            <thead>
              <tr>
                {headers.map((h) => (
                  <th key={h}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r[0]}>
                  {r.map((v, i) => (
                    <td key={i}>{typeof v === "number" ? num(v) : v}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </>
  );
}

const percent = (v: number | null) => (v === null ? "N/A" : pct(v));
const err = (v: number | null) => (v === null ? "N/A" : num(v, 3));
const rules = ["Same weekday", "7-day mean"];
const foldNames = ["5–11 Jun", "12–18 Jun", "19–25 Jun"];
export function Monitoring() {
  const { city, method, download } = useApp();
  const [sample, setSample] = useState("all");
  const scores = performance(snapshot, city, sample === "clear");
  const [repeat, rolling] = scores.pooled;
  const days = getDays(snapshot, city, 21);
  const table = scores.folds.flatMap((f, i) =>
    f.map((v, j) => [
      foldNames[i],
      rules[j],
      num(v.n),
      percent(v.wape),
      err(v.mae),
      percent(v.bias),
    ]),
  );
  const headers = ["Target dates", "Rule", "Pair-days", "WAPE", "MAE", "Bias"];
  return (
    <>
      <Title
        title="Model monitoring"
        tag={<Badge>RC2</Badge>}
        sub="Compare saved results by cohort and city"
      >
        <City />
        <Picker
          label="Scoring cohort"
          value={sample}
          options={[
            ["all", "All windows"],
            ["clear", "Clear windows"],
          ]}
          onChange={setSample}
        />
      </Title>
      <Scores sample={sample} monitor />
      <details className="archive">
        <summary>Development diagnostics · Phase 3 weekly refits</summary>
        <PhaseThree page="monitor" sample={sample} />
        <div className="three">
          <Metric
            label="Scored pair-days"
            Icon={Database}
            value={num(repeat.n)}
            note={
              sample === "clear"
                ? "Selected after prediction"
                : "21 days · equal coverage"
            }
          />
          <Metric
            label="Same weekday"
            value={percent(repeat.wape)}
            note="Pooled WAPE · lag 7"
            Icon={CalendarDays}
            tone="brand"
            values={scores.daily.map((x) => x[0].wape ?? 0)}
          />
          <Metric
            label="7-day mean"
            value={percent(rolling.wape)}
            note="Pooled WAPE · trailing mean"
            Icon={Sigma}
            tone="blue"
            values={scores.daily.map((x) => x[1].wape ?? 0)}
          />
        </div>
        <div className="columns">
          <Panel
            title="Daily forecast error"
            sub="Weighted absolute percentage error · lower is better"
          >
            <div className="legend">
              <Key>Same weekday</Key>
              <Key color="blue">7-day mean</Key>
            </div>
            <Chart
              height={230}
              description="One-day rolling forecast errors by target day. Open the data table for percentages."
              labels={days.map((v) => day(v.date))}
              lines={rules.map((r, i) => ({
                name: r,
                values: scores.daily.map((d) =>
                  d[i].wape === null ? null : d[i].wape! * 100,
                ),
                color: i ? "blue" : "brand",
                dots: true,
              }))}
              unit="%"
            />
            <div className="chart-foot">
              <span>Each target uses strictly earlier days.</span>
              <DataList
                headers={["Date", ...rules]}
                rows={scores.daily.map((r, i) => [
                  day(days[i].date),
                  percent(r[0].wape),
                  percent(r[1].wape),
                ])}
              />
            </div>
          </Panel>
          <Panel title="Evaluation scope" className="explain">
            <span className="tile-icon">
              <ShieldCheck size={22} />
            </span>
            <h3>Training history only</h3>
            <p>
              Both rules predict observed window sales. Model selection used
              pooled rolling results across all development windows.
            </p>
            <p>
              {sample === "clear"
                ? "Clear windows exclude every target with any stockout flag. This subset favors available stock."
                : "Target sales may be limited by stockouts. Compare with clear windows to see how the cohort changes."}
            </p>
            <button className="textlink" onClick={method}>
              See methodology <ArrowRight size={15} />
            </button>
          </Panel>
        </div>
        <Panel
          title="Results by week"
          sub="Bias above zero indicates overprediction. MAE is on the normalized sales scale."
          className="queue-panel"
          side={
            <Button
              onClick={() =>
                download("rolling-" + sample, [
                  ["scope", "cohort", ...headers],
                  ...table.map((r) => [cityName(city), sample, ...r]),
                ])
              }
            >
              <Download size={15} />
              Export CSV
            </Button>
          }
        >
          <div
            className="scroll"
            tabIndex={0}
            role="region"
            aria-label="Data table"
          >
            <table>
              <thead>
                <tr>
                  {headers.map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {table.map((r, i) => (
                  <tr key={i}>
                    {r.map((v, j) => (
                      <td key={j}>{v}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      </details>
    </>
  );
}
