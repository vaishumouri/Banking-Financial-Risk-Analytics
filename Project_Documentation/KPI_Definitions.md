# KPI definitions and calculation rules (Part 2)

Reuse your Part 1 definitions - if they differ, change `config.py`, not the code.
Defaults are below. Every KPI is calculated in `analysis.py` with Pandas.

| KPI | Definition | Unit / scope |
|-----|------------|--------------|
| Total customers | Distinct `Customer_ID` in `Customer_Details` | customers |
| Total loans | Distinct `Loan_ID` in `Loan_Applications`, **excluding** statuses in `EXCLUDED_LOAN_STATUSES` (default `Rejected`) | loans |
| Total loan amount | Sum of `Loan_Amount` over the in-scope loans (one row per loan) | currency |
| Repayments received | Sum of `Amount_Paid` over repayment records of in-scope loans. Negative or blank `Amount_Paid` counts as 0 and is flagged | currency |
| Amount due | Sum of `Amount_Due` over the same records | currency |
| Outstanding amount | Sum of **positive** (`Amount_Due` - `Amount_Paid`) per repayment record. Over-payments on one record do not offset shortfalls on another | currency |
| Overdue record | `Overdue_Days` > `OVERDUE_DAYS_THRESHOLD` (default 0) **and** the record is not fully paid. If `Overdue_Days` is missing, `Payment_Status` in `OVERDUE_STATUS_VALUES` is used; if neither exists overdue KPIs show "Not available" | record |
| Overdue loans | Distinct in-scope loans with at least one overdue record | **loans** (not customers) |
| Overdue percentage | Overdue loans / total in-scope loans x 100 | % |
| Overdue balance | Outstanding amount on overdue records | currency |
| Collection rate | Repayments received / amount due x 100 | % |
| Branch performance | Loan and repayment measures grouped by `Branch_ID`, joined to `Branch_Name` (branch taken from the loan; falls back to the customer's branch) | per branch |
| Loan-category summary | Same measures grouped by `Loan_Type` | per category |
| Risk distribution | Each loan is placed in the **highest** `Risk_Category` on any of its repayment records; loans without records are "Not rated" | loans / outstanding |
| Monthly trend | Repayment records grouped by month of `Due_Date` | per month |

## How double counting is avoided

A loan has many repayment rows, so joining loans to repayments directly would multiply `Loan_Amount`.
Instead:

1. repayment rows are aggregated to **one row per loan** (due, paid, outstanding, overdue balance);
2. that table is joined to the loan table (a guard asserts the row count is unchanged);
3. branch / category summaries group the loan-level table.

Tests prove it: group totals reconcile to portfolio totals, and the KPIs equal an independent
plain-Python loop over the raw sheets.

## Data-quality handling

Duplicate IDs are removed (first kept); rows with blank keys are dropped; repayments for unknown or out-of-scope
loans are excluded; counts of each issue appear in the app (Financial Summary > Data-quality checks) and in the
report's methodology section.
