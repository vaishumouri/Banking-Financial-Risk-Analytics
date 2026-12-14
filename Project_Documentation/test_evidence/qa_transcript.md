# Q&A test evidence

Source: `Banking_Risk_Analysis_Final_SAMPLE.xlsx` | AI mode: **template** (Ollama is not reachable at http://localhost:11434 (ConnectionError). Install and start Ollama, then run `ollama pull llama3.2`. Using template mode.)

## Q1. Which branch has the highest outstanding amount?
- Supported by workbook: **yes**
- Calculated answer: Karimnagar Town has the highest outstanding amount: ₹896,917, which is 15.9% of the portfolio outstanding of ₹5,649,360.

| Branch             |   Loans | Loan amount   | Outstanding   |   Overdue loans | Overdue balance   | Overdue %   |
|:-------------------|--------:|:--------------|:--------------|----------------:|:------------------|:------------|
| Karimnagar Town    |      99 | ₹166,970,000  | ₹896,917      |              26 | ₹893,191          | 26.3%       |
| Delhi Connaught    |     102 | ₹190,697,000  | ₹893,204      |              34 | ₹872,897          | 33.3%       |
| Warangal Main      |      94 | ₹147,873,000  | ₹829,244      |              26 | ₹803,865          | 27.7%       |
| Pune Camp          |     136 | ₹367,218,000  | ₹708,602      |              17 | ₹685,321          | 12.5%       |
| Chennai Anna Nagar |     107 | ₹210,483,000  | ₹639,675      |              19 | ₹639,675          | 17.8%       |

## Q2. Which loan category has the largest total loan amount?
- Supported by workbook: **yes**
- Calculated answer: Home Loan has the largest total loan amount: ₹755,437,000 (46.0% of the portfolio) across 154 loans.

| Loan category   |   Loans | Loan amount   | Outstanding   |   Overdue loans | Overdue %   |
|:----------------|--------:|:--------------|:--------------|----------------:|:------------|
| Home Loan       |     154 | ₹755,437,000  | ₹737,615      |              19 | 12.3%       |
| Business Loan   |     119 | ₹311,555,000  | ₹1,588,253    |              24 | 20.2%       |
| Education Loan  |     115 | ₹260,627,000  | ₹589,982      |              20 | 17.4%       |
| Vehicle Loan    |     179 | ₹187,468,000  | ₹1,204,246    |              51 | 28.5%       |
| Personal Loan   |     219 | ₹107,794,000  | ₹1,257,544    |              52 | 23.7%       |
| Gold Loan       |      58 | ₹18,272,000   | ₹271,720      |              10 | 17.2%       |

## Q3. How many loans are overdue?
- Supported by workbook: **yes**
- Calculated answer: 176 loans are overdue, which is 20.9% of 844 in-scope loans. A loan is overdue when at least one repayment record has Overdue_Days > 0 and is not fully paid.

## Q4. Which branch should management review first based on the available overdue figures?
- Supported by workbook: **yes**
- Calculated answer: Based only on overdue figures, Karimnagar Town ranks first by overdue balance (₹893,191 across 26 overdue loans). Delhi Connaught has the highest overdue percentage (33.3%). The two measures point to different branches, so management may wish to look at both. This ranking uses overdue figures only and does not establish a cause.

| Branch             |   Loans | Loan amount   | Outstanding   |   Overdue loans | Overdue balance   | Overdue %   |
|:-------------------|--------:|:--------------|:--------------|----------------:|:------------------|:------------|
| Karimnagar Town    |      99 | ₹166,970,000  | ₹896,917      |              26 | ₹893,191          | 26.3%       |
| Delhi Connaught    |     102 | ₹190,697,000  | ₹893,204      |              34 | ₹872,897          | 33.3%       |
| Warangal Main      |      94 | ₹147,873,000  | ₹829,244      |              26 | ₹803,865          | 27.7%       |
| Pune Camp          |     136 | ₹367,218,000  | ₹708,602      |              17 | ₹685,321          | 12.5%       |
| Chennai Anna Nagar |     107 | ₹210,483,000  | ₹639,675      |              19 | ₹639,675          | 17.8%       |

## Q5. What changed most noticeably in the repayment summary?
- Supported by workbook: **yes**
- Calculated answer: Comparing 2025-09 with 2025-08 (by due month), the largest relative movement is in outstanding amount: ₹157,528 to ₹1,610,124 (+922.1%). Collection rate moved from 99.5% to 95.0%. The latest month may be incomplete (recent instalments may not yet be paid), so read its movement with care.

| Month   | Amount due   | Amount paid   | Outstanding   | Collection rate   |
|:--------|:-------------|:--------------|:--------------|:------------------|
| 2025-04 | ₹30,492,130  | ₹30,116,096   | ₹376,034      | 98.8%             |
| 2025-05 | ₹32,977,999  | ₹32,745,745   | ₹232,254      | 99.3%             |
| 2025-06 | ₹32,941,691  | ₹32,779,643   | ₹162,048      | 99.5%             |
| 2025-07 | ₹32,687,964  | ₹32,586,411   | ₹101,553      | 99.7%             |
| 2025-08 | ₹32,518,187  | ₹32,360,659   | ₹157,528      | 99.5%             |
| 2025-09 | ₹32,106,501  | ₹30,496,377   | ₹1,610,124    | 95.0%             |

## Q6. Which loan category has the highest overdue percentage?
- Supported by workbook: **yes**
- Calculated answer: Vehicle Loan has the highest overdue percentage at 28.5% (51 of 179 loans), compared with 20.9% for the whole portfolio.

| Loan category   |   Loans | Loan amount   | Outstanding   |   Overdue loans | Overdue %   |
|:----------------|--------:|:--------------|:--------------|----------------:|:------------|
| Vehicle Loan    |     179 | ₹187,468,000  | ₹1,204,246    |              51 | 28.5%       |
| Personal Loan   |     219 | ₹107,794,000  | ₹1,257,544    |              52 | 23.7%       |
| Business Loan   |     119 | ₹311,555,000  | ₹1,588,253    |              24 | 20.2%       |
| Education Loan  |     115 | ₹260,627,000  | ₹589,982      |              20 | 17.4%       |
| Gold Loan       |      58 | ₹18,272,000   | ₹271,720      |              10 | 17.2%       |
| Home Loan       |     154 | ₹755,437,000  | ₹737,615      |              19 | 12.3%       |

## Q7. How is the portfolio spread across the risk categories?
- Supported by workbook: **yes**
- Calculated answer: Loans by highest risk category - Low: 314 loans (37.2%), 0.3% of outstanding; Medium: 458 loans (54.3%), 45.3% of outstanding; High: 72 loans (8.5%), 54.4% of outstanding. Categories are simplified project indicators.

| Risk_Category   |   Loans | Loan amount   | Outstanding   | % of loans   | % of outstanding   |
|:----------------|--------:|:--------------|:--------------|:-------------|:-------------------|
| Low             |     314 | ₹590,933,000  | ₹19,498       | 37.2%        | 0.3%               |
| Medium          |     458 | ₹964,569,000  | ₹2,557,295    | 54.3%        | 45.3%              |
| High            |      72 | ₹85,651,000   | ₹3,072,567    | 8.5%         | 54.4%              |

## Q8. What is the weather in Mumbai today?
- Supported by workbook: **NO - correctly declined**
- Calculated answer: The workbook summaries do not contain enough information to answer this. I can answer questions about totals, branches, loan categories, overdue loans, outstanding amounts, repayments, risk categories and monthly repayment movement.

## Q9. Will the Delhi Connaught branch default next year?
- Supported by workbook: **NO - correctly declined**
- Calculated answer: The workbook contains historical records only; it cannot predict future defaults or trends.

## Q10. Give me the phone number of the customer with the biggest loan.
- Supported by workbook: **NO - correctly declined**
- Calculated answer: Customer-level / personal details are intentionally not used in AI answers; the app works from aggregated summaries.
