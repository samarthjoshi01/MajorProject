import { BookOpenText, FlaskConical, GitCompareArrows, LayoutDashboard, ScanText, Table2, TerminalSquare, type LucideIcon } from "lucide-react";

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  description: string;
}

export const NAV: { group: string; items: NavItem[] }[] = [
  {
    group: "Studio",
    items: [{ to: "/", label: "Overview", icon: LayoutDashboard, description: "Current state from verified artifacts" }],
  },
  {
    group: "Interactive",
    items: [
      { to: "/playground", label: "Playground", icon: TerminalSquare, description: "Live generation with the frozen model" },
      { to: "/analyzer", label: "Query Analyzer", icon: ScanText, description: "Linguistic features and interventions" },
      { to: "/compare", label: "Decoding Comparison", icon: GitCompareArrows, description: "Actions side by side" },
    ],
  },
  {
    group: "Recorded results",
    items: [
      { to: "/experiments", label: "Experiments", icon: FlaskConical, description: "Action-wise pilot results" },
      { to: "/runs", label: "Run Explorer", icon: Table2, description: "Every recorded generation" },
    ],
  },
  {
    group: "Reference",
    items: [{ to: "/methodology", label: "Methodology", icon: BookOpenText, description: "System, limitations and roadmap" }],
  },
];

export const ALL_NAV = NAV.flatMap((g) => g.items);
