import { useId, useState, type ReactNode, type ComponentProps } from "react";
import {
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CalendarDays,
  Info,
  MapPin,
  X,
  Search,
  Inbox,
  Table2,
  ArrowUpRight,
  PackageOpen,
  type LucideIcon,
} from "lucide-react";
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import * as Dialog from "@radix-ui/react-dialog";
import * as Select from "@radix-ui/react-select";
import * as Tooltip from "@radix-ui/react-tooltip";
import { cityName, num, type Pair } from "../domain";
import { cities } from "../data";
import { useApp } from "../context";

export const cx = (...args: ClassValue[]) => twMerge(clsx(args));
export function Button({
  variant = "bordered",
  className,
  children,
  ...props
}: ComponentProps<"button"> & {
  variant?: "primary" | "bordered" | "ghost" | "inverse";
}) {
  return (
    <button type="button" className={cx("btn", variant, className)} {...props}>
      {children}
    </button>
  );
}
export function Badge({
  tone = "neutral",
  children,
}: {
  tone?: string;
  children: ReactNode;
}) {
  return <span className={"badge " + tone}>{children}</span>;
}
export function Status({ p }: { p: Pair }) {
  if (!p.rising && !p.persistent) return <Badge>No rule match</Badge>;
  return (
    <Badge tone={p.listing ? "amber" : "blue"}>
      <i />
      {p.listing ? "Check listing" : "Check delivery"}
    </Badge>
  );
}
export function Tip({ text }: { text: string }) {
  return (
    <Tooltip.Root>
      <Tooltip.Trigger asChild>
        <button className="hint" aria-label={text}>
          <Info size={14} />
        </button>
      </Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content sideOffset={6} className="tip">
          {text}
          <Tooltip.Arrow />
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  );
}
export function Picker({
  value,
  options,
  onChange,
  label,
  Icon,
}: {
  value: string;
  options: [string, string][];
  onChange: (s: string) => void;
  label: string;
  Icon?: LucideIcon;
}) {
  return (
    <Select.Root value={value} onValueChange={onChange}>
      <Select.Trigger className="btn bordered picker" aria-label={label}>
        {Icon && <Icon size={16} />}
        <Select.Value />
        <Select.Icon>
          <ChevronDown size={15} />
        </Select.Icon>
      </Select.Trigger>
      <Select.Portal>
        <Select.Content
          position="popper"
          sideOffset={5}
          collisionPadding={8}
          className="menu"
        >
          <Select.Viewport>
            {options.map(([id, title]) => (
              <Select.Item className="option" key={id} value={id}>
                <Select.ItemText>{title}</Select.ItemText>
                <Select.ItemIndicator>
                  <Check size={15} />
                </Select.ItemIndicator>
              </Select.Item>
            ))}
          </Select.Viewport>
        </Select.Content>
      </Select.Portal>
    </Select.Root>
  );
}
export function City() {
  const { city, setCity } = useApp();
  return (
    <Picker
      label="Filter by city"
      Icon={MapPin}
      value={String(city)}
      options={cities.map((c) => [String(c), cityName(c)])}
      onChange={(v) => setCity(+v)}
    />
  );
}
export function Period() {
  const { period, setPeriod } = useApp();
  return (
    <Picker
      label="Reporting window"
      value={String(period)}
      Icon={CalendarDays}
      options={[
        ["90", "28 Mar – 25 Jun"],
        ["28", "29 May – 25 Jun"],
        ["7", "19 – 25 Jun"],
      ]}
      onChange={(v) => setPeriod(+v)}
    />
  );
}
export function Seg({
  active,
  options,
  onChange,
  label,
}: {
  active: string;
  options: [string, string][];
  onChange: (s: string) => void;
  label: string;
}) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map(([k, v]) => (
        <button key={k} aria-pressed={active === k} onClick={() => onChange(k)}>
          {v}
        </button>
      ))}
    </div>
  );
}
export function SearchBox({
  value,
  onChange,
  placeholder = "Search store or SKU",
}: {
  value: string;
  onChange: (s: string) => void;
  placeholder?: string;
}) {
  return (
    <label className="searchbox">
      <Search size={16} />
      <input
        value={value}
        aria-label={placeholder}
        placeholder={placeholder}
        onChange={(e) => onChange(e.target.value)}
      />
      {value && (
        <button aria-label="Clear search" onClick={() => onChange("")}>
          <X size={16} />
        </button>
      )}
    </label>
  );
}
export function Title({
  title,
  sub,
  children,
  tag,
}: {
  title: string;
  sub: ReactNode;
  children?: ReactNode;
  tag?: ReactNode;
}) {
  return (
    <div className="page-head">
      <div>
        <div className="flex flex-wrap items-center gap-3">
          <h1 tabIndex={-1}>{title}</h1>
          {tag}
        </div>
        <p>{sub}</p>
      </div>
      {children && <div className="controls">{children}</div>}
    </div>
  );
}
export function Panel({
  title,
  sub,
  side,
  children,
  className,
}: {
  title: string;
  sub?: ReactNode;
  side?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={cx("panel", className)}>
      <div className="heading">
        <div>
          <h2>{title}</h2>
          {sub && <p>{sub}</p>}
        </div>
        {side}
      </div>
      {children}
    </section>
  );
}
export function Spark({
  values,
  color = "var(--brand)",
  width = 90,
  height = 34,
}: {
  values: number[];
  color?: string;
  width?: number;
  height?: number;
}) {
  const id = useId().replace(/:/g, "");
  const min = Math.min(...values),
    max = Math.max(...values),
    denom = max - min || 1;
  const line = values
    .map(
      (v, i) =>
        ((i * (width - 2)) / (values.length - 1) + 1).toFixed(1) +
        "," +
        (height - 4 - ((v - min) / denom) * (height - 8)).toFixed(1),
    )
    .join(" ");
  return (
    <svg
      aria-hidden="true"
      className="spark"
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="none"
    >
      <defs>
        <linearGradient id={id} x1="0" x2="0" y1="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity=".23" />
          <stop offset="100%" stopColor={color} stopOpacity=".01" />
        </linearGradient>
      </defs>
      <polygon
        fill={`url(#${id})`}
        points={`0,${height} ${line} ${width},${height}`}
      />
      <polyline
        strokeWidth="1.7"
        fill="none"
        stroke={color}
        strokeLinejoin="round"
        strokeLinecap="round"
        points={line}
      />
    </svg>
  );
}
export function Metric({
  label,
  value,
  note,
  tip,
  values,
  tone = "brand",
  Icon,
}: {
  label: string;
  value: string;
  note: ReactNode;
  tip?: string;
  values?: number[];
  tone?: string;
  Icon?: LucideIcon;
}) {
  return (
    <div className="metric">
      <div className="m-caption">
        {Icon && <Icon className={"ink-" + tone} size={16} />}
        <span>{label}</span>
        {tip && <Tip text={tip} />}
      </div>
      <div className="m-value">
        <strong>{value}</strong>
        {values && <Spark values={values} color={`var(--${tone})`} />}
      </div>
      <div className="m-note">{note}</div>
    </div>
  );
}
export function Modal({
  title,
  sub,
  children,
  close,
  side = false,
  className,
}: {
  title: string;
  sub: string;
  children: ReactNode;
  close: () => void;
  side?: boolean;
  className?: string;
}) {
  return (
    <Dialog.Root
      open
      onOpenChange={(open) => {
        if (!open) close();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="overlay" />
        <Dialog.Content
          onOpenAutoFocus={(e) => {
            if (className === "command") {
              e.preventDefault();
              requestAnimationFrame(() =>
                document
                  .querySelector<HTMLInputElement>(".command input")
                  ?.focus(),
              );
            }
          }}
          className={cx("modal", side && "drawer", className)}
        >
          <div className="dialog-head">
            <div>
              <Dialog.Title>{title}</Dialog.Title>
              <Dialog.Description>{sub}</Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <Button variant="ghost" className="icon" aria-label="Close">
                <X size={19} />
              </Button>
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
export function Empty({
  title,
  sub,
  action,
}: {
  title: string;
  sub: string;
  action?: ReactNode;
}) {
  return (
    <div className="empty">
      <Inbox />
      <h3>{title}</h3>
      <p>{sub}</p>
      {action}
    </div>
  );
}
export function DataList({
  headers,
  rows,
  caption = "Chart data",
}: {
  headers: string[];
  rows: (string | number)[][];
  caption?: string;
}) {
  const [show, set] = useState(false);
  return (
    <>
      <button className="textlink small" onClick={() => set(true)}>
        <Table2 size={14} />
        View data
      </button>
      {show && (
        <Modal
          title={caption}
          sub="Values for the selected filters"
          close={() => set(false)}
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
                  {headers.map((x) => (
                    <th key={x}>{x}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={i}>
                    {r.map((v, j) => (
                      <td key={j}>{v}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Modal>
      )}
    </>
  );
}
export function Pager({
  page,
  size,
  count,
  onChange,
}: {
  page: number;
  size: number;
  count: number;
  onChange: (i: number) => void;
}) {
  const pages = Math.ceil(count / size);
  return (
    <div className="pager">
      <span>
        {num(page * size + 1)}–{num(Math.min(count, (page + 1) * size))} of{" "}
        {num(count)}
      </span>
      <div className="flex gap-2 items-center">
        <Button
          className="icon"
          aria-label="Previous page"
          disabled={!page}
          onClick={() => onChange(page - 1)}
        >
          <ChevronLeft size={15} />
        </Button>
        <span>
          {num(page + 1)} / {num(pages)}
        </span>
        <Button
          className="icon"
          aria-label="Next page"
          disabled={page + 1 >= pages}
          onClick={() => onChange(page + 1)}
        >
          <ChevronRight size={15} />
        </Button>
      </div>
    </div>
  );
}
export function PairLink({ p }: { p: Pair }) {
  const { open } = useApp();
  return (
    <button className="pair-link" onClick={() => open(p)}>
      <span className="pack">
        <PackageOpen size={16} />
      </span>
      <span>
        SKU {p.sku}
        <small>Store {p.store}</small>
      </span>
      <ArrowUpRight className="reveal" size={13} />
    </button>
  );
}
export function Trace({ p }: { p: Pair }) {
  return (
    <div className="trace">
      <div>
        {p.history.map((x, i) => (
          <div className="trace-col" key={i}>
            <div
              className={i > 6 ? "fresh" : ""}
              style={{ height: Math.max(x * 3.7, 1) }}
            >
              <small>{x}</small>
            </div>
          </div>
        ))}
      </div>
      <div className="trace-labels">
        <span>12–18 Jun · {p.prior}h</span>
        <span>19–25 Jun · {p.current}h</span>
      </div>
    </div>
  );
}
