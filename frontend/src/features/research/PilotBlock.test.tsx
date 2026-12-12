import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PilotBlock } from "./PilotBlock";

// SYNTHETIC pilot snapshot for a display test; not research data.
const pilot = {
  available: true,
  run_id: "run_synthetic000000",
  planned: 100,
  completed: 40,
  queries: 10,
  queries_complete: 4,
  queries_partial: 1,
  queries_untouched: 5,
  generations_per_query: 10,
  verified_at: "2026-01-02T03:04:05Z",
  carried_forward: false,
};

describe("PilotBlock", () => {
  it("shows progress by default and keeps the run ID and verification time in the provenance panel", () => {
    render(<PilotBlock pilot={pilot} />);
    expect(screen.getByText("40")).toBeVisible();
    expect(screen.getByText("Paused")).toBeVisible();
    expect(screen.getByText("run_synthetic000000")).not.toBeVisible();
    const provenance = screen.getByTestId("pilot-provenance");
    expect(provenance).toHaveTextContent("2026");
    expect(provenance).not.toHaveAttribute("open");
  });
});
