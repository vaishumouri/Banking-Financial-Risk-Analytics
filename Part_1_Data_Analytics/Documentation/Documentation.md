# Banking & Financial Risk Analytics Platform

## 1. Project Overview

The Banking & Financial Risk Analytics Platform is a data analytics project designed to analyse customer details, loan applications, repayment history and bank branch information.

The main purpose of this project is to understand loan portfolio performance, repayment behaviour, outstanding amounts and overdue accounts.

The project uses synthetic banking data generated with Python. Microsoft Excel is used to clean and prepare the data, Power BI is used to create interactive dashboards, and GitHub is used for version control and project documentation.

## 2. Project Objectives

- Generate fictional banking customer and financial records.
- Combine customer, loan, repayment and branch information.
- Identify and correct data-quality issues using Microsoft Excel.
- Analyse loan applications and repayment performance.
- Calculate outstanding amounts and overdue days.
- Categorise repayment risk using predefined rules.
- Build interactive financial risk dashboards in Power BI.
- Maintain and publish project files using GitHub.

## 3. Technologies Used

- **Generative AI:** Helps design the synthetic datasets and data fields.
- **Python:** Generates synthetic banking records and creates the Excel workbook.
- **Faker:** Generates fictional customer names.
- **Microsoft Excel:** Used for manual data cleaning, transformation and calculations.
- **Power BI:** Used for data modelling, DAX calculations and dashboard creation.
- **Git and GitHub:** Used for version control and project publishing.

## 4. Dataset Description

The Python program generates four datasets in one Excel workbook.

| Dataset | Number of Records | Description |
|---|---:|---|
| Customer_Details | 500 | Customer profile and employment information |
| Loan_Applications | 700 | Loan details, amounts, interest rates and application status |
| Repayment_History | 3,000 | EMI due dates, payment dates and repayment information |
| Branch_Details | 20 | Fictional bank branch names, cities and regions |

### Customer_Details

Contains:
- Customer_ID
- Customer_Name
- Age
- Employment_Type
- Monthly_Income
- City
- Branch_ID

### Loan_Applications

Contains:
- Loan_ID
- Customer_ID
- Loan_Type
- Loan_Amount
- Interest_Rate
- Loan_Tenure_Months
- EMI_Amount
- Application_Date
- Loan_Status
- Branch_ID

### Repayment_History

Contains:
- Repayment_ID
- Loan_ID
- Due_Date
- Payment_Date
- Amount_Due
- Amount_Paid
- Payment_Status

### Branch_Details

Contains:
- Branch_ID
- Branch_Name
- City
- Region

## 5. Python Data Generation

Python is used to generate the four datasets automatically instead of entering records manually.

The Faker library is used only to generate fictional customer names. Other values, such as age, income, loan amount, interest rate, city and repayment status, are generated using Python's random module.

The generated records use identifiers to connect customers, loans, repayments and branches.

The initial workbook is saved as:

`Banking_Risk_Analysis_Raw.xlsx`

## 6. Simulated Data-Quality Issues

Some intentional data-quality issues are included in the raw workbook so they can be identified and corrected manually in Microsoft Excel.

The issues include:

- Duplicate customer IDs.
- Missing customer information.
- Inconsistent employment-type labels.
- Invalid age values.
- Unusual monthly income values.
- Inconsistent date formats.
- Inconsistent loan and payment status labels.
- Negative loan or repayment amounts.
- Missing interest rates and payment amounts.

These issues help demonstrate the importance of data cleaning before performing financial analysis.

## 7. Excel Data Cleaning and Transformation

Microsoft Excel will be used to clean the original workbook manually.

The planned activities include:

- Identifying and handling duplicate customer records.
- Finding and treating missing values.
- Standardising city and employment-type names.
- Correcting invalid age and unusual income values.
- Standardising date formats.
- Correcting inconsistent loan and payment status labels.
- Checking loan and customer relationships.
- Calculating outstanding repayment amounts.
- Calculating overdue days.
- Categorising repayment records.
- Applying rule-based risk categories.

The cleaned workbook will be saved separately as:

`Banking_Risk_Analysis_Final.xlsx`

The original raw workbook will be retained as project evidence.

## 8. Rule-Based Risk Categorisation

The project uses the following simplified overdue-day rules:

| Overdue Days | Risk Category |
|---|---|
| 0 days | Low Risk |
| 1–30 days | Medium Risk |
| 31–60 days | High Risk |
| More than 60 days | Critical Risk |

These categories are simple analytical indicators for learning and reporting. They are not official credit scores or actual lending decisions.

## 9. Power BI Dashboard

After completing Excel cleaning, the final workbook will be imported into Power BI.

The planned report contains three pages:

### Page 1: Executive Financial Overview
- Total customers.
- Total loans.
- Total loan amount.
- Total outstanding amount.
- Repayment overview.
- High-level financial trends.

### Page 2: Loan Portfolio Analysis
- Loan volume by loan category.
- Loan amount by branch.
- Loan distribution by city.
- Customer segment analysis.
- Loan application trends.

### Page 3: Repayment and Risk Analysis
- Monthly repayment trends.
- Overdue accounts.
- Outstanding amounts.
- Repayment performance by loan category.
- Risk categories across branches and loan types.

## 10. GitHub Implementation

GitHub will be used to store and maintain the project files.

The repository will be named:

`Banking-Financial-Risk-Analytics`

The project will include Python source code, raw and cleaned Excel workbooks, Power BI reports and documentation.

Git commits, a separate documentation branch and a pull request will be used to demonstrate version-control practices.

## 11. Expected Project Outcome

The expected outcome is an end-to-end banking analytics solution that demonstrates how synthetic data can be generated using Python, cleaned using Excel, analysed using Power BI and maintained using GitHub.

The project aims to help understand loan portfolio performance, repayment patterns, outstanding balances and simplified financial risk indicators.

## 12. Project Limitations

- All customer and financial records are fictional.
- Risk categories use simplified overdue-day rules.
- The generated data is intended for educational and analytical purposes.
- Risk categories do not predict actual loan defaults.
- Dashboard findings will depend on the quality of the cleaned dataset.