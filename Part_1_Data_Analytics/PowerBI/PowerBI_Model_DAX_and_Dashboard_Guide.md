# Power BI Model and DAX Measures

## Import
Get Data → Excel workbook → `Excel/Banking_Risk_Analysis_Final.xlsx` → select all four sheets → Transform Data → confirm data types → Close & Apply.

## Relationships (single-direction, one-to-many)
- Customer_Details[Customer_ID] (1) → Loan_Applications[Customer_ID] (*)
- Branch_Details[Branch_ID] (1) → Loan_Applications[Branch_ID] (*)
- Loan_Applications[Loan_ID] (1) → Repayment_History[Loan_ID] (*)

Do not create a direct Customer-to-Repayment relationship. Use the loan table as the bridge. Ensure parent keys are unique. Use single-direction filtering from dimensions/parent to child to avoid ambiguous paths.

## DAX measures
```DAX
Total Customers =
DISTINCTCOUNT(Customer_Details[Customer_ID])

Total Loans =
DISTINCTCOUNT(Loan_Applications[Loan_ID])

Total Loan Amount =
CALCULATE(
    SUM(Loan_Applications[Sanctioned_Loan_Amount]),
    Loan_Applications[Loan_Status] = "Approved"
)

Total Outstanding Amount =
SUM(Loan_Applications[Outstanding_Loan_Balance])

Total Repayments Received =
SUM(Repayment_History[Amount_Paid])

Approved Loan Count =
CALCULATE(
    DISTINCTCOUNT(Loan_Applications[Loan_ID]),
    Loan_Applications[Loan_Status] = "Approved"
)

Average Loan Amount =
DIVIDE([Total Loan Amount], [Approved Loan Count], 0)

Overdue Account Count =
CALCULATE(
    DISTINCTCOUNT(Repayment_History[Loan_ID]),
    Repayment_History[Final_Repayment_Status] = "Overdue"
)

Overdue Account Percentage =
DIVIDE(
    [Overdue Account Count],
    CALCULATE(
        DISTINCTCOUNT(Loan_Applications[Loan_ID]),
        Loan_Applications[Loan_Status] = "Approved"
    ),
    0
)

High-Risk Account Count =
CALCULATE(
    DISTINCTCOUNT(Repayment_History[Loan_ID]),
    Repayment_History[Risk_Category] IN {"High Risk", "Critical Risk"}
)
```

Format currency measures as INR and percentages as Percentage. Average Loan Amount is the average sanctioned amount per approved loan.

## Report pages
1. Executive Financial Overview: KPI cards for customers, loans, loan amount, outstanding amount and collections; monthly loan issuance line chart; loan status donut; branch summary.
2. Loan Portfolio Analysis: loan count and sanctioned value by type; loan amount by branch; outstanding balance by branch; city/customer segment breakdown; monthly issuance trend.
3. Repayment and Risk Analysis: monthly collections; repayment status distribution; outstanding by loan type; risk category by branch and loan type; overdue account count; slicers for date, branch, city, loan type, employment type and status.

## Visual design guidance
Use consistent INR formatting, clear titles, labels, and accessible contrast. Add slicers for Application_Date, Branch_Name, City, Loan_Type, Loan_Status and Employment_Type. Avoid mixing application counts with repayment-row counts.

## Important KPI caveats
- Total Customers counts unique customer IDs in the cleaned customer dimension.
- Total Loans counts applications, including rejected/pending; portfolio-value measures filter to approved loans.
- Overdue Account Count counts distinct loans with at least one overdue repayment row; it is not the count of overdue installments.
- Risk categories are simplified rule-based flags, not predictions.
- Outstanding_Loan_Balance is a simplified principal-minus-cash proxy, not an amortised principal balance. Clearly label it as an indicative balance.
