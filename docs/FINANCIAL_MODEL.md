# Financial model — simulated, not a lending product

INR only. Decimal monetary storage (two decimal places); calculate discount and tax at line level with ROUND_HALF_UP. Finance rate is annual percentage; tenure is ceiling of days until due, minimum one day. Charge = principal × rate / 100 × days / 365, rounded to cents. Net payout = full invoice principal − charge − fee. Offers expire at the earlier of 24 hours or invoice due date. Only one full principal commitment can be accepted.

Example: INR 100,000, 12% annual, 30 days, INR 100 fee. Discount charge INR 986.30; total cost INR 1,086.30; supplier payout INR 98,913.70. Buyer owes the unchanged INR 100,000 principal.

| Event | Entity | Debit | Credit |
|---|---|---|---|
| Approved invoice | Buyer | Purchases 100,000 | Supplier payable 100,000 |
| Approved invoice | Supplier | Trade receivable 100,000 | Sales 100,000 |
| Funding | Supplier | Cash 98,913.70; finance expense 1,086.30 | Trade receivable 100,000 |
| Funding | Financier | Finance receivable 100,000 | Cash 98,913.70; finance income 1,086.30 |
| Assignment | Buyer | Supplier payable 100,000 | Financier payable 100,000 |
| Partial payment 40,000 | Buyer | Financier payable 40,000 | Cash 40,000 |
| Partial payment 40,000 | Financier | Cash 40,000 | Finance receivable 40,000 |

Outstanding INR 60,000. Reconciliation is independent: an imported statement matching the reference and amount yields matched; differing amount gives discrepancy; missing reference gives unmatched. No ledger changes from reconciliation. Journal posting validates debit=credit before insertion and commits lines together with business mutations. Entries have no edit/delete API. The current educational model recognizes financing income upfront (not effective-interest amortization), treats the sale as non-recourse assignment, and does not account for GST separately, legal recourse, credit losses or regulatory capital. It cannot be used as real accounting or credit advice.
