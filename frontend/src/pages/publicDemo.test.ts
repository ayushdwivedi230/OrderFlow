import { describe, expect, it } from "vitest";
import { demoStages, moveDemoStage } from "./publicDemo";

describe("public walkthrough", () => {
  it("covers the full purchase-to-pay example and retail stages", () => {
    expect(demoStages.b2b.map((stage) => stage.name)).toEqual([
      "Purchase order", "Reserve & ship", "Goods receipt", "Invoice match",
      "Finance offers", "Funding", "Settlement", "Reconcile & audit",
    ]);
    expect(demoStages.retail.map((stage) => stage.name)).toEqual(["Receive", "Reserve", "Review", "Pricing", "Dispatch"]);
  });
  it("keeps navigation within the selected flow", () => {
    expect(moveDemoStage("b2b", 0, -1)).toBe(0);
    expect(moveDemoStage("b2b", 7, 1)).toBe(7);
    expect(moveDemoStage("retail", 4, 1)).toBe(4);
    expect(moveDemoStage("b2b", 3, 1)).toBe(4);
    expect(moveDemoStage("retail", 2, -1)).toBe(1);
  });
  it("uses the documented financed invoice amounts and balanced example payment", () => {
    expect(demoStages.b2b[4].facts).toContainEqual(["Expected payout", "₹98,913.70"]);
    expect(demoStages.b2b[6].facts).toContainEqual(["Outstanding", "₹60,000"]);
    expect(demoStages.b2b[7].facts).toContainEqual(["Journal debit", "₹40,000"]);
    expect(demoStages.b2b[7].facts).toContainEqual(["Journal credit", "₹40,000"]);
  });
});
