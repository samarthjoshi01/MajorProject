import * as TooltipPrimitive from "@radix-ui/react-tooltip";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { describe, expect, it } from "vitest";
import { syntheticAbstainedOutcome, syntheticAnsweredOutcome } from "@/test/fixtures";
import { LabelList, RecordedOutcomeCard, statusTone } from "./AnswerViews";

const wrap = (node: ReactNode) => render(<TooltipPrimitive.Provider>{node}</TooltipPrimitive.Provider>);

describe("RecordedOutcomeCard", () => {
  it("shows an abstention as no answer, never as an empty or correct answer", () => {
    wrap(<RecordedOutcomeCard outcome={syntheticAbstainedOutcome} />);
    expect(screen.getByText(/No answer: action abstained no majority/)).toBeInTheDocument();
    expect(screen.queryByText(/\bcorrect\b/i)).toBeNull();
    expect(screen.getByText("Recorded")).toBeInTheDocument();
  });

  it("lists constituent samples, including failed ones, on demand", async () => {
    wrap(<RecordedOutcomeCard outcome={syntheticAbstainedOutcome} />);
    expect(screen.queryByText("Synthetic sample two")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: /3 constituent samples/ }));
    expect(screen.getByText("Synthetic sample two")).toBeInTheDocument();
    expect(screen.getByText(/Generation failed \(synthetic_error\)/)).toBeInTheDocument();
  });

  it("shows the selected answer with a copy control", () => {
    wrap(<RecordedOutcomeCard outcome={syntheticAnsweredOutcome} params="do_sample=false" />);
    expect(screen.getByText("Synthetic answer text")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Copy answer" })).toBeInTheDocument();
    expect(screen.getByText("do_sample=false")).toBeInTheDocument();
  });
});

describe("LabelList", () => {
  it("groups pending constructs under Not evaluated instead of showing values", () => {
    wrap(<LabelList labels={syntheticAbstainedOutcome.labels} />);
    expect(screen.getByText("Not evaluated")).toBeInTheDocument();
    expect(screen.getByText("factual correctness, hallucination")).toBeInTheDocument();
    expect(screen.getByText("action abstained no majority")).toBeInTheDocument();
  });
});

describe("statusTone", () => {
  it("never colours an abstention as an error", () => {
    expect(statusTone("action_abstained")).toBe("neutral");
    expect(statusTone("answered")).toBe("ok");
    expect(statusTone("failed")).toBe("err");
  });
});
