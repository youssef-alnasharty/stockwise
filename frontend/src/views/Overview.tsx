import data from "../generated/rc2.json";
import { leading } from "../data";
import { useState } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  Clock3,
  Download,
  CalendarCheck2,
  ChartNoAxesColumn,
  ScanLine,
  Focus,
  ChevronRight,
  Hourglass,
} from "lucide-react";
import {
  avg,
  cityName,
  code,
  day,
  getDays,
  getHours,
  num,
  pct,
  signed,
  total,
  type Pair,
} from "../domain";
import { useApp } from "../context";
import { peers, watch, snapshot } from "../data";
import {
  Button,
  City,
  Period,
  Metric,
  Panel,
  Title,
  Seg,
  DataList,
  Status,
  PairLink,
  Spark,
} from "../components/ui";
import Chart, { Key } from "../components/Chart";

function Spotlight({ p }: { p: Pair }) {
  const { open } = useApp();
  const network = peers(p.sku);
  const full = network.filter((x) => x.current === 112).length;
  return (
    <section className="spotlight">
      <div className="flex justify-between items-center">
        <div className="kicker flex items-center gap-2">
          <Focus size={16} />
          Case spotlight
        </div>
        <span className="case-date">19–25 Jun</span>
      </div>
      <div className="case-name">
        SKU {p.sku} <span>/</span> Store {p.store}
      </div>
      <p>
        Flagged hours rose from {p.prior} to {p.current} this week.{" "}
        {full > 0 ? (
          <>
            {full} of {network.length} sampled stores had all 112 hours flagged
            for this SKU.
          </>
        ) : (
          <>Check delivery timing across {network.length} sampled stores.</>
        )}
      </p>
      <div
        className="heat-area"
        role="group"
        aria-label="14-day traces for sampled stores across all cities"
      >
        <div className="heat-head">
          <span>Store</span>
          <span>12–18 Jun</span>
          <span>19–25 Jun</span>
        </div>
        {[p, ...network.filter((q) => q.id !== p.id)].slice(0, 4).map((q) => (
          <div key={q.store} className="heat-row">
            <b>{q.store}</b>
            {q.history.map((v, i) => (
              <i
                key={i}
                role="img"
                aria-label={`${12 + i} June, ${v} hours`}
                title={`${12 + i} Jun · ${v}h flagged`}
                style={{
                  background: `color-mix(in srgb,#57e6b5 ${(v / 16) * 100}%,#ffffff20)`,
                }}
              />
            ))}
          </div>
        ))}
        <div className="heat-key">
          {network.length > 4 && (
            <span className="mr-auto">4 of {num(network.length)} stores</span>
          )}
          0h
          {[0, 25, 50, 75, 100].map((t) => (
            <i
              key={t}
              style={{
                background: `color-mix(in srgb,#57e6b5 ${t}%,#ffffff20)`,
              }}
            />
          ))}
          16h
        </div>
      </div>
      <button className="spot-btn" onClick={() => open(p)}>
        Inspect weekly trace <ArrowRight size={16} />
      </button>
    </section>
  );
}

export default function Overview() {
  const { city, period, download, go, open } = useApp();
  const [metric, setMetric] = useState("rate");
  const days = getDays(snapshot, city, period);
  const hours = getHours(snapshot, city, period);
  const hourPeak = hours.reduce((a, b) => (b.rate > a.rate ? b : a));
  const count = total(days.map((v) => v.n)),
    flags = total(days.map((v) => v.flags)),
    affected = total(days.map((v) => v.affected)),
    full = total(days.map((v) => v.full));
  const queue = watch.filter((p) => city === -1 || p.city === city);
  const trend = days.map(
    (v) => 100 * (metric === "rate" ? v.rate : v.incidence),
  );
  const peak = trend.indexOf(Math.max(...trend));
  const trendName = metric === "rate" ? "Stockout hours" : "Affected days";
  const exportData = () =>
    download("overview-" + city + "-" + period, [
      [
        "date",
        "city",
        "pair_days",
        "flagged_hours",
        "affected_days",
        "full_windows",
        "sales_24h_norm",
      ],
      ...days.map((d) => [
        d.date,
        cityName(city),
        d.n,
        d.flags,
        d.affected,
        d.full,
        +d.sales.toFixed(6),
      ]),
    ]);
  return (
    <>
      <Title
        title="Inventory overview"
        sub={
          <>
            {num(days[0].n)} store–SKU pairs · {period} days · 2024
          </>
        }
      >
        <City />
        <Period />
        <Button variant="primary" onClick={exportData}>
          <Download size={16} />
          Export
        </Button>
      </Title>
      <section className="intro">
        <div>
          <strong>STOCKWISE 3.1 · PORTFOLIO EDITION</strong>
          <h2>Inventory intelligence for perishable retail</h2>
          <p>
            Investigate stockouts, evaluate forecasts and compare replenishment
            strategies across {data.stores} stores, {data.products} products and{" "}
            {data.cities} cities.
          </p>
          <div className="switches">
            <Button variant="primary" onClick={() => open(leading)}>
              Explore a real case <ArrowRight size={16} />
            </Button>
            <Button onClick={() => go("forecast")}>
              View evaluation results
            </Button>
          </div>
        </div>
        <aside>
          <strong>Network case · 19–25 Jun</strong>
          <h3>
            SKU {leading.sku} / Store {leading.store}
          </h3>
          <p>
            {leading.prior} → {leading.current} flagged hours in one week
          </p>
          <button className="textlink" onClick={() => open(leading)}>
            Investigate case <ArrowRight size={16} />
          </button>
        </aside>
      </section>
      <div className="scope3">
        Historical analysis · {cityName(city)} · {day(days[0].date)} – 25 Jun
        2024
      </div>
      <div className="metrics">
        <Metric
          label="Stockout hours"
          Icon={Clock3}
          value={pct(flags / (16 * count))}
          tip="Share of monitored store–SKU hours with a stockout flag. The window runs from 06:00 up to 22:00."
          note={num(flags) + " hours flagged"}
          values={days.slice(-21).map((v) => v.rate)}
        />
        <Metric
          label="Affected days"
          Icon={CalendarCheck2}
          tone="blue"
          value={pct(affected / count)}
          note={num(affected) + " pair-days"}
          tip="Percentage of store–SKU days with at least one flag in the monitored window."
          values={days.slice(-21).map((v) => v.incidence)}
        />
        <Metric
          label="Full windows"
          Icon={ScanLine}
          tone="amber"
          value={pct(full / count)}
          note={num(full) + " pair-days"}
          tip="All 16 monitored hours flagged. Positive sales are still possible."
          values={days.slice(-21).map((v) => v.intensity)}
        />
        <Metric
          label="Daily sales"
          Icon={ChartNoAxesColumn}
          tone="violet"
          value={num(total(days.map((v) => v.sales)) / count, 3)}
          note="Mean per pair · normalized"
          tip="Average observed 24-hour quantity per store–SKU day. Sales are globally scaled."
          values={days.slice(-21).map((v) => v.mean)}
        />
      </div>
      <div className="columns">
        <Panel
          title="Stockout trend"
          side={
            <Seg
              label="Trend metric"
              active={metric}
              onChange={setMetric}
              options={[
                ["rate", "Hours"],
                ["days", "Days"],
              ]}
            />
          }
        >
          <div className="legend">
            <Key>{trendName}</Key>
            <Key color="amber" dashed>
              Average {num(avg(trend), 2)}%
            </Key>
          </div>
          <Chart
            labels={days.map((v) => day(v.date))}
            lines={[{ name: trendName, values: trend, fill: true }]}
            unit="%"
            height={218}
            mean={avg(trend)}
            description={`${trendName} over time. Peak ${num(trend[peak], 2)}% on ${day(days[peak].date)}.`}
          />
          <div className="chart-foot">
            <span>
              Peak <b>{num(trend[peak], 2)}%</b> on {day(days[peak].date)}
            </span>
            <DataList
              headers={["Date", trendName]}
              rows={days.map((d, i) => [day(d.date), num(trend[i], 2) + "%"])}
            />
          </div>
        </Panel>
        <Spotlight p={queue[0]} />
      </div>
      <div className="columns">
        <Panel
          className="queue-panel"
          title="Review queue"
          sub="Largest weekly increases · 19–25 Jun"
          side={
            <button className="textlink" onClick={() => go("alerts")}>
              View alerts <ArrowUpRight size={15} />
            </button>
          }
        >
          <div className="scroll">
            <table className="compact">
              <thead>
                <tr>
                  <th>Store & SKU</th>
                  <th>Flagged</th>
                  <th>Change</th>
                  <th className="hide-md">14 days</th>
                  <th>Next step</th>
                  <th aria-label="Open" />
                </tr>
              </thead>
              <tbody>
                {queue.slice(0, 5).map((p) => (
                  <tr key={p.id} onClick={() => open(p)}>
                    <td>
                      <PairLink p={p} />
                    </td>
                    <td>{p.current}h</td>
                    <td className="ink-amber">{signed(p.delta)}h</td>
                    <td className="hide-md">
                      <Spark values={p.history} height={26} width={58} />
                    </td>
                    <td>
                      <Status p={p} />
                    </td>
                    <td>
                      <ChevronRight size={15} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
        <Panel title="Hourly exposure" sub="Flagged share by hour of day">
          <div className="hour-kpi">
            <span>
              <Hourglass size={16} /> Peak at {code(hourPeak.h)}:00
            </span>
            <b>{pct(hourPeak.rate)}</b>
          </div>
          <Chart
            labels={hours.map((v) => code(v.h) + ":00")}
            height={210}
            lines={[
              {
                name: "Flagged",
                values: hours.map((x) => 100 * x.rate),
                peak: true,
                bar: true,
              },
            ]}
            unit="%"
            description={`Peak at ${hourPeak.h}:00. ${pct(hourPeak.rate)} of slots flagged.`}
          />
          <div className="chart-foot">
            <span>06:00 to 22:00</span>
            <DataList
              headers={["Start", "Flags", "Share"]}
              rows={hours.map((h) => [
                code(h.h) + ":00",
                num(h.flagged),
                pct(h.rate),
              ])}
            />
          </div>
        </Panel>
      </div>
    </>
  );
}
