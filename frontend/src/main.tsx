import {
  useEffect,
  useState,
  useRef,
  useLayoutEffect,
  Component,
  type ReactNode,
} from "react";
import { createRoot } from "react-dom/client";
import * as Tooltip from "@radix-ui/react-tooltip";
import {
  PanelLeft,
  ChevronRight,
  Search,
  Menu,
  ArrowRight,
  CheckCircle2,
  Sun,
  Moon,
  Database,
  BookOpen,
  MonitorPlay,
  Bell,
  Ellipsis,
  PackageOpen,
  ClipboardCheck,
  FileChartColumn,
  ScanSearch,
} from "lucide-react";
import { Context, links, type Route } from "./context";
import {
  match,
  initial,
  validEvent,
  csvCell,
  type Entry,
  type Pair,
} from "./domain";
import { pairs, byId, watch, leading } from "./data";
import { Button, Modal, SearchBox } from "./components/ui";
import Overview from "./views/Overview";
import Inventory, { Detail } from "./views/Inventory";
import { Forecast, Lost, Monitoring } from "./views/Analysis";
import { Log, Replenishment, Simulator } from "./views/Planning";
import "./style.css";

const source =
  "https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K";
const storageKey = "stockwise.2024-06-25.events.portfolio";
function readEvents() {
  try {
    const data: unknown = JSON.parse(localStorage.getItem(storageKey) || "[]");
    if (Array.isArray(data) && data.every(validEvent))
      return { entries: data as Entry[], stored: true };
  } catch {}
  return { entries: [] as Entry[], stored: false };
}
function readRoute() {
  const [hash, search] = location.hash.slice(1).split("?");
  const page = links.find((x) => x.key === hash) ?? links[0];
  const pair = byId.get(new URLSearchParams(search).get("pair") ?? "");
  return { page, pair };
}
function Mark() {
  return (
    <svg viewBox="0 0 36 36" width="33" height="33" aria-hidden="true">
      <path d="M2 15 10 19V32L2 28Z" fill="#087a61" />
      <path d="M13 10 21 14V32L13 28Z" fill="#059776" />
      <path d="M24 5 32 9V32L24 28Z" fill="#23bc91" />
      <path
        d="M2 15 9 11 17 15 10 19ZM13 10 20 6 28 10 21 14ZM24 5 29 2 36 6 32 9Z"
        fill="#63dbaf"
      />
    </svg>
  );
}
function Method({ close }: { close: () => void }) {
  return (
    <Modal
      title="Data & methodology"
      sub="Independent portfolio project by Youssef Alnasharty"
      close={close}
      side
    >
      <div className="callout">
        <Database size={17} />
        <div>
          <b>FreshRetailNet-50K · Historical analysis</b>
          <p>
            28 Mar – 25 Jun 2024 · 18 cities, 898 stores and 865 products. This
            is a historical snapshot. IDs are coded. Development evaluation
            covers 5–25 Jun 2024. Final holdout covers 26 Jun – 2 Jul 2024. Only
            saved aggregate scores are shown. Inventory outcomes are
            simulations.
          </p>
        </div>
      </div>
      <h3>Availability measures</h3>
      <p>
        One pair-day represents one product at one store on one date. The 4.5
        million pair-days cover 72 million monitored slots. Stockout share =
        total flags ÷ total monitored slots. Affected days have ≥1 flag and full
        windows have all 16.
      </p>
      <h3>Time and units</h3>
      <p>
        The monitored window runs from 06:00 to 22:00, excluding 22:00. Only the
        overview daily sales card uses all 24 hours. Quantities are normalized
        and cannot be interpreted as currency or physical units. Overview
        sparklines show up to 21 recent dates.
      </p>
      <h3>Investigation rules</h3>
      <p>
        19–25 Jun vs 12–18 Jun. A rising pair adds ≥16 flagged hours with ≥3
        affected days and ≥4 clear selling days during the prior 28. Persistent
        means ≥8 hours on ≥5 days in each week. The shortlist is capped at 10
        rising pairs per city. Listing checks require ≥5 full windows in the
        latest week.
      </p>
      <h3>Forecasting</h3>
      <p>
        The historical preview is frozen on 25 Jun. Development diagnostics
        include one-day rules using the same weekday last week or the previous
        seven days’ mean, with no target-day inputs. WAPE divides total absolute
        error by actual volume. Signed bias uses forecast minus observed,
        divided by total observed. MAE is mean absolute error. Zero denominators
        yield N/A.
      </p>
      <Versions />
      <h3>Decision boundary</h3>
      <p>
        True missed demand is unknown. A flag can coincide with sales. All
        scenarios are illustrative. Phase 3 results are development evidence
        only. No production orders or measured financial savings.
      </p>
      <p>
        Aggregated and transformed from{" "}
        <a href={source} target="_blank" rel="noreferrer">
          Dingdong-Inc’s dataset
        </a>{" "}
        under{" "}
        <a
          target="_blank"
          rel="noreferrer"
          href="https://creativecommons.org/licenses/by/4.0/"
        >
          CC BY 4.0
        </a>
        . Final evaluation data excluded.
      </p>
    </Modal>
  );
}
type Popup = "method" | "search" | "nav" | "tour" | Pair | null;
function App() {
  const [where, setWhere] = useState(readRoute);
  const { page, pair } = where;
  const [city, updateCity] = useState(-1),
    [period, setPeriod] = useState(90);
  const [dark, setDark] = useState(() => {
    try {
      return localStorage.getItem("stockwise.portfolio.theme") === "dark";
    } catch {
      return false;
    }
  });
  const [small, setSmall] = useState(false);
  const [popup, setPopup] = useState<Popup>(null);
  const [params, setParams] = useState(initial);
  const [journal, setJournal] = useState(readEvents);
  const [query, setQuery] = useState("");
  const [message, setMessage] = useState("");
  const timeout = useRef<number | undefined>(undefined);
  const focusRef = useRef<HTMLElement | null>(null);
  const close = () => {
    setPopup(null);
    requestAnimationFrame(() =>
      focusRef.current?.focus({ preventScroll: true }),
    );
  };
  const show = (next: Popup) => {
    if (!popup) focusRef.current = document.activeElement as HTMLElement;
    setPopup(next);
  };
  const open = (p: Pair) => show(p);
  const method = () => show("method");
  const search = () => {
    setQuery("");
    show("search");
  };
  const notify = (s: string) => {
    setMessage(s);
    clearTimeout(timeout.current);
    timeout.current = window.setTimeout(() => setMessage(""), 3300);
  };
  const download = (name: string, rows: (string | number)[][]) => {
    const file = new Blob(
      ["\uFEFF" + rows.map((row) => row.map(csvCell).join(",")).join("\r\n")],
      {
        type: "text/csv;charset=utf-8",
      },
    );
    const url = URL.createObjectURL(file);
    const a = document.createElement("a");
    a.href = url;
    a.download = "StockWise-" + name + ".csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
    notify(numRows(rows.length - 1) + " exported to CSV");
  };
  const save = (entry: Entry) => {
    if (
      entry.audit &&
      journal.entries.some((e) => e.audit?.request === entry.audit?.request)
    )
      return;
    const entries = [entry, ...journal.entries];
    let stored = journal.stored;
    try {
      if (stored) {
        const disk = readEvents();
        if (
          !disk.stored ||
          JSON.stringify(disk.entries) !== JSON.stringify(journal.entries)
        ) {
          notify("Storage changed in another tab. Reload before saving.");
          return;
        }
        localStorage.setItem(storageKey, JSON.stringify(entries));
      }
    } catch {
      stored = false;
    }
    setJournal({ entries, stored });
    notify(
      (entry.kind === "review" ? "Review" : "Scenario") +
        (stored ? " saved in decision log" : " saved for this session only"),
    );
  };
  function go(route: Route, p?: Pair) {
    setPopup(null);
    const path = "#" + route + (p ? "?pair=" + p.id : "");
    if (location.hash === path) {
      window.scrollTo(0, 0);
      return;
    }
    location.hash = path;
  }
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    try {
      localStorage.setItem(
        "stockwise.portfolio.theme",
        dark ? "dark" : "light",
      );
    } catch {}
  }, [dark]);
  useEffect(() => {
    const route = () => {
      setPopup(null);
      setWhere(readRoute());
      window.scrollTo(0, 0);
      setTimeout(
        () => document.querySelector("h1")?.focus({ preventScroll: true }),
        20,
      );
    };
    const key = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (!document.querySelector('[role="dialog"]')) {
          focusRef.current = document.activeElement as HTMLElement;
          setQuery("");
          setPopup("search");
        }
      }
    };
    window.addEventListener("hashchange", route);
    window.addEventListener("keydown", key);
    return () => {
      window.removeEventListener("hashchange", route);
      window.removeEventListener("keydown", key);
    };
  }, []);
  useEffect(() => {
    document.title = page.name + " · StockWise";
  }, [page]);
  const nav = (
    <>
      <nav aria-label="Workspace navigation">
        {["Workspace", "Analysis", "Planning"].map((g) => (
          <div key={g} className="nav-set">
            <div className="kicker">{g}</div>
            {links
              .filter((l) => l.group === g)
              .map(({ key, Icon, name }) => (
                <button
                  key={key}
                  onClick={() => go(key)}
                  title={name}
                  aria-label={small && !popup ? name : undefined}
                  aria-current={page.key === key ? "page" : undefined}
                >
                  <Icon size={18} />
                  <span>{name}</span>
                  {key === "alerts" && <b>{watch.length}</b>}
                </button>
              ))}
          </div>
        ))}
      </nav>
      <div className="sidebar-end">
        <button
          className="nav-action"
          onClick={() => show("tour")}
          title="Quick tour"
        >
          <MonitorPlay size={17} />
          <span>Quick tour</span>
        </button>
        <button className="nav-action" onClick={method} title="Methodology">
          <BookOpen size={17} />
          <span>Methodology</span>
        </button>
        <button className="snapshot" onClick={method} title="Study timeline">
          <Database size={17} />
          <span>
            Portfolio 3.1<small>Historical study</small>
          </span>
          <ChevronRight size={14} />
        </button>
      </div>
    </>
  );
  const screen = () => {
    switch (page.key) {
      case "overview":
        return <Overview />;
      case "inventory":
        return <Inventory key="inventory" />;
      case "alerts":
        return <Inventory key="alerts" alertMode />;
      case "forecast":
        return <Forecast />;
      case "lost-sales":
        return <Lost />;
      case "monitoring":
        return <Monitoring />;
      case "replenishment":
        return <Replenishment key={pair?.id ?? "default"} pair={pair} />;
      case "simulator":
        return <Simulator />;
      case "history":
        return <Log />;
    }
  };
  const quickPages = links.filter((l) =>
    l.name.toLowerCase().includes(query.trim().toLowerCase()),
  );
  const quickPairs = query.trim()
    ? pairs.filter((p) => match(query, p)).slice(0, 8)
    : watch.slice(0, 3);
  return (
    <Context.Provider
      value={{
        city,
        setCity: updateCity,
        period,
        setPeriod,
        dark,
        open,
        go,
        entries: journal.entries,
        stored: journal.stored,
        save,
        notify,
        download,
        params,
        setParams,
        method,
      }}
    >
      <div className={"app" + (small ? " collapsed" : "")}>
        <a
          className="skip"
          href="#content"
          onClick={(e) => {
            e.preventDefault();
            document.querySelector("h1")?.focus();
          }}
        >
          Skip to content
        </a>
        <aside className="sidebar">
          <button
            className="brand"
            onClick={() => go("overview")}
            aria-label="StockWise home"
          >
            <Mark />
            <span>StockWise</span>
          </button>
          {nav}
        </aside>
        <header className="topbar">
          <div className="crumbs">
            <Button
              variant="ghost"
              className="icon desktop-only"
              aria-label="Toggle sidebar"
              onClick={() => setSmall((v) => !v)}
            >
              <PanelLeft size={18} />
            </Button>
            <Button
              variant="ghost"
              className="icon mobile-only"
              aria-label="Open navigation"
              onClick={() => show("nav")}
            >
              <Menu size={20} />
            </Button>
            <div className="brand mobile-only">
              <Mark />
              <span>StockWise</span>
            </div>
            <i />
            <span>{page.group}</span>
            <ChevronRight size={14} />
            <b>{page.name}</b>
          </div>
          <div className="toolbar">
            <button
              title="Ctrl or ⌘ + K"
              className="global-search"
              onClick={search}
              aria-label="Search SKU, store, page… Ctrl K"
            >
              <Search size={16} />
              <span>Search SKU, store, page…</span>
              <kbd>Ctrl K</kbd>
            </button>
            <Button
              variant="ghost"
              className="icon"
              aria-label={dark ? "Light mode" : "Dark mode"}
              onClick={() => setDark((v) => !v)}
            >
              {dark ? <Sun size={18} /> : <Moon size={18} />}
            </Button>
            <Button
              variant="ghost"
              className="icon desktop-only"
              aria-label="Open alerts"
              onClick={() => go("alerts")}
            >
              <Bell size={18} />
              <i className="bell-dot" />
            </Button>
            <button
              className="avatar"
              title="Project guide · Youssef Alnasharty"
              aria-label="YA · Project guide"
              onClick={() => show("tour")}
            >
              YA
            </button>
          </div>
        </header>
        <main id="content">
          {screen()}
          <footer>
            <span>
              StockWise <span>·</span> Historical study by Youssef Alnasharty
            </span>
            <span>
              <a href={source} target="_blank" rel="noreferrer">
                FreshRetailNet-50K
              </a>{" "}
              · Dingdong-Inc ·{" "}
              <a
                href="https://creativecommons.org/licenses/by/4.0/"
                target="_blank"
                rel="noreferrer"
              >
                CC BY 4.0
              </a>{" "}
              · Adapted data
            </span>
          </footer>
        </main>
        <nav className="bottom-nav" aria-label="Quick navigation">
          {[links[0], links[1], links[2], links[7]].map(
            ({ key, name, Icon }) => (
              <button
                key={key}
                aria-current={page.key === key ? "page" : undefined}
                onClick={() => go(key)}
              >
                <Icon size={19} />
                {key === "inventory"
                  ? "Inventory"
                  : key === "simulator"
                    ? "Simulator"
                    : name}
              </button>
            ),
          )}
          <button onClick={() => show("nav")}>
            <Ellipsis size={19} />
            More
          </button>
        </nav>
        {message && (
          <div className="toast" role="status">
            <CheckCircle2 size={17} />
            {message}
          </div>
        )}
        {popup === "nav" && (
          <Modal
            className="nav-modal"
            title="StockWise"
            sub="Planning workspace"
            close={close}
            side
          >
            {nav}
          </Modal>
        )}
        {popup === "method" && <Method close={close} />}
        {popup === "tour" && (
          <Modal
            title="A 90-second walkthrough"
            sub="StockWise · a retail analytics project by Youssef Alnasharty"
            close={close}
          >
            <div className="tour">
              <p>
                Can a network improve while a single product vanishes from every
                sampled store? Follow SKU 751 from a signal to a planner’s
                decision.
              </p>
              <button onClick={() => open(leading)}>
                <ScanSearch />
                <span>
                  <b>01 · Inspect SKU 751</b>
                  <small>Compare 3 flagged hours with 112 at store 636.</small>
                </span>
                <ChevronRight size={16} />
              </button>
              <button onClick={() => go("replenishment", leading)}>
                <ClipboardCheck />
                <span>
                  <b>02 · Record a decision</b>
                  <small>
                    Check the listing before considering a new order.
                  </small>
                </span>
                <ChevronRight size={16} />
              </button>
              <button onClick={() => go("forecast")}>
                <FileChartColumn />
                <span>
                  <b>03 · Check the holdout</b>
                  <small>
                    Compare rolling and frozen errors. Does the lowest error
                    identify the selected model?
                  </small>
                </span>
                <ChevronRight size={16} />
              </button>
              <button onClick={() => go("simulator")}>
                <FileChartColumn />
                <span>
                  <b>04 · Compare policies</b>
                  <small>
                    Compare Buffer with MA7. Check why waste rules out a
                    recommendation.
                  </small>
                </span>
                <ChevronRight size={16} />
              </button>
              <button className="textlink" onClick={method}>
                How the data was verified <ArrowRight size={15} />
              </button>
            </div>
          </Modal>
        )}
        {popup === "search" && (
          <Modal
            className="command"
            title="Search workspace"
            sub="Jump to a page or inspect a store–SKU pair."
            close={close}
          >
            <SearchBox
              placeholder="Try SKU 751, Store 636 or 636-751"
              value={query}
              onChange={setQuery}
            />
            <div className="results">
              {quickPairs.length > 0 && (
                <div className="kicker">Cases · all cities</div>
              )}
              {quickPairs.map((p) => (
                <button key={p.id} onClick={() => open(p)}>
                  <PackageOpen size={16} />
                  SKU {p.sku} · Store {p.store}
                  <small>{p.current}h flagged</small>
                </button>
              ))}
              {!!quickPages.length && <div className="kicker">Pages</div>}
              {quickPages.map(({ name, Icon, key }) => (
                <button key={key} onClick={() => go(key)}>
                  <Icon size={16} />
                  {name}
                  <ChevronRight size={14} />
                </button>
              ))}
              {!quickPages.length && !quickPairs.length && (
                <p>No results. Try a different SKU, store or page.</p>
              )}
            </div>
          </Modal>
        )}
        {popup && typeof popup === "object" && (
          <Detail pair={popup} close={close} />
        )}
      </div>
    </Context.Provider>
  );
}
function numRows(n: number) {
  return n.toLocaleString("en-US") + " row" + (n === 1 ? "" : "s");
}
class ErrorBoundary extends Component<
  { children: ReactNode },
  { error: boolean }
> {
  state = { error: false };
  static getDerivedStateFromError() {
    return { error: true };
  }
  render() {
    return this.state.error ? (
      <div className="empty">
        <h2>Unable to display this view</h2>
        <p>Reopen the verified local report to restore the snapshot.</p>
        <Button onClick={() => location.reload()}>Reload</Button>
      </div>
    ) : (
      this.props.children
    );
  }
}
createRoot(document.getElementById("root")!).render(
  <ErrorBoundary>
    <Tooltip.Provider delayDuration={200}>
      <App />
    </Tooltip.Provider>
  </ErrorBoundary>,
);

import "./portfolio.css";
import { Versions } from "./views/Versions";
