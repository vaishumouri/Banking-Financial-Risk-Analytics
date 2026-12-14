"""
config.py - single place to adapt Part 2 to the REAL Part 1 workbook.

If your Part 1 workbook uses different sheet or column names, change them here
(or add an alias). Never rename or edit the original final workbook.
"""

APP_TITLE = "Banking & Financial Risk Analytics - AI Report Generator"
PROJECT_NAME = "Banking & Financial Risk Analytics"
CURRENCY = "₹"          # change to "$" etc. if needed
DATA_DISCLAIMER = (
    "All records are synthetic training data. Risk categories are simplified "
    "project indicators, not official credit-risk grades or regulatory "
    "classifications."
)

# ---------------------------------------------------------------- sheet names
SHEET_CUSTOMERS = "Customer_Details"
SHEET_LOANS = "Loan_Applications"
SHEET_REPAYMENTS = "Repayment_History"
SHEET_BRANCHES = "Branch_Details"

# Alternative names a sheet may have in your workbook -> canonical name above.
# Example: {"Loans": "Loan_Applications"}
SHEET_ALIASES = {}

# ------------------------------------------------------------ required columns
# Analysis cannot run without these.
REQUIRED_COLUMNS = {
    SHEET_CUSTOMERS: ["Customer_ID", "Branch_ID"],
    SHEET_LOANS: ["Loan_ID", "Customer_ID", "Loan_Type", "Loan_Amount", "Loan_Status"],
    SHEET_REPAYMENTS: ["Repayment_ID", "Loan_ID", "Amount_Due", "Amount_Paid"],
    SHEET_BRANCHES: ["Branch_ID", "Branch_Name"],
}

# Used when present; the app degrades gracefully (and says so) when absent.
OPTIONAL_COLUMNS = {
    SHEET_CUSTOMERS: ["Age", "Employment_Type", "Monthly_Income", "City"],
    SHEET_LOANS: ["Branch_ID", "Interest_Rate", "Loan_Tenure_Months", "EMI_Amount"],
    SHEET_REPAYMENTS: ["Due_Date", "Payment_Date", "Payment_Status",
                       "Overdue_Days", "Risk_Category"],
    SHEET_BRANCHES: ["City", "Region"],
}

# Rename columns found in YOUR workbook to the canonical names used by the code.
# Example: {"Loan_Applications": {"Loan_Amt": "Loan_Amount"}}
COLUMN_ALIASES = {}

NUMERIC_COLUMNS = ["Loan_Amount", "Interest_Rate", "Loan_Tenure_Months", "EMI_Amount",
                   "Amount_Due", "Amount_Paid", "Overdue_Days", "Monthly_Income", "Age"]
DATE_COLUMNS = ["Due_Date", "Payment_Date"]

# ------------------------------------------------- KPI definitions (reuse Part 1)
# Loans whose status is listed here are OUT of scope for every KPI.
EXCLUDED_LOAN_STATUSES = ["Rejected"]
# An overdue repayment record: Overdue_Days > threshold AND amount still unpaid.
OVERDUE_DAYS_THRESHOLD = 0
# Fallback when Overdue_Days is missing: Payment_Status values meaning overdue.
OVERDUE_STATUS_VALUES = ["overdue", "late", "missed", "defaulted"]
# Order of risk categories, lowest -> highest (case-insensitive).
RISK_ORDER = ["Low", "Medium", "High"]
# Minimum loans a group needs before we rank it on a percentage (avoids noise).
MIN_LOANS_FOR_RATE_COMPARISON = 5

# --------------------------------------------------------------- anomaly rules
ANOMALY_OVERDUE_DAYS = 180       # very long overdue
ANOMALY_IQR_MULTIPLIER = 3.0     # loan-amount outlier within its loan type

# --------------------------------------------------------------------- AI model
DEFAULT_OLLAMA_MODEL = "llama3.2"
DEFAULT_OLLAMA_HOST = "http://localhost:11434"
AI_TEMPERATURE = 0.2
AI_SEED = 42
AI_MAX_TOKENS = 700
