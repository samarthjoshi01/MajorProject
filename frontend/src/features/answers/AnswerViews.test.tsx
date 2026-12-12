import * as TooltipPrimitive from "@radix-ui/react-tooltip";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { describe, expect, it } from "vitest";
import { syntheticAbstainedOutcome, syntheticAnsweredOutcome } from "@/test/fixtures";
import type { LiveAnswer, LiveGeneration } from "@/types/api";
import { LabelList, LiveAnswerCard, RecordedOutcomeCard, SOURCE_LABEL, SourceBadge, isTokenLimited, liveSource, statusTone } from "./AnswerViews";

const wrap = (node: ReactNode) => render(<TooltipPrimitive.Provider>{node}</TooltipPrimitive.Provider>);

describe("RecordedOutcomeCard", () => {
  it("shows an abstention as no answer, never as an empty or correct answer", () => {
    wrap(<RecordedOutcomeCard outcome={syntheticAbstainedOutcome} />);
    expect(screen.getByText(/No answer: action abstained no majority/)).toBeInTheDocument();
    expect(screen.queryByText(/\bcorrect\b/i)).toBeNull();
    expect(screen.getByText("Recorded experiment")).toBeInTheDocument();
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

describe("response source labels", () => {
  it("never labels a demo-cache response as freshly generated", () => {
    expect(liveSource({ cache_status: "all_new" })).toBe("fresh");
    expect(liveSource({ cache_status: "all_hits" })).toBe("cached");
    expect(liveSource({ cache_status: "mixed" })).toBe("partly_cached");
  });

  it("names recorded, fresh and cached responses distinctly", () => {
    const labels = Object.values(SOURCE_LABEL);
    expect(new Set(labels).size).toBe(labels.length);
    wrap(<SourceBadge source="cached" />);
    expect(screen.getByText("Cached demonstration")).toBeInTheDocument();
    expect(screen.queryByText(/Freshly generated/)).toBeNull();
  });

  it("shows readable strategy names with the ID secondary", () => {
    wrap(<RecordedOutcomeCard outcome={syntheticAnsweredOutcome} name="Greedy" />);
    expect(screen.getByRole("article", { name: "Greedy result" })).toBeInTheDocument();
  });
});

/* Synthetic test fixture, not research data. */
function syntheticLive(terminations: string[], answer: string | null = "Synthetic live answer"): LiveAnswer {
  const generations: LiveGeneration[] = terminations.map((t, i) => ({
    generation_id: `gen_synthetic_${i}`,
    sample_index: i,
    seed: i,
    response_text: answer ?? "",
    input_tokens: 10,
    generated_tokens: 128,
    termination: t,
    completion_status: t === "max_new_tokens" ? "incomplete_max_tokens" : "completed",
    generation_s: 1,
    output_tokens_per_s: 128,
    cache: "miss",
  }));
  return {
    query_id: "synthetic",
    action_id: "A01",
    answer,
    aggregation: { method: "single", outcome: answer ? "answered" : "action_abstained", selected_generation_id: answer ? "gen_synthetic_0" : null, aggregation_s: 0 },
    cost: { generations: generations.length, input_tokens: 10, output_tokens: 128, generation_s: 1, aggregation_s: 0, total_s: 1, execution_mode: "sequential" },
    generations,
    failures: [],
    note: "",
    mode: "live",
    label: "Freshly generated",
    action: { action_id: "A01", version: 1, strategy: "greedy", samples: generations.length, space: "core", stochastic: false, family: "single_sample", custom: false },
    effective_decoding: null,
    root_seed: 0,
    seed_namespace: "synthetic",
    replicate: 0,
    max_new_tokens: 128,
    model: { repo_id: "synthetic", revision: "synthetic", device_type: "cpu", dtype: "float32" },
    cache_status: "all_new",
    request_wall_s: 1,
    evaluation: { constructs: {}, measured: [], note: "Not evaluated." },
    semantic_agreement: null,
    finished_at: "",
  };
}

describe("output completeness", () => {
  it("recognises generations stopped by the token limit", () => {
    expect(isTokenLimited("max_new_tokens", null)).toBe(true);
    expect(isTokenLimited(null, "incomplete_max_tokens")).toBe(true);
    expect(isTokenLimited("eos", "completed")).toBe(false);
  });

  it("marks an answered but token-limited response as truncated, keeping it answered", () => {
    wrap(<LiveAnswerCard answer={syntheticLive(["max_new_tokens"])} />);
    expect(screen.getByText(/^answered$/i)).toBeInTheDocument();
    expect(screen.getByText("Token limit reached")).toBeInTheDocument();
    expect(screen.getByTestId("truncation-notice")).toHaveTextContent(/Output truncated/);
    expect(screen.getByText("Synthetic live answer")).toBeInTheDocument();
  });

  it("shows no truncation indicator for a response that ended naturally", () => {
    wrap(<LiveAnswerCard answer={syntheticLive(["eos"])} />);
    expect(screen.getByText(/^answered$/i)).toBeInTheDocument();
    expect(screen.queryByText("Token limit reached")).toBeNull();
    expect(screen.queryByTestId("truncation-notice")).toBeNull();
  });

  it("counts token-limited samples in a multi-sample answer", () => {
    wrap(<LiveAnswerCard answer={syntheticLive(["eos", "max_new_tokens", "eos"])} />);
    expect(screen.getByTestId("truncation-notice")).toHaveTextContent("1 of 3 samples reached the token limit");
  });

  it("does not add a truncation indicator when there is no answer text", () => {
    wrap(<LiveAnswerCard answer={syntheticLive(["max_new_tokens"], null)} />);
    expect(screen.queryByText("Token limit reached")).toBeNull();
    expect(screen.getByText(/No answer:/)).toBeInTheDocument();
  });

  it("marks a recorded answer whose sample hit the token limit", () => {
    const outcome = {
      ...syntheticAnsweredOutcome,
      samples: syntheticAnsweredOutcome.samples.map((x) => ({ ...x, completion_status: "incomplete_max_tokens" })),
    };
    wrap(<RecordedOutcomeCard outcome={outcome} />);
    expect(screen.getByText("Token limit reached")).toBeInTheDocument();
  });
});
