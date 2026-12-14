# Banking & Financial Risk Analytics Platform

A data analytics project that uses synthetic banking data to analyse customer information, loan applications, repayment history and financial risk indicators.

The project follows this workflow:

**Python → Microsoft Excel → Power BI → GitHub**

## Project Objectives

- Generate fictional banking datasets.
- Clean and prepare data using Microsoft Excel.
- Analyse loan and repayment performance.
- Identify overdue repayments and outstanding amounts.
- Apply simple rule-based risk categories.
- Build interactive Power BI dashboards.
- Maintain project files using GitHub.

## Technologies Used

- Python
- Faker
- Microsoft Excel
- Power BI
- Git and GitHub

## Project Structure

```text
Banking-Financial-Risk-Analytics/
│
├── Python/
│   └── generate_banking_data.py
│
├── Excel/
│   ├── Banking_Risk_Analysis_Raw.xlsx
│   └── Banking_Risk_Analysis_Final.xlsx
│
├── PowerBI/
│   └── Banking_Risk_Dashboard.pbix
│
├── Documentation/
│   ├── document.md
│   └── Business_Insights.md
│
└── README.md
```

## Dataset Details

The Python program generates four datasets in a single Excel workbook.

| Sheet Name | Records | Description |
|---|---:|---|
| Customer_Details | 500 | Customer information |
| Loan_Applications | 700 | Loan application details |
| Repayment_History | 3,000 | EMI and repayment details |
| Branch_Details | 20 | Bank branch information |

## Python Data Generation

Python is used to generate the synthetic banking datasets.

The Faker library is used to generate fictional customer names. Python's random module generates other sample values such as age, income, loan amounts, cities and repayment statuses.

### Required Libraries

- Faker
- openpyxl

### Installation

Install the required libraries using:

```bash
pip install Faker openpyxl
```

### Run the Program

Open the terminal in the main project folder and run:

```bash
python Python/generate_banking_data.py
```

The program creates the following workbook:

```text
Excel/Banking_Risk_Analysis_Raw.xlsx
```

## Excel Data Cleaning

The raw workbook is manually cleaned using Microsoft Excel.

The cleaning activities include:

- Removing or handling duplicate records.
- Identifying missing values.
- Standardising text and date formats.
- Correcting unusual numeric values.
- Checking customer, loan and branch IDs.
- Calculating outstanding amounts.
- Calculating overdue days.
- Creating repayment and risk categories.

After cleaning, save the workbook as:

```text
Excel/Banking_Risk_Analysis_Final.xlsx
```

The original raw workbook is retained for comparison and project evidence.

## Risk Categorisation

The project uses simplified rules based on overdue days.

| Overdue Days | Risk Category |
|---|---|
| 0 | Low Risk |
| 1–30 | Medium Risk |
| 31–60 | High Risk |
| Above 60 | Critical Risk |

These categories are only analytical indicators for this project.

## Power BI Dashboard

The final cleaned Excel workbook will be imported into Power BI.

The report will contain three pages:

1. **Executive Financial Overview** – Key financial KPIs and portfolio summary.
2. **Loan Portfolio Analysis** – Loan category, branch, city and customer analysis.
3. **Repayment and Risk Analysis** – Repayment trends, overdue accounts and risk categories.

## GitHub

The project repository is:

`Banking-Financial-Risk-Analytics`

GitHub is used to store project files, track changes, maintain commits and demonstrate branch and pull-request workflows.

## Project Status

- [x] Synthetic dataset generation using Python.
- [x] Faker integration for customer names.
- [ ] Manual data cleaning in Microsoft Excel.
- [ ] Final cleaned Excel workbook.
- [ ] Power BI data modelling and DAX measures.
- [ ] Three-page Power BI dashboard.
- [ ] Business insights documentation.
- [ ] GitHub commits, branch and pull request.

## Important Note

All banking records in this project are fictional and created for educational purposes. The risk categories are simplified indicators and must not be treated as official credit scores or real lending decisions.