import { useState, useMemo, useEffect } from "react";
import {
  ArrowRight,
  ArrowUpDown,
  ChevronRight,
  Download,
  Info,
  Layers3,
} from "lucide-react";
import { type Pair, match, num, pct, signed, cityName, order } from "../domain";
import { pairs, watch, alerts, peers } from "../data";
import { useApp } from "../context";
import {
  Badge,
  Button,
  City,
  Empty,
  Modal,
  Pager,
  PairLink,
  Picker,
  SearchBox,
  Spark,
  Status,
  Title,
  Trace,
} from "../components/ui";

import RuleSensitivity from "./RuleSensitivity";

export function Detail({ pair: p, close }: { pair: Pair; close: () => void }) {
  const { go, entries } = useApp();
  const all = peers(p.sku),
    unavailable = all.filter((q) => q.current === 112).length;
  const event = entries.find((e) => e.kind === "review" && e.id === p.id);
  return (
    <Modal
      title={`SKU ${p.sku} · Store ${p.store}`}
      sub={`${cityName(p.city)} / Category ${p.category} / 19–25 Jun 2024`}
      close={close}
      side
    >
      <div className="flex flex-wrap gap-2 items-center">
        <Status p={p} />
        {p.rising && <Badge tone="amber">Rising</Badge>}
        {p.persistent && <Badge tone="violet">Persistent</Badge>}
      </div>
      <div className="detail-kpis">
        <div>
          Flagged hours<b>{p.current} / 112</b>
        </div>
        <div>
          Weekly change
          <b className={p.delta > 0 ? "ink-amber" : ""}>{signed(p.delta)}h</b>
        </div>
        <div>
          Window sales<b>{num(p.qty, 2)}</b>
        </div>
      </div>
      <div className="outlined">
        <h3>Daily flagged hours</h3>
        <Trace p={p} />
      </div>
      <div className="callout">
        <Info size={17} />
        <div>
          <h3>
            {p.listing
              ? "Verify the active listing"
              : p.rising || p.persistent
                ? "Review delivery timing"
                : "Review the evidence"}
          </h3>
          <p>
            {p.listing
              ? "Confirm the assortment dates and check the inventory feed before considering more stock."
              : p.rising || p.persistent
                ? "Check delivery and shelf-restocking records against the hours flagged."
                : "No alert rule matched. A clear window alone cannot confirm unconstrained demand."}
          </p>
        </div>
      </div>
      <h3>Evidence behind this case</h3>
      <dl className="facts">
        <div>
          <dt>Affected days this week</dt>
          <dd>{p.affected} / 7</dd>
        </div>
        <div>
          <dt>Fully flagged days</dt>
          <dd>{p.full} / 7</dd>
        </div>
        <div>
          <dt>Prior clear days with sales</dt>
          <dd>{p.active} / 28</dd>
        </div>
        <div>
          <dt>Prior week sales · normalized</dt>
          <dd>{num(p.priorQty, 2)}</dd>
        </div>
        <div>
          <dt>All 112h flagged · SKU {p.sku} across cities</dt>
          <dd>
            {unavailable} / {all.length} stores
          </dd>
        </div>
      </dl>
      <p>
        All sales here use the monitored window, 06:00–22:00. The public data
        contains no verified on-hand quantities.
      </p>
      {event && (
        <div className="callout">
          <Info size={16} />
          <div>
            <strong>{event.action}</strong>
            <p>{event.note}</p>
          </div>
        </div>
      )}
      <div className="drawer-actions">
        <Button onClick={close}>Close</Button>
        <Button variant="primary" onClick={() => go("replenishment", p)}>
          Review decision <ArrowRight size={16} />
        </Button>
      </div>
    </Modal>
  );
}

export default function Inventory({
  alertMode = false,
}: {
  alertMode?: boolean;
}) {
  const { city, setCity, open, download } = useApp();
  const [filter, setFilter] = useState(alertMode ? "short" : "all"),
    [search, setSearch] = useState(""),
    [page, setPage] = useState(0),
    [sort, setSort] = useState(alertMode ? "change" : "sales"),
    [kind, setKind] = useState("any");
  useEffect(() => {
    setPage(0);
  }, [city]);
  const size = 10;
  const base = alertMode ? alerts : pairs;
  const inCity = useMemo(
    () => (city === -1 ? base : base.filter((p) => p.city === city)),
    [city, base],
  );
  const groups = useMemo(
    () => ({
      short: watch.filter((p) => city === -1 || p.city === city),
      rising: inCity.filter((p) => p.rising),
      persistent: inCity.filter((p) => p.persistent),
      both: inCity.filter((p) => p.rising && p.persistent),
      all: inCity,
    }),
    [inCity, city],
  );
  const rows = useMemo(
    () =>
      groups[filter as keyof typeof groups]
        .filter(
          (p) =>
            match(search, p) &&
            (kind === "any" || (kind === "listing" ? p.listing : !p.listing)),
        )
        .sort(
          (a, b) =>
            (sort === "current"
              ? b.current - a.current
              : sort === "sales"
                ? b.qty - a.qty
                : sort === "sku"
                  ? a.sku - b.sku
                  : 0) || order(a, b),
        ),
    [groups, filter, kind, sort, search],
  );
  const reset = () => {
    setPage(0);
    setSearch("");
    setFilter(alertMode ? "short" : "all");
    setCity(-1);
    setKind("any");
    setSort(alertMode ? "change" : "sales");
  };
  const select = (key: string) => {
    setFilter(key);
    setPage(0);
  };
  const getLabel = (p: Pair) =>
    p.rising && p.persistent
      ? "Both"
      : p.persistent
        ? "Persistent"
        : p.rising
          ? "Rising"
          : "—";
  const notes: Record<string, string> = {
    short:
      "Up to 10 rising cases per city, ranked by additional hours flagged.",
    rising:
      "At least 16 more hours, 3 affected days and 4 earlier clear days with sales.",
    persistent:
      "At least 8 hours flagged on 5 or more days in each of the last two weeks.",
    both: "These cases meet both rules and count only once in the combined list.",
    all: "All matching pairs across both rules, with overlapping alerts counted once.",
  };
  const exportRows = () =>
    download((alertMode ? "alerts" : "inventory") + "-" + filter, [
      [
        "period",
        "city",
        "store",
        "sku",
        "category",
        "prior_hours",
        "current_hours",
        "delta_h",
        "sales_window_norm",
        "rule",
        "shortlist",
        "listing_check",
      ],
      ...rows.map((p) => [
        "2024-06-19/25",
        p.city,
        p.store,
        p.sku,
        p.category,
        p.prior,
        p.current,
        p.delta,
        p.qty,
        getLabel(p),
        +p.short,
        +p.listing,
      ]),
    ]);
  return (
    <>
      <Title
        title={alertMode ? "Alerts" : "Inventory explorer"}
        sub={
          alertMode
            ? "Review changes in availability between 12–18 and 19–25 Jun 2024."
            : "Sampled store–SKU pairs · 19–25 Jun 2024 vs the prior week"
        }
      >
        <City />
        {alertMode && <RuleSensitivity />}
        <Button disabled={!rows.length} variant="primary" onClick={exportRows}>
          <Download size={16} />
          Export CSV
        </Button>
      </Title>
      <div className="scope3">
        {alertMode ? (
          <>
            Network · {num(watch.length)} shortlisted cases from{" "}
            {num(alerts.length)} unique alerts. Up to ten rising pairs per city.
            Overlapping rules count once.
          </>
        ) : (
          <>
            Search by store, SKU or pair ID (636-751). Filters apply to the CSV
            · {num(rows.length)} matching pairs
          </>
        )}
      </div>
      {alertMode && (
        <div className="alert-stats">
          {[
            ["short", "Shortlist", "Up to 10 per city"],
            ["rising", "Rising", "Weekly deterioration"],
            ["persistent", "Persistent", "Two weeks of exposure"],
            ["both", "Both rules", "Overlapping cases"],
            ["all", "All alerts", "Unique pairs"],
          ].map(([k, title, sub]) => (
            <button
              key={k}
              aria-pressed={filter === k}
              onClick={() => select(k)}
            >
              <span>{title}</span>
              <b>{num(groups[k as keyof typeof groups].length)}</b>
              <small>{sub}</small>
            </button>
          ))}
        </div>
      )}
      <section className="panel records">
        <div className="heading">
          <div>
            <h2>
              {alertMode ? "Alert queue" : "Store & product availability"}{" "}
              <span className="count">{num(rows.length)}</span>
            </h2>
            <p>
              {alertMode
                ? notes[filter]
                : "Sales are normalized. Availability flags do not measure stock on hand."}
            </p>
          </div>
          <button className="textlink" onClick={reset}>
            Reset filters
          </button>
        </div>
        <div className="filterbar">
          <SearchBox
            value={search}
            onChange={(q) => {
              setPage(0);
              setSearch(q);
            }}
          />
          {alertMode ? (
            <Picker
              label="Review type"
              value={kind}
              Icon={Layers3}
              onChange={(s) => {
                setPage(0);
                setKind(s);
              }}
              options={[
                ["any", "All checks"],
                ["listing", "Check listing"],
                ["delivery", "Check delivery"],
              ]}
            />
          ) : (
            <Picker
              label="Alert rule"
              Icon={Layers3}
              value={filter}
              onChange={select}
              options={[
                ["all", "All pairs"],
                ["rising", "Rising"],
                ["persistent", "Persistent"],
                ["both", "Both rules"],
                ["short", "Shortlist"],
              ]}
            />
          )}
          <Picker
            label="Sort results"
            Icon={ArrowUpDown}
            value={sort}
            onChange={(s) => {
              setPage(0);
              setSort(s);
            }}
            options={[
              ["current", "Most hours"],
              ["change", "Largest increase"],
              ["sales", "Highest sales"],
              ["sku", "SKU ID"],
            ]}
          />
        </div>
        {rows.length ? (
          <>
            <div className="mobile-list">
              {rows.slice(page * size, page * size + size).map((p) => (
                <button key={p.id} onClick={() => open(p)}>
                  <span>
                    <b>
                      SKU {p.sku} · Store {p.store}
                    </b>
                    {alertMode ? (
                      <Status p={p} />
                    ) : (
                      <b>{num(p.qty, 2)} norm.</b>
                    )}
                  </span>
                  <span>
                    <small>
                      {cityName(p.city)} ·{" "}
                      {alertMode ? getLabel(p) : "Category " + p.category}
                    </small>
                    <small>
                      {p.current}h flagged · {signed(p.delta)}h
                    </small>
                  </span>
                </button>
              ))}
            </div>
            <div className="scroll records-wrap">
              <table className="records-table">
                <thead>
                  <tr>
                    <th>SKU & store</th>
                    <th>City</th>
                    <th>{alertMode ? "Rule" : "Category"}</th>
                    <th>Prior</th>
                    <th>Flagged</th>
                    <th>Change</th>
                    <th>{alertMode ? "14 days" : "Sales"}</th>
                    <th>{alertMode ? "Next step" : "Hour share"}</th>
                    <th aria-label="Open" />
                  </tr>
                </thead>
                <tbody>
                  {rows.slice(page * size, (page + 1) * size).map((p) => (
                    <tr key={p.id} onClick={() => open(p)}>
                      <td>
                        <PairLink p={p} />
                      </td>
                      <td>{cityName(p.city)}</td>
                      <td>
                        {alertMode ? (
                          <Badge tone={p.persistent ? "violet" : "neutral"}>
                            {getLabel(p)}
                          </Badge>
                        ) : (
                          "#" + p.category
                        )}
                      </td>
                      <td>{p.prior}h</td>
                      <td>
                        <b>{p.current}h</b>
                      </td>
                      <td
                        className={
                          p.delta > 0
                            ? "ink-amber"
                            : p.delta < 0
                              ? "ink-brand"
                              : ""
                        }
                      >
                        {signed(p.delta)}h
                      </td>
                      <td>
                        {alertMode ? (
                          <Spark values={p.history} width={69} height={24} />
                        ) : (
                          num(p.qty, 2)
                        )}
                      </td>
                      <td>
                        {alertMode ? (
                          <Status p={p} />
                        ) : (
                          <div className="meter">
                            <i>
                              <b
                                style={{ width: (p.current / 112) * 100 + "%" }}
                              />
                            </i>
                            {pct(p.current / 112, 1)}
                          </div>
                        )}
                      </td>
                      <td>
                        <ChevronRight size={15} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager
              page={page}
              size={size}
              count={rows.length}
              onChange={setPage}
            />
          </>
        ) : (
          <Empty
            title="No matching items"
            sub="Check the store or SKU number, or broaden your filters."
            action={<Button onClick={reset}>Reset filters</Button>}
          />
        )}
      </section>
      <div className="callout">
        <Info size={17} />
        <div>
          <b>
            {alertMode
              ? "How to interpret these checks"
              : "What the numbers mean"}
          </b>
          <p>
            {alertMode
              ? "A listing check means at least 5 fully flagged days this week. The rules prioritize investigation and do not authorize an order."
              : "Each week covers 112 monitored hours per pair. Sales cover the same window. Search for a number, “SKU 751”, “Store 636” or a pair such as “636-751”."}
          </p>
        </div>
      </div>
    </>
  );
}
