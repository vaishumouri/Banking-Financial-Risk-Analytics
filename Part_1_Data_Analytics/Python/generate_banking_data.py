
import random
from datetime import date, timedelta, datetime
from pathlib import Path

from faker import Faker
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment


# ----------------------------------
# 1. BASIC SETTINGS
# ----------------------------------

random.seed(42)

fake = Faker("en_IN")
Faker.seed(42)

BASE_DIR = Path(__file__).resolve().parent.parent
EXCEL_DIR = BASE_DIR / "Excel"

EXCEL_DIR.mkdir(exist_ok=True)


# ----------------------------------
# 2. SAMPLE VALUES
# ----------------------------------

cities = [
    "Hyderabad", "Bengaluru", "Chennai", "Mumbai",
    "Delhi", "Kolkata", "Pune", "Vijayawada",
    "Warangal", "Visakhapatnam"
]

regions = [
    "North", "South", "East", "West", "Central"
]

employment_types = [
    "Salaried", "Self-Employed", "Business"
]

loan_types = [
    "Personal", "Home", "Vehicle"
]

loan_statuses = [
    "Approved", "Rejected", "Pending"
]

payment_statuses = [
    "Paid", "Pending", "Overdue", "Partially Paid"
]


# ----------------------------------
# 3. GENERATE BRANCH DETAILS
# ----------------------------------

branches = [
    ["Branch_ID", "Branch_Name", "City", "Region"]
]

for i in range(1, 21):

    branches.append([
        i,
        f"Branch {i}",
        random.choice(cities),
        random.choice(regions)
    ])


# ----------------------------------
# 4. GENERATE CUSTOMER DETAILS
# ----------------------------------

customers = [
    [
        "Customer_ID", "Customer_Name", "Age",
        "Employment_Type", "Monthly_Income",
        "City", "Branch_ID"
    ]
]

for i in range(1, 501):

    customers.append([
        i,
        fake.name(),
        random.randint(21, 65),
        random.choice(employment_types),
        random.randint(20000, 150000),
        random.choice(cities),
        random.randint(1, 20)
    ])


# ----------------------------------
# 5. ADD CUSTOMER DATA-QUALITY ISSUES
# ----------------------------------

# Duplicate Customer ID
customers[101][0] = customers[100][0]

# Missing customer city
customers[50][5] = None

# Inconsistent employment label
customers[75][3] = "salaried"

# Unusual age
customers[120][2] = 150

# Unusual monthly income
customers[150][4] = 99999999

# Missing monthly income
customers[200][4] = None


# ----------------------------------
# 6. GENERATE LOAN APPLICATIONS
# ----------------------------------

loans = [
    [
        "Loan_ID", "Customer_ID", "Loan_Type",
        "Loan_Amount", "Interest_Rate",
        "Loan_Tenure_Months", "EMI_Amount",
        "Application_Date", "Loan_Status",
        "Branch_ID"
    ]
]

for i in range(1, 701):

    customer_id = random.randint(1, 500)
    branch_id = random.randint(1, 20)

    loan_type = random.choice(loan_types)

    loan_amount = random.randint(50000, 2000000)

    interest_rate = round(random.uniform(7, 18), 2)

    tenure = random.choice([12, 24, 36, 48, 60])

    # Simple EMI estimate for synthetic data
    emi_amount = round(loan_amount / tenure, 2)

    application_date = date(2023, 1, 1) + timedelta(
        days=random.randint(0, 1400)
    )

    loan_status = random.choice(loan_statuses)

    loans.append([
        i,
        customer_id,
        loan_type,
        loan_amount,
        interest_rate,
        tenure,
        emi_amount,
        application_date.strftime("%Y-%m-%d"),
        loan_status,
        branch_id
    ])


# ----------------------------------
# 7. ADD LOAN DATA-QUALITY ISSUES
# ----------------------------------

# Different date format
loans[20][7] = "15-06-2024"

# Inconsistent loan status
loans[30][8] = "approved"

# Unusual loan amount
loans[40][3] = -10000

# Missing interest rate
loans[50][4] = None


# ----------------------------------
# 8. GENERATE REPAYMENT HISTORY
# ----------------------------------

repayments = [
    [
        "Repayment_ID", "Loan_ID", "Due_Date",
        "Payment_Date", "Amount_Due",
        "Amount_Paid", "Payment_Status"
    ]
]

for i in range(1, 3001):

    # Link repayment to an existing loan
    loan = loans[1 + ((i - 1) % 700)]

    loan_id = loan[0]
    emi_amount = loan[6]

    installment_number = ((i - 1) // 700) + 1

    # Handle both date formats in loan application dates
    try:
        application_date = datetime.strptime(
            loan[7], "%Y-%m-%d"
        ).date()

    except ValueError:
        application_date = datetime.strptime(
            loan[7], "%d-%m-%Y"
        ).date()

    due_date = application_date + timedelta(
        days=30 * installment_number
    )

    payment_status = random.choice(payment_statuses)

    if payment_status == "Paid":

        amount_paid = emi_amount

        payment_date = due_date + timedelta(
            days=random.randint(-5, 10)
        )

    elif payment_status == "Partially Paid":

        amount_paid = round(
            emi_amount * random.uniform(0.1, 0.8), 2
        )

        payment_date = due_date + timedelta(
            days=random.randint(0, 15)
        )

    else:

        amount_paid = 0
        payment_date = None

    repayments.append([
        i,
        loan_id,
        due_date.strftime("%Y-%m-%d"),
        payment_date.strftime("%Y-%m-%d") if payment_date else None,
        emi_amount,
        amount_paid,
        payment_status
    ])


# ----------------------------------
# 9. ADD REPAYMENT DATA-QUALITY ISSUES
# ----------------------------------

# Different due date format
repayments[20][2] = "25-08-2025"

# Inconsistent payment status
repayments[30][6] = "paid"

# Negative amount due
repayments[40][4] = -500

# Missing amount paid
repayments[50][5] = None

# Inconsistent payment status
repayments[60][6] = "OVER DUE"


# ----------------------------------
# 10. CREATE EXCEL WORKBOOK
# ----------------------------------

workbook = Workbook()

# Remove default sheet
default_sheet = workbook.active
workbook.remove(default_sheet)


# Add all four datasets as separate sheets
all_sheets = {
    "Customer_Details": customers,
    "Loan_Applications": loans,
    "Repayment_History": repayments,
    "Branch_Details": branches
}


for sheet_name, data in all_sheets.items():

    sheet = workbook.create_sheet(sheet_name)

    for row in data:
        sheet.append(row)

    # Format headings
    for cell in sheet[1]:

        cell.font = Font(
            bold=True,
            color="FFFFFF"
        )

        cell.fill = PatternFill(
            start_color="1F4E78",
            end_color="1F4E78",
            fill_type="solid"
        )

        cell.alignment = Alignment(
            horizontal="center"
        )

    # Adjust column widths
    for column in sheet.columns:

        max_length = 0
        column_letter = column[0].column_letter

        for cell in column:

            if cell.value is not None:

                max_length = max(
                    max_length,
                    len(str(cell.value))
                )

        sheet.column_dimensions[column_letter].width = min(
            max_length + 3, 30
        )


# ----------------------------------
# 11. SAVE RAW EXCEL FILE
# ----------------------------------

output_file = (
    EXCEL_DIR / "Banking_Risk_Analysis_Raw.xlsx"
)

workbook.save(output_file)


# ----------------------------------
# 12. DISPLAY RESULTS
# ----------------------------------

print("\nEXCEL FILE CREATED SUCCESSFULLY!")
print("----------------------------------")

print("Customers:", len(customers) - 1)
print("Loan Applications:", len(loans) - 1)
print("Repayment Records:", len(repayments) - 1)
print("Branches:", len(branches) - 1)

print("\nExcel file saved at:")
print(output_file)

print("\nSheets created:")

for sheet_name in all_sheets:
    print("-", sheet_name)
