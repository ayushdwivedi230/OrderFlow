export type DemoMode = "b2b" | "retail";

export type DemoStage = {
  name: string;
  title: string;
  actor: string;
  status: string;
  detail: string;
  facts: [string, string][];
  evidence: string;
};

export const demoStages: Record<DemoMode, DemoStage[]> = {
  b2b: [
    {
      name: "Purchase order", title: "Buyers create a purchase order", actor: "Buyer", status: "Draft",
      detail: "A buyer prepares a purchase order for ten equipment units with payment terms and agreed pricing. Drafts remain private until submission.",
      facts: [["Quantity", "10 units"], ["Unit price", "₹10,000"], ["Contract total", "₹1,00,000"], ["Terms", "30 days"]],
      evidence: "Server-computed decimal totals; organization-scoped access.",
    },
    {
      name: "Reserve & ship", title: "Supplier reserves and dispatches stock", actor: "Supplier", status: "Dispatched",
      detail: "The supplier accepts the order and reserves available units from its own catalog. Two shipments of four and six units complete the dispatch.",
      facts: [["Reserved", "10 units"], ["Shipment A", "4 units"], ["Shipment B", "6 units"], ["Total dispatched", "10 units"]],
      evidence: "Conditional stock updates and shipment quantity limits protect inventory.",
    },
    {
      name: "Goods receipt", title: "The buyer confirms both receipts", actor: "Buyer", status: "Received",
      detail: "The buyer records goods receipt confirmation for each shipment. Received quantities now equal the purchase order.",
      facts: [["Ordered", "10 units"], ["Dispatched", "10 units"], ["Received", "10 units"], ["GRNs", "2 records"]],
      evidence: "Receipt and dispatch records are linked to the original purchase order.",
    },
    {
      name: "Invoice match", title: "Three-way matching validates the invoice", actor: "Supplier + buyer checker", status: "Approved",
      detail: "OrderFlow compares the purchase order, confirmed receipts and full invoice line by line. A separate authorized buyer checker approves an exact match.",
      facts: [["Purchase order", "₹1,00,000"], ["Goods received", "10 / 10"], ["Invoice total", "₹1,00,000"], ["Discrepancies", "0"]],
      evidence: "Quantity, price, discounts, tax and line totals must match; exceptions block approval.",
    },
    {
      name: "Finance offers", title: "An approved invoice receives a simulated offer", actor: "Supplier + financier", status: "Offer accepted",
      detail: "Financiers quote a rate and fee for full-invoice discounting. The supplier accepts one unexpired offer. This example uses 12% annual rate for 30 days.",
      facts: [["Invoice principal", "₹1,00,000"], ["Discount charge", "₹986.30"], ["Fee", "₹100.00"], ["Expected payout", "₹98,913.70"]],
      evidence: "Finance charge = principal × annual rate × days ÷ 365, rounded to two decimal places.",
    },
    {
      name: "Funding", title: "Simulated funding assigns the obligation", actor: "Selected financier", status: "Funded",
      detail: "Only the selected financier can record funding. The supplier receives the net simulated payout; the buyer obligation is assigned to the financier.",
      facts: [["Supplier payout", "₹98,913.70"], ["Financing cost", "₹1,086.30"], ["Buyer owes", "₹1,00,000"], ["Creditor", "Financier"]],
      evidence: "Funding and balanced journals commit atomically. No real money moves.",
    },
    {
      name: "Settlement", title: "The buyer records a partial payment", actor: "Buyer", status: "Partially settled",
      detail: "The buyer records a simulated payment of ₹40,000. The reference is unique per payer and the outstanding principal decreases.",
      facts: [["Original obligation", "₹1,00,000"], ["Payment", "₹40,000"], ["Outstanding", "₹60,000"], ["Reference", "DEMO-PAY-001"]],
      evidence: "Idempotent references, row locks and overpayment checks protect settlement.",
    },
    {
      name: "Reconcile & audit", title: "Match a statement and verify the ledger", actor: "Buyer + auditor", status: "Matched",
      detail: "A separate statement with the same payment reference and amount is reconciled. The buyer's payment journal debits the financier payable and credits cash.",
      facts: [["Statement", "₹40,000"], ["Payment record", "₹40,000"], ["Journal debit", "₹40,000"], ["Journal credit", "₹40,000"]],
      evidence: "Reference and amount matching; balanced journals. Rules flag mismatches and overdue obligations.",
    },
  ],
  retail: [
    {
      name: "Receive", title: "Receive and validate the order", actor: "Customer + validation agent", status: "Validated",
      detail: "The customer submits a multi-item order from the catalog. Validation checks the order and product resolution before proceeding.",
      facts: [["Cart", "2 items"], ["Customer", "Sample account"], ["Validation", "Passed"], ["Order", "DEMO-RETAIL-001"]],
      evidence: "Server-side input validation and idempotency protect repeated submissions.",
    },
    {
      name: "Reserve", title: "Reserve inventory", actor: "Inventory agent", status: "Reserved",
      detail: "Hold available stock against the confirmed order. Insufficient stock prevents fulfillment.",
      facts: [["Requested", "2 units"], ["Reserved", "2 units"], ["Availability", "Confirmed"], ["Reservation", "Atomic"]],
      evidence: "PostgreSQL conditional updates prevent overselling.",
    },
    {
      name: "Review", title: "Review operational risk", actor: "Fraud check agent", status: "Clear",
      detail: "Deterministic rules evaluate order risk. Flagged orders route to an authorized reviewer and reserved stock can be released.",
      facts: [["Risk route", "Clear"], ["Reviewer", "If flagged"], ["Decision", "Rule-based"], ["Order status", "Proceed"]],
      evidence: "Optional AI explanations are advisory, not the source of the risk decision.",
    },
    {
      name: "Pricing", title: "Calculate and verify pricing", actor: "Pricing agent", status: "Priced",
      detail: "The pricing stage computes the order amount from validated item records and pricing rules.",
      facts: [["Cart items", "2"], ["Pricing", "Verified"], ["Payment", "Simulated"], ["Next", "Dispatch"]],
      evidence: "Pricing rules are deterministic and server-controlled.",
    },
    {
      name: "Dispatch", title: "Record dispatch and customer tracking", actor: "Dispatch coordinator", status: "Dispatched",
      detail: "OrderFlow records a dispatch reference and a customer-safe timeline. Operators inspect persisted execution details in Agent Studio.",
      facts: [["Order", "DEMO-RETAIL-001"], ["Reference", "DEMO-TRACK-01"], ["Timeline", "Recorded"], ["Customer view", "Tracking"]],
      evidence: "Recorded shipment events, persisted agent traces and WebSocket updates.",
    },
  ],
};

export function moveDemoStage(mode: DemoMode, current: number, delta: number) {
  return Math.max(0, Math.min(demoStages[mode].length - 1, current + delta));
}
