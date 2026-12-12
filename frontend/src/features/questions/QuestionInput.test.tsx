import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render as rtlRender, screen } from "@testing-library/react";
import type { ReactElement } from "react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { EMPTY_QUESTION, QuestionInput, type QuestionValue } from "./QuestionInput";

const render = (ui: ReactElement) =>
  rtlRender(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{ui}</QueryClientProvider>);

beforeEach(() => {
  // Synthetic empty page: the picker's network call is not under test here.
  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation(async () => new Response(JSON.stringify({ total: 0, page: 1, page_size: 6, items: [] }), { headers: { "content-type": "application/json" } })),
  );
});

function Harness({ max = 20 }: { max?: number }) {
  const [v, setV] = useState<QuestionValue>({ text: "Edited?", itemId: "item_0000000000000001" });
  return (
    <>
      <QuestionInput value={v} onChange={setV} maxChars={max} />
      <output data-testid="item">{v.itemId ?? "custom"}</output>
    </>
  );
}

describe("QuestionInput", () => {
  it("validates the length limit", async () => {
    render(<Harness max={10} />);
    const box = screen.getByLabelText("Question", { selector: "textarea" });
    await userEvent.clear(box);
    await userEvent.type(box, "x".repeat(11));
    expect(box).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText(/longer than the 10-character limit/)).toBeInTheDocument();
  });

  it("turns an edited training question into a custom question", async () => {
    render(<Harness />);
    expect(screen.getByTestId("item")).toHaveTextContent("item_0000000000000001");
    await userEvent.type(screen.getByLabelText("Question", { selector: "textarea" }), "!");
    expect(screen.getByTestId("item")).toHaveTextContent("custom");
  });

  it("clears the question", async () => {
    render(<Harness />);
    await userEvent.click(screen.getByRole("button", { name: "Clear" }));
    expect(screen.getByLabelText("Question", { selector: "textarea" })).toHaveValue(EMPTY_QUESTION.text);
  });
});
