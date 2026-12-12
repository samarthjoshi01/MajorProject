import * as TooltipPrimitive from "@radix-ui/react-tooltip";
import { render, screen, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it } from "vitest";
import type { Intervention, Operator } from "@/types/api";
import { InterventionResult } from "./InterventionResult";

// SYNTHETIC intervention payloads shaped like /api/query/intervene; not research data.
const operator: Operator = {
  operator_id: "MP02",
  version: 1,
  name: "Synthetic operator",
  track: "primary",
  role: "primary_candidate",
  meaning: "meaning_preserving",
  linguistic_target: "synthetic",
  expected_direction: "increase",
  eligibility: [],
  limitations: [],
};

const adHoc: Intervention = {
  mode: "ad_hoc",
  operator,
  original_question: "What does the synthetic river cross?",
  applicable: true,
  transformed_question: "What exactly does the synthetic river cross?",
  withheld: false,
  diff: [
    { op: "equal", text: "What" },
    { op: "insert", text: "exactly" },
    { op: "equal", text: "does the synthetic river cross?" },
  ],
  automated_checks: [{ name: "synthetic_check", passed: true, detail: "" }],
  automated_check_status: "passed",
  manipulation_check: { status: "met", targets: [] },
  leakage_finding: "not_run",
  human_validation: "not_applicable_unaudited",
  usable_in: [],
  quarantined: false,
  role: "primary_candidate",
  changed_features: [{ feature_id: "synthetic.word_count", label: "Word count", before: 6, after: 7, delta: 1 }],
  notice: "Exploratory transformation of a custom question: not human validated, not stored and never usable in an experiment.",
};

const wrap = (node: ReactNode) => render(<TooltipPrimitive.Provider>{node}</TooltipPrimitive.Provider>);

describe("InterventionResult", () => {
  it("shows both texts, the inserted words and the changed features", () => {
    wrap(<InterventionResult r={adHoc} />);
    expect(screen.getByText(adHoc.original_question)).toBeInTheDocument();
    expect(screen.getByText(adHoc.transformed_question!)).toBeInTheDocument();
    expect(screen.getByText("exactly").closest("ins")).not.toBeNull();
    const table = screen.getByRole("table", { name: /Features that changed/ });
    const row = within(table).getByText("Word count").closest("tr")!;
    expect(within(row).getAllByText(/^[67]$/)).toHaveLength(2);
  });

  it("warns that an ad hoc variant is unaudited and admitted to no analysis", () => {
    wrap(<InterventionResult r={adHoc} />);
    expect(screen.getByText("Exploratory transformation — not human validated")).toBeInTheDocument();
    expect(screen.getByText("Exploratory transformation")).toBeInTheDocument();
    // Intended preservation is never presented as human-verified.
    expect(screen.queryByText(/^human[ _-]validated$/i)).toBeNull();
    expect(screen.getByText("none (not admitted)")).toBeInTheDocument();
  });

  it("marks a recorded variant whose human audit is pending", () => {
    wrap(<InterventionResult r={{ ...adHoc, mode: "recorded", human_validation: "pending", usable_in: ["primary"], notice: undefined }} />);
    expect(screen.getByText("Not human validated yet")).toBeInTheDocument();
    expect(screen.getByText(/results that use this variant are not confirmatory/)).toBeInTheDocument();
  });

  it("withholds a quarantined variant's text and features", () => {
    const quarantined: Intervention = {
      ...adHoc,
      mode: "recorded",
      quarantined: true,
      withheld: true,
      quarantine_reason: "synthetic reason",
      transformed_question: null,
      diff: [],
      changed_features: [],
    };
    wrap(<InterventionResult r={quarantined} />);
    expect(screen.getByText("Variant withheld")).toBeInTheDocument();
    expect(screen.getByText("Quarantined")).toBeInTheDocument();
    expect(screen.queryByText("Transformed")).toBeNull();
    expect(screen.getByText("Withheld with the variant.")).toBeInTheDocument();
    // The withheld notice replaces the validation warning.
    expect(screen.queryByText("Not human validated yet")).toBeNull();
    expect(screen.queryByText("Exploratory transformation — not human validated")).toBeNull();
  });

  it("explains an inapplicable operator and shows no invented variant", () => {
    wrap(<InterventionResult r={{ ...adHoc, applicable: false, transformed_question: null, diff: undefined, inapplicability_reasons: ["no synthetic target"] }} />);
    expect(screen.getByText("Rarer word substitution does not apply to this question")).toBeInTheDocument();
    expect(screen.getByText("no synthetic target")).toBeInTheDocument();
    expect(screen.queryByText("Transformed")).toBeNull();
  });
});
