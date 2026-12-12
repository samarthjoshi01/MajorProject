import { describe, expect, it } from "vitest";
import { actionParams, fmtInt, fmtPct, fmtSeconds, humanize, shortHash } from "./format";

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
