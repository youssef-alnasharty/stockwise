import { createContext, useContext } from "react";
import type { Entry, Pair, Assumptions } from "./domain";
import {
  LayoutGrid,
  Boxes,
  Bell,
  ChartNoAxesCombined,
  ScanSearch,
  PackagePlus,
  SlidersHorizontal,
  Activity,
  History,
} from "lucide-react";
export const links = [
  { key: "overview", name: "Overview", group: "Workspace", Icon: LayoutGrid },
  { key: "inventory", name: "Inventory explorer", group: "Workspace", Icon: Boxes },
  { key: "alerts", name: "Alerts", group: "Workspace", Icon: Bell },
  { key: "forecast", name: "Demand forecast", group: "Analysis", Icon: ChartNoAxesCombined },
  { key: "lost-sales", name: "Lost sales", group: "Analysis", Icon: ScanSearch },
  { key: "monitoring", name: "Model monitoring", group: "Analysis", Icon: Activity },
  { key: "replenishment", name: "Replenishment", group: "Planning", Icon: PackagePlus },
  { key: "simulator", name: "Scenario simulator", group: "Planning", Icon: SlidersHorizontal },
  { key: "history", name: "Decision log", group: "Planning", Icon: History },
] as const;
export type Route = (typeof links)[number]["key"];
export type AppState = {
  city: number;
  setCity: (v: number) => void;
  period: number;
  setPeriod: (v: number) => void;
  dark: boolean;
  open: (p: Pair) => void;
  go: (route: Route, p?: Pair) => void;
  entries: Entry[];
  save: (v: Entry) => void;
  notify: (s: string) => void;
  method: () => void;
  download: (name: string, data: (string | number)[][]) => void;
  params: Assumptions;
  setParams: (p: Assumptions) => void;
  stored: boolean;
};
export const Context = createContext<AppState>(null!);
export const useApp = () => useContext(Context);
