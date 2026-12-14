"""
generate_sample_workbook.py - creates a SYNTHETIC stand-in for the Part 1 workbook.

Use it only to demo / test Part 2 when you do not have the real
Banking_Risk_Analysis_Final.xlsx at hand. For the capstone submission, upload your
real Part 1 workbook (never replace it with this file).

    python generate_sample_workbook.py

Creates in ./sample_data/:
  Banking_Risk_Analysis_Final_SAMPLE.xlsx            (data up to 30-Sep-2025)
  Banking_Risk_Analysis_Final_SAMPLE_PrevMonth.xlsx  (same bank, data up to 31-Aug-2025)
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parent / "sample_data"

BRANCHES = [
    ("BR001", "Hyderabad Central", "Hyderabad", "South"),
    ("BR002", "Warangal Main", "Warangal", "South"),
    ("BR003", "Karimnagar Town", "Karimnagar", "South"),
    ("BR004", "Vijayawada Road", "Vijayawada", "South"),
    ("BR005", "Mumbai Fort", "Mumbai", "West"),
    ("BR006", "Pune Camp", "Pune", "West"),
    ("BR007", "Delhi Connaught", "Delhi", "North"),
    ("BR008", "Chennai Anna Nagar", "Chennai", "South"),
]
BRANCH_RISK = {"BR001": 0.8, "BR002": 1.6, "BR003": 1.3, "BR004": 1.0,
               "BR005": 0.9, "BR006": 1.1, "BR007": 1.9, "BR008": 0.7}
LOAN_TYPES = {  # type: (min amt, max amt, rate range, tenure options, risk multiplier, weight)
    "Home Loan": (1_500_000, 8_000_000, (8.0, 9.5), [120, 180, 240], 0.5, 0.20),
    "Vehicle Loan": (300_000, 1_800_000, (9.0, 12.0), [36, 48, 60], 1.7, 0.22),
    "Personal Loan": (50_000, 900_000, (11.0, 16.0), [12, 24, 36], 1.5, 0.28),
    "Education Loan": (200_000, 2_500_000, (8.5, 11.0), [48, 60, 84], 0.8, 0.12),
    "Business Loan": (500_000, 5_000_000, (10.0, 14.0), [24, 36, 60], 1.3, 0.13),
    "Gold Loan": (30_000, 600_000, (7.5, 10.0), [6, 12, 18], 0.6, 0.05),
}
CITIES = [b[2] for b in BRANCHES]
EMPLOYMENT = ["Salaried", "Self-Employed", "Business Owner", "Student", "Retired"]


def _emi(p: float, annual_rate: float, n: int) -> float:
    r = annual_rate / 1200
    return p * r * (1 + r) ** n / ((1 + r) ** n - 1)


def build(as_of: date, seed: int = 2025) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    n_cust, n_loans = 600, 900

    br = pd.DataFrame(BRANCHES, columns=["Branch_ID", "Branch_Name", "City", "Region"])

    branch_ids = [b[0] for b in BRANCHES]
    cust = pd.DataFrame({
        "Customer_ID": [f"C{i:04d}" for i in range(1, n_cust + 1)],
        "Age": rng.integers(21, 70, n_cust),
        "Employment_Type": rng.choice(EMPLOYMENT, n_cust, p=[.5, .22, .14, .06, .08]),
        "Monthly_Income": (rng.lognormal(10.9, 0.5, n_cust) // 100 * 100).astype(int),
        "Branch_ID": rng.choice(branch_ids, n_cust),
    })
    cust["City"] = cust["Branch_ID"].map(br.set_index("Branch_ID")["City"])
    cust = cust[["Customer_ID", "Age", "Employment_Type", "Monthly_Income", "City", "Branch_ID"]]

    types = list(LOAN_TYPES)
    weights = [LOAN_TYPES[t][5] for t in types]
    loans, reps = [], []
    rep_id = 1
    for i in range(1, n_loans + 1):
        lrng = np.random.default_rng(seed * 1000 + i)          # per-loan, independent of as_of
        c = cust.iloc[int(lrng.integers(0, n_cust))]
        ltype = str(lrng.choice(types, p=weights))
        lo, hi, rate_rng, tenures, type_risk, _ = LOAN_TYPES[ltype]
        amount = round(float(lrng.uniform(lo, hi)), -3)
        rate = round(float(lrng.uniform(*rate_rng)), 2)
        tenure = int(lrng.choice(tenures))
        emi = round(_emi(amount, rate, tenure), 0)
        start = date(2024, 1, 5) + timedelta(days=int(lrng.integers(0, 520)))
        status_roll = lrng.random()
        if status_roll < 0.07:
            status = "Rejected"
        else:
            status = "Active"
        loans.append([f"L{i:04d}", c["Customer_ID"], ltype, amount, rate, tenure, emi, status,
                      c["Branch_ID"]])
        if status == "Rejected":
            continue

        p_bad = 0.011 * BRANCH_RISK[c["Branch_ID"]] * type_risk * (1.4 if c["Monthly_Income"] < 40000 else 1)
        months = max(0, (as_of.year - start.year) * 12 + as_of.month - start.month)
        months = min(months + 1, tenure)
        for m in range(months):
            due = (pd.Timestamp(start) + pd.DateOffset(months=m)).date()
            if due > as_of:
                break
            roll = lrng.random()
            delay = int(lrng.integers(1, 31))
            pay_date, paid, status_txt = due, float(emi), "Paid"
            if roll < p_bad * 0.45:                      # missed
                pay_date, paid = None, 0.0
            elif roll < p_bad * 0.45 + p_bad * 0.55:     # partial
                pay_date, paid = due + timedelta(days=delay), round(emi * float(lrng.uniform(.3, .9)), 0)
            elif roll < p_bad * 0.45 + p_bad * 0.55 + 0.07:   # late, fully paid
                pay_date = due + timedelta(days=delay)
            if pay_date is not None and pay_date > as_of:    # not yet paid at as_of
                pay_date, paid = None, 0.0
            if pay_date is None:
                overdue = (as_of - due).days
                status_txt = "Overdue" if overdue > 0 else "Pending"
            else:
                overdue = (pay_date - due).days
                status_txt = "Paid" if overdue == 0 else ("Paid Late" if paid >= emi else "Partially Paid")
                if paid < emi:
                    overdue = max(overdue, 1)
                    status_txt = "Partially Paid"
            risk = "Low" if overdue == 0 else ("Medium" if overdue <= 30 else "High")
            reps.append([f"R{rep_id:06d}", f"L{i:04d}", pd.Timestamp(due),
                         pd.Timestamp(pay_date) if pay_date else pd.NaT, emi, paid, status_txt,
                         int(overdue), risk])
            rep_id += 1

    loans = pd.DataFrame(loans, columns=["Loan_ID", "Customer_ID", "Loan_Type", "Loan_Amount",
                                         "Interest_Rate", "Loan_Tenure_Months", "EMI_Amount",
                                         "Loan_Status", "Branch_ID"])
    rep = pd.DataFrame(reps, columns=["Repayment_ID", "Loan_ID", "Due_Date", "Payment_Date",
                                      "Amount_Due", "Amount_Paid", "Payment_Status",
                                      "Overdue_Days", "Risk_Category"])

    # Loans that completed their full tenure by as_of are Closed.
    counts = rep.groupby("Loan_ID").size()
    done = loans.set_index("Loan_ID")["Loan_Tenure_Months"]
    closed_ids = [lid for lid, n in counts.items() if n >= done[lid]
                  and rep.loc[rep.Loan_ID == lid, "Amount_Paid"].ge(rep.loc[rep.Loan_ID == lid, "Amount_Due"]).all()]
    loans.loc[loans.Loan_ID.isin(closed_ids), "Loan_Status"] = "Closed"

    # A handful of deliberately odd records so the anomaly rules have something to find.
    if len(rep) > 100:
        rep.loc[rep.index[10], "Amount_Paid"] = rep.loc[rep.index[10], "Amount_Due"] * 2.5   # overpayment
        rep.loc[rep.index[55], "Amount_Paid"] = rep.loc[rep.index[55], "Amount_Due"] * 1.8
        rep.loc[rep.index[80], "Amount_Paid"] = -2500.0                                      # negative
        loans.loc[loans.index[7], "Loan_Amount"] = 95_000_000.0                               # outlier
    return {"Customer_Details": cust, "Loan_Applications": loans,
            "Repayment_History": rep, "Branch_Details": br}


def write(path: Path, data: dict[str, pd.DataFrame]) -> None:
    with pd.ExcelWriter(path, engine="openpyxl", datetime_format="YYYY-MM-DD",
                        date_format="YYYY-MM-DD") as xw:
        for sheet, df in data.items():
            df.to_excel(xw, sheet_name=sheet, index=False)
            ws = xw.sheets[sheet]
            for idx, col in enumerate(df.columns, start=1):
                ws.column_dimensions[ws.cell(1, idx).column_letter].width = max(12, len(col) + 3)
            ws.freeze_panes = "A2"


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    write(OUT / "Banking_Risk_Analysis_Final_SAMPLE.xlsx", build(date(2025, 9, 30)))
    write(OUT / "Banking_Risk_Analysis_Final_SAMPLE_PrevMonth.xlsx", build(date(2025, 8, 31)))
    print("Sample workbooks written to", OUT)
