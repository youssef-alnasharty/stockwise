import { useMemo, useRef, useState } from "react";
import { Download, SlidersHorizontal } from "lucide-react";
import { Button, Modal } from "../components/ui";
import { useApp } from "../context";
import { pairs } from "../data";
import {
  affectedThresholds,
  hourThresholds,
  cityName,
  num,
  pct,
  sensitivity,
} from "../domain";
import { cutoff } from "../generated/manifest.json";

export default function RuleSensitivity() {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  return (
    <>
      <Button
        ref={trigger}
        aria-haspopup="dialog"
        onClick={() => setOpen(true)}
      >
        <SlidersHorizontal size={16} /> Rule sensitivity
      </Button>
      {open && (
        <Sheet
          close={() => {
            setOpen(false);
            requestAnimationFrame(() => trigger.current?.focus());
          }}
        />
      )}
    </>
  );
}

function Sheet({ close }: { close: () => void }) {
  const { city, download } = useApp();
  const grid = useMemo(
    () =>
      sensitivity(city === -1 ? pairs : pairs.filter((p) => p.city === city)),
    [city],
  );
  const baseline = grid.findIndex((c) => c.extra_h === 16 && c.min_days === 3);
  const [index, setIndex] = useState(baseline);
  const c = grid[index],
    ref = grid[baseline];
  const change = c.rising_count - ref.rising_count;
  const exportGrid = () =>
    download("sensitivity-" + cutoff + "-" + (city === -1 ? "network" : city), [
      ["as_of", "scope_id", ...Object.keys(c)],
      ...grid.map((row) => [
        cutoff,
        city,
        ...Object.values(row).map((v) => v ?? "N/A"),
      ]),
    ]);
  return (
    <Modal
      side
      className="sensitivity-sheet"
      title="Rule sensitivity"
      close={close}
      sub={cityName(city) + " · " + cutoff + " · " + num(c.support) + " pairs"}
    >
      <div>
        <h3>Rising pairs before the cap</h3>
        <p>
          19–25 vs 12–18 Jun · At least 4 clear days with sales in the prior 28
          days.
        </p>
      </div>
      <table
        className="rule-grid"
        aria-label="Rising pairs by affected days and additional flagged hours"
      >
        <thead>
          <tr>
            <th scope="col">Days</th>
            {hourThresholds.map((h) => (
              <th key={h} scope="col">
                +{h}h
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {affectedThresholds.map((d, r) => (
            <tr key={d}>
              <th scope="row">{d}+</th>
              {hourThresholds.map((h, col) => {
                const i = r * hourThresholds.length + col;
                return (
                  <td key={h}>
                    <button
                      aria-pressed={index === i}
                      onClick={() => setIndex(i)}
                    >
                      {num(grid[i].rising_count)}
                      {i === baseline && <small>Base</small>}
                    </button>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <div aria-live="polite" aria-atomic="true">
        <div className="outlined">
          <h3>
            {c.min_days}+ days · +{c.extra_h}h or more
          </h3>
          <p>
            {c.rising_count
              ? num(c.rising_count) + " rising pairs"
              : "No rising pairs"}{" "}
            ·{" "}
            {change === 0
              ? "Same count as"
              : num(Math.abs(change)) +
                (change > 0 ? " more than" : " fewer than")}{" "}
            the 3-day / +16h base ({num(ref.rising_count)}).
          </p>
        </div>
        <dl className="facts">
          <div>
            <dt>Persistent pairs</dt>
            <dd>{num(c.persistent_count)}</dd>
          </div>
          <div>
            <dt>Both rules</dt>
            <dd>{num(c.overlap_count)}</dd>
          </div>
          <div>
            <dt>Unique alerts</dt>
            <dd>{num(c.distinct_alerts)}</dd>
          </div>
          <div>
            <dt>Top 10 Jaccard</dt>
            <dd>
              {c.jaccard === null ? "N/A" : pct(c.jaccard, 1)} ·{" "}
              {c.top_intersection}/{c.top_union}
            </dd>
          </div>
        </dl>
      </div>
      <p>
        Jaccard = shared ÷ distinct top cases. Both empty = N/A. Only city
        applies. Queue unchanged.
      </p>
      <div className="drawer-actions">
        <Button variant="primary" onClick={exportGrid}>
          <Download size={16} />
          Export grid CSV
        </Button>
      </div>
    </Modal>
  );
}
