import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Roadmap } from "./Methodology";
import type { Phase } from "@/types/api";

// SYNTHETIC phases mirroring the shape of configs/studio/research_status_v1.yaml.
const phases: Phase[] = [
  { id: "0-4", title: "Foundation", status: "completed_engineering", note: "" },
  { id: "4.5", title: "Research demonstration", status: "completed_engineering", note: "Engineering complete and merged." },
  { id: "gate", title: "Human annotation and validation gate", status: "pending", note: "" },
  { id: "5", title: "Interaction analysis", status: "not_started", note: "" },
  { id: "7", title: "Learned policy", status: "not_started", note: "" },
];

describe("Roadmap", () => {
  it("groups completed, next and planned phases without a badge per planned phase", () => {
    render(<Roadmap phases={phases} />);
    expect(screen.getAllByText("Engineering complete")).toHaveLength(2);
    expect(screen.getByText("Validation gate")).toBeInTheDocument();
    expect(screen.getByText("Next gate")).toBeInTheDocument();
    expect(screen.queryByText("Not started")).toBeNull();
    expect(screen.queryByText("In progress")).toBeNull();
    const planned = screen.getByText("Planned research phases").parentElement!;
    expect(within(planned).getByText("Phase 7")).toBeInTheDocument();
  });
});
