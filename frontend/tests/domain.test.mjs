import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import {
  decode,
  order,
  total,
  match,
  getDays,
  getHours,
  performance,
  projection,
  replay,
  initial,
  validEvent,
  csvCell,
} from "../src/domain.ts";

const raw = readFileSync(new URL("../src/generated/snapshot.json", import.meta.url));
const manifest = JSON.parse(readFileSync(new URL("../src/generated/manifest.json", import.meta.url)));
const data = JSON.parse(raw);
const pairs = data.pairs.map(decode).sort(order);
test("train snapshot digest", () => {
  assert.equal(createHash("sha256").update(raw).digest("hex"), manifest.snapshot_sha256);
  assert.equal(manifest.split, "train");
  assert.equal(new Set(pairs.map((p) => p.id)).size, 50000);
});
test("all 14 slot counts are bounded", () => {
  assert(pairs.every((p) => p.history.length === 14 && p.history.every((v) => v >= 0 && v <= 16)));
});
test("shortlist stays separate from uncapped alerts", () => {
  const a = pairs.filter((p) => p.rising),
    b = pairs.filter((p) => p.persistent);
  assert.equal(a.length, 8271);
  assert.equal(b.length, 350);
  assert.equal(b.filter((p) => p.rising).length, 39);
  assert.equal(new Set([...a, ...b].map((p) => p.id)).size, 8582);
  const shortlist = pairs.filter((p) => p.short);
  assert.equal(shortlist.length, 173);
  assert.equal(shortlist[0].id, "636-751");
  for (let c = 0; c < 18; c++) {
    assert.deepEqual(
      shortlist.filter((p) => p.city === c),
      a.filter((p) => p.city === c).slice(0, 10),
    );
  }
});
test("all sampled stores for 751 are comparable", () => {
  const target = pairs.filter((p) => match("SKU 751", p));
  assert.deepEqual(
    target.map((p) => [p.store, p.prior, p.current]),
    [
      [636, 3, 112],
      [266, 4, 112],
      [561, 20, 112],
      [163, 30, 112],
    ],
  );
  assert(match("Store 636", target[0]));
  assert(!match("751-636", target[0]));
});
test("exact boundary, persistence and insufficient active history", () => {
  const fixture = (s, k = 4) => decode([0, 0, 1, 1, s, 0, 0, k, 0]);
  assert(fixture("AAAAAAAGFFAAAA").rising);
  assert(!fixture("AAAAAAAFFFAAAA").rising);
  assert(!fixture("AAAAAAAGFFAAAA", 3).rising);
  assert(fixture("IIIIIAAIIIIIAA").persistent);
  assert(!fixture("IIIIIAAIIIIHAA").persistent);
});
test("90-day pooled denominators", () => {
  const d = getDays(data, -1, 90),
    h = getHours(data, -1, 90);
  assert.equal(total(d.map((x) => x.n)), 4500000);
  assert.equal(total(d.map((x) => x.affected)), 1992006);
  assert.equal(total(d.map((x) => x.flags)), 14311536);
  assert.equal(total(h.map((x) => x.mixed)), 417269);
  assert.equal(total(h.map((x) => x.n)), 72000000);
});
test("each of 57 filter combinations reconciles hour and day totals", () => {
  for (let city = -1; city < 18; city++)
    for (const range of [7, 28, 90]) {
      const days = getDays(data, city, range),
        hours = getHours(data, city, range);
      assert.equal(days.length, range);
      assert.equal(total(days.map((d) => d.flags)), total(hours.map((h) => h.flagged)));
      assert.equal(days.at(-1).date, "2024-06-25");
      if (range === 7)
        assert.equal(
          total(days.map((d) => d.flags)),
          total(pairs.filter((p) => city < 0 || p.city === city).map((p) => p.current)),
        );
    }
});
test("forecast uses the past four observed weeks, no future input", () => {
  const history = Array.from({ length: 28 }, (_, i) => i + 1);
  assert.deepEqual(projection(history, true)[0], { value: 22, low: 1, high: 22 });
  assert(projection(history, false).every((d) => d.value === 25));
});
test("rolling WAPE uses pooled numerator, not a mean of rates", () => {
  const r = performance(data, -1, false);
  assert.equal(r.pooled[0].n, 1050000);
  assert.equal(r.pooled[0].wape.toFixed(4), "0.4368");
  assert.equal(r.pooled[1].wape.toFixed(4), "0.3519");
  assert(performance(data, -1, true).pooled[0].n < 1050000);
  assert.equal(
    performance({ ...data, scores: [[0, 0, 1, 1, 0, 5, 5, 2, 2]] }, 0, false).pooled[0].wape,
    null,
  );
});
test("one-day sandbox conserves inventory and demand", () => {
  for (let stock = 0; stock <= 60; stock += 3)
    for (let order = 0; order <= 60; order += 2)
      for (let demand = 0; demand <= 60; demand++) {
        const r = replay({ ...initial, demand, order, stock });
        assert.equal(r.sold + r.unmet, demand);
        assert.equal(r.sold + r.expired, order + stock);
        assert(r.unmet * r.expired === 0 && r.cost >= 0);
        if (!demand) assert.equal(r.fill, null);
      }
  assert.throws(() => replay({ ...initial, order: -2 }), RangeError);
});
test("local ledger rejects missing fields", () => {
  const e = {
    at: "2026-12-20T08:00:00Z",
    id: "636-751",
    kind: "review",
    action: "Verify listing",
    previous: "Unreviewed",
    note: "Check assortment",
  };
  assert(validEvent(e));
  assert(!validEvent({ ...e, kind: "scenario" }));
  assert(!validEvent(null));
});
test("CSV quoting preserves commas, escapes quotes and protects text formulas", () => {
  assert.equal(csvCell('a,"b"'), '"a,""b"""');
  assert.equal(csvCell("=A1"), '"\'=A1"');
  assert.equal(csvCell(-12), '"-12"');
});
import { sensitivity } from "../src/domain.ts";

test("sensitivity uses all pairs and preserves baseline, overlap and order", () => {
  const grid = sensitivity(pairs);
  assert.equal(grid.length,9);
  assert.deepEqual(grid.map(c => c.rising_count),[15067,8736,4620,13533,8271,4525,6705,4694,2923]);
  for (const cell of grid) {
    assert.equal(cell.distinct_alerts,cell.rising_count+350-cell.overlap_count);
    assert.equal(cell.jaccard,1);
  }
  assert.equal(grid[4].overlap_count,39);
  assert.equal(grid[4].distinct_alerts,8582);
  assert.deepEqual(sensitivity([...pairs].reverse()),grid);
});
test("empty lists differ from zero intersection and UTF-8 survives CSV", () => {
  assert(sensitivity([]).every(c => c.jaccard === null && c.top_union === 0));
  const empty = sensitivity(pairs.filter(p => p.city === 8))[8];
  assert.equal(empty.top_union,3);
  assert.equal(empty.jaccard,0);
  assert.equal(Buffer.from(csvCell('مراجعة, "751"')).toString('utf8'),'"مراجعة, ""751"""');
});
