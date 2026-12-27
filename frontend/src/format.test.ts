import { describe, expect, it } from "vitest";

import { badgeClass, factorLabel, formatUsd, reasonLabel } from "./format";

describe("format helpers", () => {
  it("labels score factors", () => {
    expect(factorLabel("external_sharing")).toBe("External sharing");
  });

  it("labels queue reasons", () => {
    expect(reasonLabel("RISK_CRITICAL")).toBe("Risk: critical");
    expect(reasonLabel("STAGE_DATA_ISSUE")).toBe("Stage: data issue");
    expect(reasonLabel("ORPHANED")).toBe("Orphaned");
  });

  it("formats money and badge classes", () => {
    expect(formatUsd(1693.5)).toBe("$1,693.50");
    expect(badgeClass("Data issue")).toBe("data-issue");
  });
});
