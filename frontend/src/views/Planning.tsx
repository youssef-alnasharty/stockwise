import { Simulation } from "./Evidence";
import { Seg as Modes } from "../components/ui";
import { Replay } from "./Replay";
import { useState } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  Check,
  ChevronRight,
  ClipboardCheck,
  Download,
  FlaskConical,
  Info,
  RotateCcw,
  Save,
  SlidersHorizontal,
} from "lucide-react";
import { byId, watch, peers, leading } from "../data";
import {
  num,
  signed,
  cityName,
  replay,
  initial,
  type Pair,
  type Entry,
  type Assumptions,
  pct,
} from "../domain";
import { useApp } from "../context";
import {
  Title,
  Panel,
  Status,
  Badge,
  Trace,
  Button,
  Picker,
  Empty,
  Modal,
  DataList,
  Pager,
  SearchBox,
  Metric,
} from "../components/ui";
import Chart, { Key } from "../components/Chart";

const actions = [
  "Verify listing",
  "Check delivery",
  "Flag data issue",
  "Defer review",
  "Close review",
  "Accept",
  "Reject",
  "Override",
  "Defer",
];
export function Replenishment({ pair }: { pair?: Pair }) {
  const { entries, save, go, open, city } = useApp();
  const list = watch.filter((p) => city === -1 || p.city === city);
  const p = pair ?? list[0] ?? leading;
  const previous = entries.find((e) => e.id === p.id && e.kind === "review");
  const [note, setNote] = useState("");
  const [action, setAction] = useState(p.listing ? actions[0] : actions[1]);
  const latest = [p, ...list.filter((q) => q.id !== p.id)];
  const stores = peers(p.sku);
  const listing = p.listing;
  const [quantity, setQuantity] = useState("");
  const level = p.qty / 7;
  const blocked =
    p.listing || p.active < 4 || level <= 0 || stores.every((s) => s.listing);
  const options = blocked
    ? actions.filter((a) => !["Accept", "Override"].includes(a))
    : actions;
  const invalid =
    action === "Override" &&
    (!quantity.trim() || !Number.isFinite(+quantity) || +quantity < 0);
  const old = previous?.audit?.value ?? null;
  const value =
    action === "Override"
      ? +quantity
      : action === "Accept"
        ? level
        : action === "Reject"
          ? null
          : old;
  function submit() {
    if (!note.trim() || invalid || !options.includes(action)) return;
    save({
      at: new Date().toISOString(),
      id: p.id,
      kind: "review",
      action,
      previous: previous?.action ?? "Unreviewed",
      note: note.trim(),
      audit: {
        request: crypto.randomUUID(),
        actor: "Local planner",
        model: "MA7 P3",
        policy: "P4.1",
        data: "train 2024-06-25",
        target: "2024-06-26",
        history: p.history,
        weekly: p.qty,
        forecast: level,
        proposed: blocked ? null : level,
        old,
        value,
        assumptions: "Zero stock and inbound, life 2, lead 1",
        reasonCode: blocked
          ? "CHECK_HISTORY_OR_LISTING"
          : p.rising
            ? "RISING"
            : p.persistent
              ? "PERSISTENT"
              : "MANUAL",
        interval: null,
        scenario: "SIMULATION · next day",
      },
    });
    setNote("");
  }
  return (
    <>
      <Title
        title="Replenishment"
        tag={<Badge tone="amber">Review only</Badge>}
        sub="Review one store and product at a time · 19–25 Jun 2024"
      >
        <Button onClick={() => go("alerts")}>
          Browse alerts <ArrowUpRight size={15} />
        </Button>
      </Title>
      <div className="case-select">
        <div className="flex flex-wrap items-center gap-3">
          <Picker
            label="Select case"
            value={p.id}
            onChange={(s) => go("replenishment", byId.get(s))}
            options={latest.map((q) => [
              q.id,
              `SKU ${q.sku} · Store ${q.store}`,
            ])}
          />
          <span className="muted">
            {cityName(p.city)} · Category {p.category}
          </span>
        </div>
        <button className="textlink" onClick={() => open(p)}>
          Inspect evidence <ArrowUpRight size={14} />
        </button>
      </div>
      <div className="three">
        <Metric
          label="Flagged hours"
          value={p.current + "h"}
          note={signed(p.delta) + " hours vs prior week"}
          values={p.history}
        />
        <Metric
          label="Full windows"
          value={p.full + " / 7"}
          note="All 16 monitored slots"
          tone="amber"
        />
        <Metric
          label="Window sales"
          value={num(p.qty, 2)}
          note={"Prior week " + num(p.priorQty, 2) + " · normalized"}
        />
      </div>
      <div className="columns balanced">
        <Panel title="Review evidence" side={<Status p={p} />}>
          <div className="outlined">
            <h3>Flagged hours per day</h3>
            <Trace p={p} />
          </div>
          <h3 className="mt-5">
            {listing
              ? "Check listing before replenishing"
              : "Check the most recent delivery"}
          </h3>
          <p className="mt-2">
            {stores.filter((v) => v.current === 112).length} of {stores.length}{" "}
            sampled stores carrying SKU {p.sku} recorded flags across all 112
            monitored hours this week.
          </p>
          <dl className="facts">
            <div>
              <dt>Available stock by age</dt>
              <dd>Missing · verify manually</dd>
            </div>
            <div>
              <dt>Inbound inventory</dt>
              <dd>Missing · verify manually</dd>
            </div>
            <div>
              <dt>Physical order</dt>
              <dd className="ink-amber">Withheld</dd>
            </div>
          </dl>
          <p>
            Physical balances and terms are missing. Verify listing, stock and
            receipts before operational review.
          </p>
        </Panel>
        <Panel
          title="Planner decision"
          sub="Record a follow-up action for this pair."
        >
          <div className="callout">
            <div>
              <b>
                {blocked
                  ? "Simulation withheld"
                  : "Simulation · " + num(level, 3) + " units"}
              </b>
              <p>
                26 Jun · MA7 uses {num(p.qty, 3)} observed units over seven
                days. No calibrated interval.{" "}
                {blocked
                  ? [
                      listing &&
                        "At least five fully flagged days. Verify listing.",
                      p.active < 4 && "Fewer than four prior active days.",
                      level <= 0 && "No positive sales baseline.",
                      stores.every((s) => s.listing) &&
                        "All sampled stores need a listing check.",
                    ]
                      .filter(Boolean)
                      .join(" ")
                  : "Assume zero usable stock and inbound, next-day arrival and two selling days. This covers mean sales. A buffer reduces shortfall risk but may expire."}
              </p>
              <p>
                {stores.filter((s) => s.listing).length} of {stores.length}{" "}
                stores meet the listing warning.{" "}
                {old !== null ? "Last saved quantity " + old : ""}
              </p>
            </div>
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              submit();
            }}
            className="form"
          >
            <div>
              <span className="label">Next action</span>
              <Picker
                label="Next action"
                options={options.map((a) => [a, a])}
                value={action}
                onChange={setAction}
              />
            </div>
            <label>
              <span className="label">
                Reason <small>Required</small>
              </span>
              <textarea
                maxLength={400}
                rows={4}
                placeholder="What should the team verify, and why?"
                value={note}
                onChange={(e) => setNote(e.target.value)}
                required
              />
            </label>
            {action === "Override" && (
              <label>
                Replacement units
                <input
                  type="number"
                  min="0"
                  step="any"
                  required
                  value={quantity}
                  onChange={(e) => setQuantity(e.target.value)}
                />
              </label>
            )}
            <Button
              type="submit"
              variant="primary"
              disabled={!note.trim() || invalid}
            >
              <ClipboardCheck size={16} />
              Save review
            </Button>
            <p className="fine">
              Local workspace only. Saving cannot place an order.
            </p>
          </form>
          {previous && (
            <div className="callout">
              <Check size={16} />
              <div>
                <b>Latest action · {previous.action}</b>
                <p>{previous.note}</p>
                <button
                  className="textlink small"
                  onClick={() => go("history")}
                >
                  Open decision log <ArrowRight size={14} />
                </button>
              </div>
            </div>
          )}
        </Panel>
      </div>
      <div className="strip">
        <div>
          <h3>Test a hypothetical order</h3>
          <p>
            Explore the tradeoff between shortages and expiry with independent
            assumptions.
          </p>
        </div>
        <Button onClick={() => go("simulator")}>
          <SlidersHorizontal size={16} />
          Open simulator
        </Button>
      </div>
    </>
  );
}

const controlNames: Record<keyof Assumptions, string> = {
  demand: "Demand",
  stock: "Opening stock",
  order: "Incoming quantity",
  shortage: "Shortage penalty",
  waste: "Expiry penalty",
};
const controls = Object.keys(controlNames) as (keyof Assumptions)[];
const amount = (x: number) => num(x, 1);
const fill = (x: number | null) => (x === null ? "N/A" : pct(x, 1));
export function Simulator() {
  const { params, setParams, save, go } = useApp();
  const [modal, setModal] = useState(false),
    [name, setName] = useState("");
  const points = Array.from(
    new Set([
      ...Array.from({ length: 31 }, (_, i) => i * 2),
      params.order,
      Math.max(0, params.demand - params.stock),
    ]),
  ).sort((a, b) => a - b);
  const [mode, setMode] = useState(params === initial ? "final" : "sandbox");
  const test = points.map((order) => replay({ ...params, order }));
  const alt = [
    ...new Set([0, params.order, Math.max(0, params.demand - params.stock)]),
  ].map((order) => ({ order, ...replay({ ...params, order }) }));
  const result = replay(params);
  const names = [
    "Incoming",
    "Fulfilled",
    "Unmet",
    "Expired",
    "Fill rate",
    "Cost index",
  ];
  const row = (x: typeof result, order: number) => [
    order,
    x.sold,
    x.unmet,
    x.expired,
    fill(x.fill),
    amount(x.cost),
  ];
  return (
    <>
      <Title
        title="Scenario simulator"
        sub="Compare inventory policies or test your own assumptions."
      ></Title>
      <div className="switches modes">
        <Modes
          label="Simulation mode"
          active={mode}
          onChange={setMode}
          options={[
            ["development", "Development Replay"],
            ["final", "Final Holdout Simulation"],
            ["sandbox", "Single-day Sandbox"],
          ]}
        />
      </div>
      {mode === "final" ? (
        <Simulation />
      ) : mode === "development" ? (
        <Replay />
      ) : (
        <>
          <div className="strip">
            <div>
              <h2>Single-day sandbox</h2>
              <p>
                Independent example with immediate receipts and end-of-day
                expiry.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button onClick={() => setParams(initial)}>
                <RotateCcw size={15} />
                Reset
              </Button>
              <Button variant="primary" onClick={() => setModal(true)}>
                <Save size={15} />
                Save scenario
              </Button>
            </div>
          </div>
          <div className="phone-stats" aria-live="polite">
            <span>
              Fill rate <b>{fill(result.fill)}</b>
            </span>
            <span>
              Expired <b>{result.expired}</b>
            </span>
            <span>
              Cost index <b>{amount(result.cost)}</b>
            </span>
          </div>
          <div className="sim-layout">
            <Panel
              title="Assumptions"
              sub="Normalized quantities and relative penalties."
              className="slider-panel"
            >
              {controls.map((key, i) => (
                <label key={key} className="slider">
                  <span>
                    {controlNames[key]}
                    <b>{params[key]}</b>
                  </span>
                  <input
                    type="range"
                    aria-label={controlNames[key]}
                    min={i < 3 ? 0 : 0.5}
                    max={i < 3 ? 60 : 5}
                    step={i < 3 ? 1 : 0.5}
                    value={params[key]}
                    onChange={(e) =>
                      setParams({ ...params, [key]: Number(e.target.value) })
                    }
                  />
                  <small>
                    {i < 3 ? "0" : "0.5"}
                    <span>{i < 3 ? "60" : "5"}</span>
                  </small>
                </label>
              ))}
              <div className="fine border-t pt-3">
                All inputs are hypothetical. There are no currency values or
                supplier orders.
              </div>
            </Panel>
            <div className="stack">
              <div className="three">
                <Metric
                  label="Demand filled"
                  value={fill(result.fill)}
                  note={result.sold + " of " + params.demand + " fulfilled"}
                />
                <Metric
                  label="Expired"
                  value={num(result.expired)}
                  note={result.unmet + " unmet demand"}
                />
                <Metric
                  label="Cost index"
                  value={amount(result.cost)}
                  note="Shortage + expiry"
                />
              </div>
              <Panel
                title="Order tradeoff"
                sub="Cost index by incoming quantity"
              >
                <div className="legend">
                  <Key>Scenario cost</Key>
                  <Key color="blue" dashed>
                    Selected quantity · {params.order}
                  </Key>
                </div>
                <Chart
                  labels={points.map(String)}
                  lines={[
                    {
                      name: "Cost index",
                      values: test.map((x) => x.cost),
                      fill: true,
                    },
                  ]}
                  mark={points.indexOf(params.order)}
                  height={255}
                  decimals={1}
                  description={`Assumed incoming quantity ${params.order} gives cost index ${result.cost}.`}
                />
                <div className="chart-foot">
                  <span>Incoming quantity</span>
                  <DataList
                    caption="Order tradeoff"
                    headers={names}
                    rows={test.map((x, i) => row(x, points[i]))}
                  />
                </div>
              </Panel>
              <div className="callout">
                <FlaskConical size={17} />
                <div>
                  <b>Cost calculation</b>
                  <p>
                    {result.unmet} unmet × {params.shortage} + {result.expired}{" "}
                    expired × {params.waste} = {amount(result.cost)}. Perfectly
                    matching demand assumes it is known in advance.
                  </p>
                </div>
              </div>
            </div>
          </div>
          <Panel
            className="queue-panel"
            title="Compare quantities"
            sub="No receipts, your selection and a perfect-information reference. Identical rows appear once."
            side={
              <button className="textlink" onClick={() => go("history")}>
                Decision log <ArrowRight size={14} />
              </button>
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
                    {names.map((n) => (
                      <th key={n}>{n}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {alt.map((a) => (
                    <tr
                      key={a.order}
                      className={a.order === params.order ? "selected-row" : ""}
                    >
                      {row(a, a.order).map((v, j) => (
                        <td key={j}>
                          {v}
                          {j === 0 && a.order === params.order && (
                            <Badge tone="green">Selected</Badge>
                          )}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
          {modal && (
            <Modal
              title="Save scenario"
              sub="Save all five assumptions for replay on this device."
              close={() => setModal(false)}
            >
              <form
                className="form"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!name.trim()) return;
                  const at = new Date().toISOString();
                  save({
                    at,
                    id: "sim-" + at,
                    kind: "scenario",
                    action: "Scenario saved",
                    note: name.trim(),
                    params: { ...params },
                    previous: "New scenario",
                  });
                  setModal(false);
                  setName("");
                }}
              >
                <label>
                  <span className="label">Scenario name</span>
                  <input
                    aria-label="Scenario name"
                    placeholder="e.g. High shortage penalty"
                    value={name}
                    required
                    maxLength={80}
                    onChange={(e) => setName(e.target.value)}
                  />
                </label>
                <div className="flex justify-end gap-2">
                  <Button onClick={() => setModal(false)}>Cancel</Button>
                  <Button
                    variant="primary"
                    type="submit"
                    disabled={!name.trim()}
                  >
                    Save to log
                  </Button>
                </div>
              </form>
            </Modal>
          )}
        </>
      )}
    </>
  );
}
export function Log() {
  const { entries, go, setParams, stored, download } = useApp();
  const [view, setView] = useState<Entry | null>(null),
    [filter, setFilter] = useState("all"),
    [q, setQ] = useState(""),
    [page, setPage] = useState(0);
  const subject = (e: Entry) =>
    e.kind === "review"
      ? `SKU ${e.id.split("-")[1]} · Store ${e.id.split("-")[0]}`
      : "Sandbox";
  const rows = entries.filter(
    (e) =>
      (e.kind === filter || filter === "all") &&
      [subject(e), e.note, e.action, e.id]
        .join(" ")
        .toLowerCase()
        .includes(q.trim().toLowerCase()),
  );
  const date = (e: Entry) =>
    new Date(e.at).toLocaleString("en-GB", {
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  const exportRows = () =>
    download("SIMULATION-decisions-portfolio", [
      [
        "time_utc",
        "type",
        "case",
        "previous",
        "action",
        "note",
        "assumptions",
        "audit_json",
      ],
      ...rows.map((e) => [
        e.at,
        e.kind,
        e.id,
        e.previous,
        e.action,
        e.note,
        e.params ? JSON.stringify(e.params) : "",
        JSON.stringify(e.audit ?? {}),
      ]),
    ]);
  return (
    <>
      <Title
        title="Decision log"
        sub={
          stored
            ? "Local history on this browser · timestamps in your time zone"
            : "Session only · storage unavailable, export before leaving"
        }
      >
        <Button disabled={!rows.length} onClick={exportRows}>
          <Download size={15} />
          Export CSV
        </Button>
        <Button variant="primary" onClick={() => go("replenishment")}>
          Review a case <ArrowRight size={15} />
        </Button>
      </Title>
      <div className="three">
        <Metric
          label="Saved events"
          value={num(entries.length)}
          note="All local entries"
        />
        <Metric
          label="Pairs reviewed"
          value={num(
            new Set(entries.filter((e) => e.kind === "review").map((e) => e.id))
              .size,
          )}
          note="Unique store–SKU pairs"
        />
        <Metric
          label="Scenarios"
          value={num(entries.filter((e) => e.kind === "scenario").length)}
          note="Available to replay"
        />
      </div>
      <section className="panel records">
        <div className="heading">
          <h2>Activity history</h2>
          <div className="controls">
            <SearchBox
              placeholder="Search decisions"
              value={q}
              onChange={(s) => {
                setQ(s);
                setPage(0);
              }}
            />
            <Picker
              label="Entry type"
              value={filter}
              onChange={(s) => {
                setFilter(s);
                setPage(0);
              }}
              options={[
                ["all", "All events"],
                ["review", "Reviews"],
                ["scenario", "Scenarios"],
              ]}
            />
          </div>
        </div>
        {rows.length ? (
          <>
            <div className="mobile-list">
              {rows.slice(page * 10, page * 10 + 10).map((e) => (
                <button key={e.at + e.id} onClick={() => setView(e)}>
                  <span>
                    <b>{subject(e)}</b>
                    <Badge tone="green">{e.action}</Badge>
                  </span>
                  <span>
                    <small>{date(e)}</small>
                    <ChevronRight size={14} />
                  </span>
                  <p>{e.note}</p>
                </button>
              ))}
            </div>
            <div className="scroll records-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Saved at</th>
                    <th>Context</th>
                    <th>Action</th>
                    <th>Reason or name</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {rows.slice(page * 10, page * 10 + 10).map((e) => (
                    <tr key={e.at + e.id} onClick={() => setView(e)}>
                      <td>{date(e)}</td>
                      <td>
                        <button className="textlink" onClick={() => setView(e)}>
                          {subject(e)}
                        </button>
                      </td>
                      <td>
                        <Badge tone={e.kind === "review" ? "green" : "violet"}>
                          {e.action}
                        </Badge>
                      </td>
                      <td className="note-cell">{e.note}</td>
                      <td>
                        <ChevronRight size={14} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager
              count={rows.length}
              page={page}
              size={10}
              onChange={setPage}
            />
          </>
        ) : entries.length ? (
          <Empty
            title="No matching records"
            sub="Try another search or event type."
            action={
              <Button
                onClick={() => {
                  setQ("");
                  setFilter("all");
                  setPage(0);
                }}
              >
                Clear filters
              </Button>
            }
          />
        ) : (
          <Empty
            title="Your first decision will appear here"
            sub="Review a case or save sandbox assumptions. Reopen any entry to revisit the case or replay the scenario. Export CSV before changing devices."
            action={
              <div className="switches">
                <Button variant="primary" onClick={() => go("replenishment")}>
                  Review a case
                </Button>
                <Button
                  onClick={() => {
                    setParams({ ...initial });
                    go("simulator");
                  }}
                >
                  Try the simulator <ArrowRight size={15} />
                </Button>
              </div>
            }
          />
        )}
      </section>
      <div className="callout">
        <Info size={16} />
        <div>
          <b>Private to this browser profile</b>
          <p>
            Events stay in local storage where available and may disappear if
            browser data is cleared. Avoid personal or sensitive notes. Export a
            copy for your records.
          </p>
        </div>
      </div>
      {view && (
        <Modal
          title={subject(view)}
          sub={date(view) + " · Local planner"}
          close={() => setView(null)}
        >
          <dl className="facts">
            <div>
              <dt>Previous</dt>
              <dd>{view.previous}</dd>
            </div>
            <div>
              <dt>Action</dt>
              <dd>{view.action}</dd>
            </div>
            {view.audit && (
              <>
                <div>
                  <dt>Prior → new units</dt>
                  <dd>
                    {view.audit.old ?? "—"} → {view.audit.value ?? "—"}
                  </dd>
                </div>
                <div>
                  <dt>Simulation</dt>
                  <dd>
                    {view.audit.model} · {view.audit.policy} · {view.audit.data}
                  </dd>
                </div>
              </>
            )}
            {view.params &&
              controls.map((key) => (
                <div key={key}>
                  <dt>{controlNames[key]}</dt>
                  <dd>{view.params![key]}</dd>
                </div>
              ))}
          </dl>
          {view.audit && (
            <details>
              <summary>Simulation evidence</summary>
              <p>
                {view.audit.reasonCode} · {view.audit.target} ·{" "}
                {view.audit.assumptions}
              </p>
              <p>
                Weekly sales {num(view.audit.weekly, 3)} · MA7{" "}
                {num(view.audit.forecast, 3)} · candidate{" "}
                {view.audit.proposed ?? "withheld"}
              </p>
              <p>Flagged hours by day {view.audit.history.join(", ")}</p>
            </details>
          )}
          <div className="outlined">
            <h3>{view.kind === "review" ? "Reason" : "Scenario name"}</h3>
            <p className="mt-2">{view.note}</p>
          </div>
          <Button
            className="mt-5"
            variant="primary"
            onClick={() => {
              if (view.params) {
                setParams(view.params);
                go("simulator");
              } else go("replenishment", byId.get(view.id));
            }}
          >
            {view.params ? "Replay scenario" : "Revisit case"}{" "}
            <ArrowRight size={15} />
          </Button>
        </Modal>
      )}
    </>
  );
}
