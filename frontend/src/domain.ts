export type RawPair = [
  number,
  number,
  number,
  number,
  string,
  number,
  number,
  number,
  number,
];
export type Snapshot = {
  pairs: RawPair[];
  days: [number, string, number, number, number, number, number, number][];
  hours: number[][];
  scores: number[][];
};
export const total = (arr: number[]) => arr.reduce((a, b) => a + b, 0);
export const avg = (arr: number[]) => total(arr) / arr.length;
export const num = (x: number, p = 0) =>
  x.toLocaleString("en-US", {
    minimumFractionDigits: p,
    maximumFractionDigits: p,
  });
export const pct = (x: number, p = 2) => num(100 * x, p) + "%";
export const signed = (x: number) => (x > 0 ? "+" : "") + x;
export const code = (x: number) => String(x).padStart(2, "0");
export const day = (date: string) =>
  new Date(date + "T12:00:00Z").toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  });
export const cityName = (x: number) =>
  x === -1 ? "All cities" : "City " + code(x);
export function decode([
  city,
  store,
  sku,
  category,
  trace,
  priorQty,
  qty,
  active,
  short,
]: RawPair) {
  const history = Array.from(trace, (c) => c.charCodeAt(0) - 65);
  const last = history.slice(7),
    before = history.slice(0, 7);
  const current = total(last),
    prior = total(before),
    delta = current - prior;
  const affected = last.filter((v) => v > 0).length,
    full = last.filter((v) => v === 16).length;
  const rising = delta >= 16 && affected >= 3 && active >= 4;
  const persistent = [before, last].every(
    (seq) => seq.filter((x) => x >= 8).length >= 5,
  );
  return {
    city,
    store,
    sku,
    id: store + "-" + sku,
    category,
    history,
    priorQty,
    qty,
    active,
    current,
    prior,
    delta,
    affected,
    full,
    rising,
    persistent,
    listing: full >= 5,
    short: !!short,
  };
}
export type Pair = ReturnType<typeof decode>;
export function order(a: Pair, b: Pair) {
  return (
    b.delta - a.delta ||
    b.current - a.current ||
    a.store - b.store ||
    a.sku - b.sku
  );
}
export function match(q: string, p: Pair) {
  const search = q.trim().toLowerCase();
  if (!search) return true;
  return search.startsWith("store")
    ? String(p.store).includes(search.slice(5).trim())
    : search.startsWith("sku")
      ? String(p.sku).includes(search.slice(3).trim())
      : p.id.includes(search);
}
export function getDays(data: Snapshot, city: number, period: number) {
  const map = new Map<
    string,
    {
      date: string;
      n: number;
      flags: number;
      affected: number;
      full: number;
      sales: number;
      window: number;
    }
  >();
  for (const [c, date, n, flags, affected, full, sales, win] of data.days) {
    if (city !== -1 && c !== city) continue;
    const v = map.get(date) ?? {
      date,
      n: 0,
      flags: 0,
      affected: 0,
      full: 0,
      sales: 0,
      window: 0,
    };
    v.n += n;
    v.flags += flags;
    v.affected += affected;
    v.full += full;
    v.sales += sales;
    v.window += win;
    map.set(date, v);
  }
  return [...map.values()].slice(-period).map((v) => ({
    ...v,
    rate: v.flags / (v.n * 16),
    incidence: v.affected / v.n,
    intensity: v.full / v.n,
    mean: v.sales / v.n,
    win: v.window / v.n,
  }));
}
export function getHours(data: Snapshot, city: number, period: number) {
  const bins = Array.from({ length: 16 }, (_, i) => ({
    h: i + 6,
    n: 0,
    flagged: 0,
    mixed: 0,
  }));
  for (const [c, days, h, n, f, m] of data.hours) {
    if ((city !== -1 && city !== c) || days !== period) continue;
    const v = bins[h - 6];
    v.n += n;
    v.flagged += f;
    v.mixed += m;
  }
  return bins.map((v) => ({ ...v, rate: v.flagged / v.n }));
}
// Fixed rule preview. Future values always come from the same seven pre-cutoff observations.
export function projection(past: number[], repeat: boolean) {
  return Array.from({ length: 7 }, (_, i) => {
    const values = [7, 14, 21, 28].map((j) => past[past.length - j + i]);
    return {
      value: repeat ? values[0] : avg(past.slice(-7)),
      low: Math.min(...values),
      high: Math.max(...values),
    };
  });
}
export function performance(data: Snapshot, city: number, clear: boolean) {
  const rows = data.scores.filter(
    ([c, , cl]) => (city === -1 || city === c) && (!clear || cl === 1),
  );
  const aggregate = (subset: number[][]) => {
    const sum = (i: number) => total(subset.map((r) => r[i]));
    const n = sum(3),
      truth = sum(4);
    return [5, 7].map((i) => ({
      n,
      wape: truth ? sum(i) / truth : null,
      bias: truth ? sum(i + 1) / truth : null,
      mae: n ? sum(i) / (n * 7e6) : null,
    }));
  };
  return {
    pooled: aggregate(rows),
    daily: Array.from({ length: 21 }, (_, i) =>
      aggregate(rows.filter((r) => r[1] === i)),
    ),
    folds: [0, 1, 2].map((i) =>
      aggregate(rows.filter((r) => Math.floor(r[1] / 7) === i)),
    ),
  };
}

export type Assumptions = {
  demand: number;
  stock: number;
  order: number;
  shortage: number;
  waste: number;
};
export const initial: Assumptions = {
  demand: 30,
  stock: 8,
  order: 16,
  shortage: 2,
  waste: 1,
};
export function replay(p: Assumptions) {
  const { stock, order, demand, shortage, waste } = p;
  if (Object.values(p).some((x) => !Number.isFinite(x) || x < 0))
    throw new RangeError("Invalid inputs");
  const offered = stock + order;
  const sold = Math.min(demand, offered);
  const unmet = demand - sold,
    expired = offered - sold;
  return {
    unmet,
    expired,
    sold,
    offered,
    fill: demand ? sold / demand : null,
    cost: unmet * shortage + expired * waste,
  };
}

export type Entry = {
  at: string;
  id: string;
  kind: "review" | "scenario";
  action: string;
  note: string;
  previous: string;
  params?: Assumptions;
  audit?: {
    request: string;
    actor: string;
    model: string;
    policy: string;
    data: string;
    target: string;
    history: number[];
    weekly: number;
    forecast: number;
    proposed: number | null;
    old: number | null;
    value: number | null;
    assumptions: string;
    reasonCode: string;
    interval: null;
    scenario: string;
  };
};
export function validEvent(row: unknown): row is Entry {
  if (!row || typeof row !== "object") return false;
  const e = row as Entry;
  return (
    [e.id, e.note, e.previous, e.action, e.at].every(
      (x) => typeof x === "string",
    ) &&
    Number.isFinite(Date.parse(e.at)) &&
    ((e.kind === "review" && /^\d+-\d+$/.test(e.id)) ||
      (e.kind === "scenario" &&
        e.params != null &&
        Object.keys(initial).every(
          (k) =>
            Number.isFinite(e.params![k as keyof Assumptions]) &&
            e.params![k as keyof Assumptions] >= 0,
        )))
  );
}
export function csvCell(value: string | number) {
  const s =
    typeof value === "string" && /^[\s]*[=+\-@]/.test(value)
      ? "'" + value
      : String(value);
  return '"' + s.replaceAll('"', '""') + '"';
}

export const affectedThresholds = [2, 3, 5];
export const hourThresholds = [8, 16, 24];

export function sensitivity(scope: readonly Pair[]) {
  const ranked = [...scope].sort(order);
  const reference = new Set(
    ranked
      .filter((p) => p.rising)
      .slice(0, 10)
      .map((p) => p.id),
  );
  const persistent = ranked.filter((p) => p.persistent).length;
  return affectedThresholds.flatMap((days) =>
    hourThresholds.map((hours) => {
      const hits = ranked.filter(
        (p) => p.active >= 4 && p.affected >= days && p.delta >= hours,
      );
      const top = hits.slice(0, 10);
      const intersection = top.filter((p) => reference.has(p.id)).length;
      const union = top.length + reference.size - intersection;
      const overlap = hits.filter((p) => p.persistent).length;
      return {
        min_days: days,
        extra_h: hours,
        min_active: 4,
        support: scope.length,
        rising_count: hits.length,
        persistent_count: persistent,
        overlap_count: overlap,
        distinct_alerts: hits.length + persistent - overlap,
        top_count: top.length,
        reference_count: reference.size,
        top_intersection: intersection,
        top_union: union,
        jaccard: union ? intersection / union : null,
      };
    }),
  );
}
