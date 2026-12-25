import { test } from "node:test";
import assert from "node:assert/strict";
import release from "../src/generated/p3.json" with { type: "json" };

test("all 18 cities reconcile to the pooled eligible panel", () => {
  const regions=Object.values(release.cities);
  assert.equal(regions.length,19);
  const all=release.cities[-1];
  assert.equal(all.scores.rollingobserved.n,1050000);
  assert.equal(all.scores.rollingclear.n,601623);
  for(const task of Object.keys(all.scores)){
    assert.equal(regions.reduce((n,region)=>n+region.scores[task].n,0),2*all.scores[task].n);
    for(const region of regions){
      const score=region.scores[task];
      assert.equal(score.models.length,14);
      assert.ok(score.coverage>=0&&score.coverage<=1&&score.width>=0);
      assert.ok(score.models.every(row=>row.slice(1).every(Number.isFinite)));
    }
  }
});

test("fixed replay, hidden blocks and promotion gate", () => {
  const all=release.cities[-1];
  const models=Object.fromEntries(all.scores.rollingobserved.models.map(([m,...v])=>[m,v]));
  assert.ok(models.status[0]<models.mean7[0]&&Math.abs(models.status[1])>Math.abs(models.mean7[1]));
  assert.equal(release.selected,"mean7");
  for(const [city,r] of Object.entries(release.cities)){
    assert.ok(city==="-1"||Number(city)===r.example[2]);
    assert.equal(r.week.length,7);
    assert.equal(new Set(r.week.map(row=>row[1])).size,1);
    for(const row of r.week){
      assert.ok(row[3]<=row[4]&&row[4]<=row[5]);
      assert.ok(row.every(v=>Number.isFinite(v)&&v>=0));
    }
    assert.ok(r.masked.every(row=>row[3]===6*r.scores.rollingclear.n));
  }
});
