import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it } from "vitest";
import { Disclosure, TabPanel, Tabs } from "./primitives";

describe("Disclosure", () => {
  it("keeps technical details collapsed until opened", async () => {
    render(
      <Disclosure summary="Technical details" testId="d">
        <p>run_0123456789abcdef</p>
      </Disclosure>,
    );
    expect(screen.getByText("run_0123456789abcdef")).not.toBeVisible();
    await userEvent.click(screen.getByText("Technical details"));
    expect(screen.getByText("run_0123456789abcdef")).toBeVisible();
  });
});

function TabsHarness() {
  const [tab, setTab] = useState<"a" | "b" | "c">("a");
  return (
    <>
      <Tabs
        label="Views"
        idPrefix="t"
        value={tab}
        onChange={setTab}
        tabs={[
          { value: "a", label: "Performance" },
          { value: "b", label: "Computational analysis" },
          { value: "c", label: "Detailed analysis" },
        ]}
      />
      <TabPanel idPrefix="t" value={tab}>
        <p>panel {tab}</p>
      </TabPanel>
    </>
  );
}

describe("Tabs", () => {
  it("follows the ARIA tabs pattern with arrow-key navigation", async () => {
    render(<TabsHarness />);
    const first = screen.getByRole("tab", { name: "Performance" });
    expect(first).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel")).toHaveAccessibleName("Performance");
    first.focus();
    await userEvent.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "Computational analysis" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText("panel b")).toBeInTheDocument();
    await userEvent.keyboard("{ArrowLeft}{ArrowLeft}");
    expect(screen.getByRole("tab", { name: "Detailed analysis" })).toHaveAttribute("aria-selected", "true");
  });
});
