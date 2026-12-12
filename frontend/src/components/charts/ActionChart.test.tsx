import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { ActionChart } from "./ActionChart";

describe("ActionChart", () => {
  it("offers a table view with every value and its denominator (synthetic rows)", async () => {
    render(
      <ActionChart
        title="Synthetic coverage"
        exportName="synthetic"
        yLabel="share"
        percent
        summary="A01 1 of 2; A09 not available"
        rows={[
          { key: "A01", family: "single_sample", value: 0.5, display: "50.0% (1/2)" },
          { key: "A09", family: "multi_sample_exact_match", value: null, display: "not available (0 of 0)" },
        ]}
      />,
    );
    expect(screen.getByText("A01 1 of 2; A09 not available")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("radio", { name: "Table" }));
    expect(screen.getByRole("cell", { name: "50.0% (1/2)" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "not available (0 of 0)" })).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Legend" })).toHaveTextContent("Single sample");
  });
});
