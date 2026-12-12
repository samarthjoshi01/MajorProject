import { describe, expect, it } from "vitest";
import { actionName, actionNameFromKey, actionParams, fmtDate, fmtInt, fmtPct, fmtSeconds, humanize, shortHash } from "./format";

describe("display formatting", () => {
  it("never turns a missing value into zero", () => {
    expect(fmtPct(null)).toBe("—");
    expect(fmtPct(undefined)).toBe("—");
    expect(fmtInt(null)).toBe("—");
    expect(fmtSeconds(null)).toBe("—");
  });

  it("formats rates, durations and identifiers", () => {
    expect(fmtPct(0.941176)).toBe("94.1%");
    expect(fmtPct(0)).toBe("0.0%");
    expect(fmtSeconds(0.764)).toBe("764 ms");
    expect(fmtSeconds(25.62)).toBe("25.62 s");
    expect(fmtInt(1380)).toBe("1,380");
    expect(shortHash("abcdef0123456789", 6)).toBe("abcdef");
    expect(humanize("action_abstained_no_majority")).toBe("action abstained no majority");
  });

  it("describes decoding parameters without inventing defaults", () => {
    expect(actionParams({ strategy: "greedy" })).toBe("do_sample=false");
    expect(actionParams({ strategy: "temperature", temperature: 0.2 })).toBe("T=0.2");
    expect(actionParams({ strategy: "top_p", temperature: 1, top_p: 0.95 })).toBe("T=1 · p=0.95");
    expect(actionParams({ strategy: "min_p", temperature: 1, min_p: 0.05 })).toBe("T=1 · min_p=0.05");
    expect(actionParams({ strategy: "consistency", samples: 5, base_action: "A06" })).toBe("5 × A06");
  });
});

describe("readable decoding-strategy names", () => {
  const actions = [
    { action_id: "A01", strategy: "greedy" },
    { action_id: "A02", strategy: "temperature", temperature: 0.2 },
    { action_id: "A03", strategy: "temperature", temperature: 0.5 },
    { action_id: "A04", strategy: "temperature", temperature: 1.0 },
    { action_id: "A05", strategy: "top_p", temperature: 1.0, top_p: 0.9 },
    { action_id: "A06", strategy: "top_p", temperature: 1.0, top_p: 0.95 },
    { action_id: "A07", strategy: "min_p", temperature: 1.0, min_p: 0.05 },
    { action_id: "A08", strategy: "min_p", temperature: 1.0, min_p: 0.1 },
    { action_id: "A09", strategy: "consistency", samples: 3 },
    { action_id: "A10", strategy: "consistency", samples: 5 },
  ];
  const byId = new Map(actions.map((a) => [a.action_id, a]));

  it("derives every name from the action parameters", () => {
    expect(actions.map(actionName)).toEqual([
      "Greedy",
      "Temperature 0.2",
      "Temperature 0.5",
      "Temperature 1.0",
      "Top-P 0.90",
      "Top-P 0.95",
      "Min-P 0.05",
      "Min-P 0.10",
      "Three-sample consistency",
      "Five-sample consistency",
    ]);
  });

  it("names experimental variants after their base and keeps the experimental label", () => {
    expect(actionNameFromKey("A09-SA1", byId)).toBe("Three-sample consistency · semantic agreement (experimental)");
    expect(actionNameFromKey("A06", byId)).toBe("Top-P 0.95");
    expect(actionNameFromKey("A99", byId)).toBe("A99");
  });
});

describe("dates", () => {
  it("formats a date without a time and passes through invalid input", () => {
    expect(fmtDate("2026-12-12T10:00:00Z")).toBe("12 Dec 2026");
    expect(fmtDate(null)).toBe("—");
    expect(fmtDate("not a date")).toBe("not a date");
  });
});
