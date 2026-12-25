import { useEffect, useRef } from "react";
import { init, use, type EChartsCoreOption } from "echarts/core";
import { LineChart, BarChart } from "echarts/charts";
import {
  TooltipComponent,
  GridComponent,
  MarkLineComponent,
  MarkPointComponent,
} from "echarts/components";
import { SVGRenderer } from "echarts/renderers";
import { useApp } from "../context";
use([
  LineChart,
  BarChart,
  GridComponent,
  TooltipComponent,
  MarkLineComponent,
  MarkPointComponent,
  SVGRenderer,
]);

type Line = {
  name: string;
  values: (number | null)[];
  color?: string;
  dashed?: boolean;
  fill?: boolean;
  bar?: boolean;
  stack?: string;
  dots?: boolean;
  peak?: boolean;
};
type Props = {
  labels: string[];
  lines: Line[];
  unit?: string;
  height?: number;
  decimals?: number;
  description: string;
  mean?: number;
  mark?: number;
};
export default function Chart({
  labels,
  lines,
  unit = "",
  height = 248,
  description,
  decimals = 2,
  mean,
  mark,
}: Props) {
  const node = useRef<HTMLDivElement>(null);
  const { dark } = useApp();
  useEffect(() => {
    const el = node.current!;
    const chart = init(el, undefined, { renderer: "svg" });
    const token = (v: string) =>
      getComputedStyle(el)
        .getPropertyValue("--" + v)
        .trim();
    const color = token("muted"),
      grid = token("grid"),
      fg = token("ink"),
      bg = token("paper");
    const draw = () => {
      const small = el.clientWidth < 500;
      const opts: EChartsCoreOption = {
        animation: false,
        textStyle: { fontFamily: "Geist Variable, Arial, sans-serif", color },
        grid: { left: 3, top: 18, bottom: 2, right: 12, containLabel: true },
        tooltip: {
          trigger: "axis",
          confine: true,
          backgroundColor: bg,
          borderColor: token("line"),
          textStyle: { fontSize: 12, color: fg },
          extraCssText: "border-radius:10px;box-shadow:0 8px 24px #001b3118;",
          axisPointer: { lineStyle: { color } },
          valueFormatter: (v: unknown) => (typeof v === "number" ? v.toFixed(decimals) + unit : "—"),
        },
        xAxis: {
          type: "category",
          data: labels,
          boundaryGap: lines.some((l) => l.bar),
          axisTick: { show: false },
          axisLine: { show: false },
          axisLabel: {
            color,
            fontSize: 11,
            margin: 12,
            hideOverlap: true,
            showMinLabel: true,
            showMaxLabel: true,
            interval: (i: number) =>
              i === labels.length - 1 ||
              i % Math.max(1, Math.round((labels.length - 1) / (small ? 3 : 6))) === 0,
          },
        },
        yAxis: {
          type: "value",
          min: 0,
          splitNumber: 4,
          axisLabel: { color, fontSize: 11, formatter: (v: number) => Number(v.toFixed(3)) + unit },
          splitLine: { lineStyle: { color: grid, type: "dashed" } },
        },
        series: lines.map((l, i) => {
          const c = token(l.color || "brand");
          const refs = [];
          if (i === 0 && mean !== undefined)
            refs.push({
              yAxis: mean,
              lineStyle: { color: token("amber"), type: "dashed", width: 1.2 },
            });
          if (i === 0 && mark !== undefined)
            refs.push({ xAxis: mark, lineStyle: { color: token("blue"), type: "dashed" } });
          return {
            name: l.name,
            type: l.bar ? "bar" : "line",
            stack: l.stack,
            barMaxWidth: 34,
            symbol: "circle",
            symbolSize: l.dots ? 6 : 5,
            showSymbol: !!l.dots,
            smooth: 0.12,
            data: l.values.map((v) =>
              l.peak && v === Math.max(...l.values.map((x) => x ?? -1))
                ? { value: v, itemStyle: { color: token("amber") } }
                : v,
            ),
            itemStyle: { color: c, borderRadius: l.bar ? [4, 4, 0, 0] : 0 },
            lineStyle: { color: c, width: 2.35, type: l.dashed ? "dashed" : "solid" },
            areaStyle: l.fill
              ? {
                  color: {
                    type: "linear",
                    x: 0,
                    y: 0,
                    x2: 0,
                    y2: 1,
                    colorStops: [
                      { offset: 0, color: c + "4d" },
                      { offset: 1, color: c + "03" },
                    ],
                  },
                }
              : undefined,
            markLine: { silent: true, symbol: "none", label: { show: false }, data: refs },
          };
        }),
      };
      chart.setOption(opts, true);
    };
    draw();
    const ro = new ResizeObserver(() => {
      chart.resize();
      draw();
    });
    ro.observe(el);
    return () => {
      ro.disconnect();
      chart.dispose();
    };
  }, [dark, labels, lines, unit, decimals, mean, mark]);
  return <div ref={node} className="chart" style={{ height }} role="img" aria-label={description} />;
}
export function Key({
  color = "brand",
  children,
  dashed = false,
}: {
  color?: string;
  children: React.ReactNode;
  dashed?: boolean;
}) {
  return (
    <span className="key">
      <i className={dashed ? "dash" : ""} style={{ borderColor: `var(--${color})` }} />
      {children}
    </span>
  );
}
