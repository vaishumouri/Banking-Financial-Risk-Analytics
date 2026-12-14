"""
analysis.py - all numerical work happens here (Pandas). The AI never calculates.

Key rule to avoid double counting: LOAN-level measures (loan amount) and
REPAYMENT-level measures (due / paid / outstanding) are calculated separately.
Repayment rows are first aggregated to one row per loan, and only then joined
to the loan table. Loan amounts are therefore never multiplied by the number
of repayment rows.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

import config as cfg

NOT_AVAILABLE = "Not available in the supplied data"

KPI_DEFINITIONS = [
    ("Total customers", "Distinct Customer_ID values in Customer_Details."),
    ("Total loans", "Distinct Loan_ID values in Loan_Applications, excluding loans whose status is "
                    f"in {cfg.EXCLUDED_LOAN_STATUSES} (the agreed loan-status scope)."),
    ("Total loan amount", "Sum of Loan_Amount for the in-scope loans (one row per loan)."),
    ("Repayments received", "Sum of Amount_Paid on repayment records of in-scope loans. "
                            "Negative or blank Amount_Paid is treated as 0 and flagged."),
    ("Outstanding amount", "Sum of positive (Amount_Due - Amount_Paid) per repayment record. "
                           "Over-payments on one record do not offset shortfalls on another."),
    ("Overdue loan", f"An in-scope loan with at least one repayment record where Overdue_Days > "
                     f"{cfg.OVERDUE_DAYS_THRESHOLD} AND the record is not fully paid. "
                     "Unit counted: LOANS (not customers)."),
    ("Overdue balance", "Outstanding amount on the overdue repayment records described above."),
    ("Overdue percentage", "Overdue loans / total in-scope loans x 100."),
    ("Collection rate", "Repayments received / Amount_Due on repayment records x 100."),
    ("Risk distribution", "Each loan is placed in the highest Risk_Category found on any of its "
                          "repayment records; loans without repayment records are 'Not rated'."),
]


def money(x: float | None) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return NOT_AVAILABLE
    return f"{cfg.CURRENCY}{x:,.0f}"


def pct(x: float | None, d: int = 1) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return NOT_AVAILABLE
    return f"{x:.{d}f}%"


def _div(a: float, b: float) -> float:
    return float(a) / float(b) * 100 if b else 0.0


@dataclass
class AnalysisResult:
    kpis: dict[str, Any]
    branch: pd.DataFrame
    loan_type: pd.DataFrame
    risk: pd.DataFrame
    monthly: pd.DataFrame
    loan_level: pd.DataFrame
    repayments: pd.DataFrame
    data_quality: dict[str, Any]
    period: str
    capabilities: dict[str, bool] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


# ------------------------------------------------------------------ preparation
def _prepare(data: dict[str, pd.DataFrame]):
    dq: dict[str, Any] = {}
    cust = data[cfg.SHEET_CUSTOMERS].copy()
    loans = data[cfg.SHEET_LOANS].copy()
    rep = data[cfg.SHEET_REPAYMENTS].copy()
    br = data[cfg.SHEET_BRANCHES].copy()

    for df, key, name in ((cust, "Customer_ID", "customers"), (loans, "Loan_ID", "loans"),
                          (rep, "Repayment_ID", "repayments"), (br, "Branch_ID", "branches")):
        dq[f"blank_key_{name}"] = int(df[key].isna().sum())
    cust = cust.dropna(subset=["Customer_ID"])
    loans = loans.dropna(subset=["Loan_ID"])
    rep = rep.dropna(subset=["Repayment_ID", "Loan_ID"])

    dq["duplicate_customers"] = int(cust.duplicated("Customer_ID").sum())
    dq["duplicate_loans"] = int(loans.duplicated("Loan_ID").sum())
    dq["duplicate_repayments"] = int(rep.duplicated("Repayment_ID").sum())
    cust = cust.drop_duplicates("Customer_ID")
    loans = loans.drop_duplicates("Loan_ID")
    rep = rep.drop_duplicates("Repayment_ID")

    # branch on the loan: use the loan's own Branch_ID, else the customer's branch
    cust_branch = cust.set_index("Customer_ID")["Branch_ID"]
    if "Branch_ID" not in loans.columns:
        loans["Branch_ID"] = loans["Customer_ID"].map(cust_branch)
    else:
        loans["Branch_ID"] = loans["Branch_ID"].fillna(loans["Customer_ID"].map(cust_branch))
    dq["loans_without_branch"] = int(loans["Branch_ID"].isna().sum())
    loans["Branch_ID"] = loans["Branch_ID"].fillna("Unknown")
    loans["Loan_Type"] = loans["Loan_Type"].fillna("Unknown")
    loans["Loan_Status"] = loans["Loan_Status"].fillna("Unknown")

    excluded = {s.lower() for s in cfg.EXCLUDED_LOAN_STATUSES}
    in_scope = ~loans["Loan_Status"].astype(str).str.strip().str.lower().isin(excluded)
    dq["loans_out_of_scope"] = int((~in_scope).sum())
    dq["loans_missing_amount"] = int(loans.loc[in_scope, "Loan_Amount"].isna().sum())
    dq["loans_unknown_customer"] = int((~loans["Customer_ID"].isin(cust["Customer_ID"])).sum())
    all_loans = loans
    loans = loans[in_scope].copy()

    dq["repayments_unknown_loan"] = int((~rep["Loan_ID"].isin(all_loans["Loan_ID"])).sum())
    rep_out = int((rep["Loan_ID"].isin(all_loans["Loan_ID"]) &
                   ~rep["Loan_ID"].isin(loans["Loan_ID"])).sum())
    dq["repayments_on_out_of_scope_loans"] = rep_out
    rep = rep[rep["Loan_ID"].isin(loans["Loan_ID"])].copy()

    dq["repayments_missing_due"] = int(rep["Amount_Due"].isna().sum())
    dq["repayments_missing_paid"] = int(rep["Amount_Paid"].isna().sum())
    dq["repayments_negative_paid"] = int((rep["Amount_Paid"] < 0).sum())
    dq["repayments_paid_above_due"] = int((rep["Amount_Paid"] > rep["Amount_Due"]).sum())
    return cust, loans, rep, br, dq


def _flag_overdue(rep: pd.DataFrame) -> tuple[pd.Series, bool]:
    if "Overdue_Days" in rep.columns and rep["Overdue_Days"].notna().any():
        days = rep["Overdue_Days"].fillna(0)
        return (days > cfg.OVERDUE_DAYS_THRESHOLD), True
    if "Payment_Status" in rep.columns and rep["Payment_Status"].notna().any():
        s = rep["Payment_Status"].astype(str).str.strip().str.lower()
        return s.isin(cfg.OVERDUE_STATUS_VALUES), True
    return pd.Series(False, index=rep.index), False


def _period_text(rep: pd.DataFrame) -> str:
    if "Due_Date" not in rep.columns or rep["Due_Date"].notna().sum() == 0:
        return NOT_AVAILABLE
    lo, hi = rep["Due_Date"].min(), rep["Due_Date"].max()
    return f"{lo:%d %b %Y} to {hi:%d %b %Y}"


# ---------------------------------------------------------------- main analysis
def analyse(data: dict[str, pd.DataFrame]) -> AnalysisResult:
    cust, loans, rep, br, dq = _prepare(data)

    caps = {
        "overdue": False,
        "risk": "Risk_Category" in rep.columns and rep["Risk_Category"].notna().any(),
        "dates": "Due_Date" in rep.columns and rep["Due_Date"].notna().any(),
        "region": "Region" in br.columns,
    }

    # ---- repayment-record level
    rep["paid_clean"] = rep["Amount_Paid"].fillna(0).clip(lower=0)
    rep["due_clean"] = rep["Amount_Due"]
    rep["shortfall"] = (rep["due_clean"] - rep["paid_clean"]).clip(lower=0).fillna(0)
    flag, caps["overdue"] = _flag_overdue(rep)
    rep["is_overdue"] = flag & (rep["shortfall"] > 0)
    rep["overdue_balance"] = np.where(rep["is_overdue"], rep["shortfall"], 0.0)
    rep["overdue_days_clean"] = (rep["Overdue_Days"].fillna(0)
                                 if "Overdue_Days" in rep.columns else 0)

    # ---- aggregate repayments to ONE row per loan, then join to loans
    agg = rep.groupby("Loan_ID").agg(
        repayment_records=("Repayment_ID", "count"),
        amount_due=("due_clean", "sum"),
        repaid=("paid_clean", "sum"),
        outstanding=("shortfall", "sum"),
        overdue_records=("is_overdue", "sum"),
        overdue_balance=("overdue_balance", "sum"),
        max_overdue_days=("overdue_days_clean", "max"),
    )
    if caps["risk"]:
        order = {r.lower(): i for i, r in enumerate(cfg.RISK_ORDER)}
        rank = rep["Risk_Category"].astype(str).str.strip().str.lower().map(order)
        tmp = rep.assign(_r=rank, _c=rep["Risk_Category"].astype(str).str.strip())
        tmp = tmp.dropna(subset=["_r"]).sort_values("_r")
        worst = tmp.groupby("Loan_ID").tail(1).set_index("Loan_ID")["_c"]
        agg["worst_risk"] = worst
    ll = loans.merge(agg, how="left", left_on="Loan_ID", right_index=True)
    for c in ["repayment_records", "amount_due", "repaid", "outstanding", "overdue_records",
              "overdue_balance", "max_overdue_days"]:
        ll[c] = ll[c].fillna(0)
    ll["is_overdue_loan"] = ll["overdue_records"] > 0
    ll["Loan_Amount"] = ll["Loan_Amount"].fillna(0)
    if caps["risk"]:
        ll["worst_risk"] = ll["worst_risk"].fillna("Not rated")

    assert len(ll) == len(loans), "join multiplied loan rows"          # double-count guard

    # ---- KPIs
    n_loans = len(ll)
    total_due = float(rep["due_clean"].sum())
    k: dict[str, Any] = {
        "total_customers": int(cust["Customer_ID"].nunique()),
        "customers_with_loans": int(ll["Customer_ID"].nunique()),
        "total_loans": int(n_loans),
        "total_loan_amount": float(ll["Loan_Amount"].sum()),
        "average_loan_amount": float(ll["Loan_Amount"].mean()) if n_loans else 0.0,
        "repayment_records": int(len(rep)),
        "amount_due": total_due,
        "repayments_received": float(ll["repaid"].sum()),
        "outstanding_amount": float(ll["outstanding"].sum()),
        "collection_rate_pct": _div(ll["repaid"].sum(), total_due),
    }
    if caps["overdue"]:
        k["overdue_loan_count"] = int(ll["is_overdue_loan"].sum())
        k["overdue_loan_pct"] = _div(k["overdue_loan_count"], n_loans)
        k["overdue_balance"] = float(ll["overdue_balance"].sum())
        k["overdue_balance_share_of_outstanding_pct"] = _div(k["overdue_balance"],
                                                             k["outstanding_amount"])
    else:
        k["overdue_loan_count"] = k["overdue_loan_pct"] = k["overdue_balance"] = None
        k["overdue_balance_share_of_outstanding_pct"] = None
    status_counts = (loans["Loan_Status"].astype(str).value_counts().to_dict())
    k["loan_status_counts"] = {str(a): int(b) for a, b in status_counts.items()}

    # ---- branch summary
    g = ll.groupby("Branch_ID").agg(
        loans=("Loan_ID", "count"), loan_amount=("Loan_Amount", "sum"),
        repayments_received=("repaid", "sum"), outstanding=("outstanding", "sum"),
        overdue_loans=("is_overdue_loan", "sum"), overdue_balance=("overdue_balance", "sum"),
    ).reset_index()
    br_cols = ["Branch_ID", "Branch_Name"] + (["Region"] if caps["region"] else [])
    branch = br[br_cols].drop_duplicates("Branch_ID").merge(g, how="outer", on="Branch_ID")
    branch["Branch_Name"] = branch["Branch_Name"].fillna(branch["Branch_ID"].astype(str) + " (not in Branch_Details)")
    for c in ["loans", "loan_amount", "repayments_received", "outstanding", "overdue_loans",
              "overdue_balance"]:
        branch[c] = branch[c].fillna(0)
    branch["loans"] = branch["loans"].astype(int)
    branch["overdue_loans"] = branch["overdue_loans"].astype(int)
    branch["overdue_pct"] = [_div(a, b) for a, b in zip(branch["overdue_loans"], branch["loans"])]
    branch["share_of_loan_amount_pct"] = [_div(a, k["total_loan_amount"]) for a in branch["loan_amount"]]
    branch = branch.sort_values("outstanding", ascending=False).reset_index(drop=True)

    # ---- loan type summary
    lt = ll.groupby("Loan_Type").agg(
        loans=("Loan_ID", "count"), loan_amount=("Loan_Amount", "sum"),
        repayments_received=("repaid", "sum"), outstanding=("outstanding", "sum"),
        overdue_loans=("is_overdue_loan", "sum"), overdue_balance=("overdue_balance", "sum"),
    ).reset_index()
    lt["overdue_loans"] = lt["overdue_loans"].astype(int)
    lt["overdue_pct"] = [_div(a, b) for a, b in zip(lt["overdue_loans"], lt["loans"])]
    lt["share_of_loan_amount_pct"] = [_div(a, k["total_loan_amount"]) for a in lt["loan_amount"]]
    loan_type = lt.sort_values("loan_amount", ascending=False).reset_index(drop=True)

    # ---- risk distribution
    if caps["risk"]:
        rk = ll.groupby("worst_risk").agg(loans=("Loan_ID", "count"),
                                          loan_amount=("Loan_Amount", "sum"),
                                          outstanding=("outstanding", "sum")).reset_index()
        rk = rk.rename(columns={"worst_risk": "Risk_Category"})
        rk["share_of_loans_pct"] = [_div(a, n_loans) for a in rk["loans"]]
        rk["share_of_outstanding_pct"] = [_div(a, k["outstanding_amount"]) for a in rk["outstanding"]]
        order = {r.lower(): i for i, r in enumerate(cfg.RISK_ORDER)}
        rk["_o"] = rk["Risk_Category"].astype(str).str.lower().map(order).fillna(99)
        risk = rk.sort_values("_o").drop(columns="_o").reset_index(drop=True)
    else:
        risk = pd.DataFrame(columns=["Risk_Category", "loans", "loan_amount", "outstanding",
                                     "share_of_loans_pct", "share_of_outstanding_pct"])

    # ---- monthly trend (repayment records by due month)
    if caps["dates"]:
        m = rep.dropna(subset=["Due_Date"]).copy()
        m["Month"] = m["Due_Date"].dt.to_period("M").astype(str)
        monthly = m.groupby("Month").agg(
            records=("Repayment_ID", "count"), amount_due=("due_clean", "sum"),
            amount_paid=("paid_clean", "sum"), outstanding=("shortfall", "sum"),
            overdue_balance=("overdue_balance", "sum")).reset_index()
        monthly["collection_rate_pct"] = [_div(p, d) for p, d in zip(monthly["amount_paid"], monthly["amount_due"])]
    else:
        monthly = pd.DataFrame(columns=["Month", "records", "amount_due", "amount_paid",
                                        "outstanding", "overdue_balance", "collection_rate_pct"])

    notes = ["Python calculated every figure; the AI only explains them.", cfg.DATA_DISCLAIMER]
    if not caps["overdue"]:
        notes.append("Overdue_Days / Payment_Status not found: overdue measures are "
                     f"'{NOT_AVAILABLE}'.")
    if not caps["risk"]:
        notes.append(f"Risk_Category not found: risk distribution is '{NOT_AVAILABLE}'.")
    if not caps["dates"]:
        notes.append(f"Due_Date not found: monthly trend and reporting period are '{NOT_AVAILABLE}'.")

    return AnalysisResult(kpis=k, branch=branch, loan_type=loan_type, risk=risk, monthly=monthly,
                          loan_level=ll, repayments=rep, data_quality=dq, period=_period_text(rep),
                          capabilities=caps, notes=notes)


# ------------------------------------------------------------------ KPI table
def kpi_table(res: AnalysisResult) -> pd.DataFrame:
    k = res.kpis
    rows = [
        ("Total customers", f"{k['total_customers']:,}"),
        ("Total loans (in scope)", f"{k['total_loans']:,}"),
        ("Total loan amount", money(k["total_loan_amount"])),
        ("Repayments received", money(k["repayments_received"])),
        ("Outstanding amount", money(k["outstanding_amount"])),
        ("Collection rate", pct(k["collection_rate_pct"])),
        ("Overdue loans", f"{k['overdue_loan_count']:,}" if k["overdue_loan_count"] is not None else NOT_AVAILABLE),
        ("Overdue percentage", pct(k["overdue_loan_pct"])),
        ("Overdue balance", money(k["overdue_balance"])),
    ]
    return pd.DataFrame(rows, columns=["KPI", "Value"])


# --------------------------------------------------------------- observations
def build_observations(res: AnalysisResult) -> list[dict[str, Any]]:
    """Measurable, Python-calculated observations (each is traceable evidence)."""
    obs: list[dict[str, Any]] = []
    k, br, lt = res.kpis, res.branch, res.loan_type
    brr = br[br["loans"] > 0]

    def add(title, text, evidence):
        obs.append({"id": f"OBS-{len(obs) + 1}", "title": title, "observation": text,
                    "evidence": evidence})

    if len(brr):
        t = brr.sort_values("outstanding", ascending=False).iloc[0]
        add("Highest outstanding amount by branch",
            f"{t.Branch_Name} has the highest outstanding amount at {money(t.outstanding)}, "
            f"{pct(_div(t.outstanding, k['outstanding_amount']))} of the portfolio total of "
            f"{money(k['outstanding_amount'])}.",
            {"branch": t.Branch_Name, "outstanding": money(t.outstanding),
             "share_of_total_outstanding": pct(_div(t.outstanding, k['outstanding_amount'])),
             "branch_loans": int(t.loans)})
    if caps_ok(res, "overdue") and len(brr):
        t = brr.sort_values("overdue_balance", ascending=False).iloc[0]
        add("Largest overdue balance by branch",
            f"{t.Branch_Name} has the largest overdue balance at {money(t.overdue_balance)} "
            f"across {int(t.overdue_loans)} overdue loans.",
            {"branch": t.Branch_Name, "overdue_balance": money(t.overdue_balance),
             "overdue_loans": int(t.overdue_loans), "branch_loans": int(t.loans)})
        elig = brr[brr["loans"] >= cfg.MIN_LOANS_FOR_RATE_COMPARISON]
        if len(elig):
            t = elig.sort_values("overdue_pct", ascending=False).iloc[0]
            add("Highest overdue percentage by branch",
                f"{t.Branch_Name} has the highest share of overdue loans at {pct(t.overdue_pct)} "
                f"({int(t.overdue_loans)} of {int(t.loans)} loans) versus {pct(k['overdue_loan_pct'])} "
                "for the whole portfolio.",
                {"branch": t.Branch_Name, "overdue_pct": pct(t.overdue_pct),
                 "portfolio_overdue_pct": pct(k["overdue_loan_pct"])})
        eligt = lt[lt["loans"] >= cfg.MIN_LOANS_FOR_RATE_COMPARISON]
        if len(eligt):
            t = eligt.sort_values("overdue_pct", ascending=False).iloc[0]
            add("Loan category with the highest overdue percentage",
                f"{t.Loan_Type} has the highest overdue percentage at {pct(t.overdue_pct)} "
                f"({int(t.overdue_loans)} of {int(t.loans)} loans), against {pct(k['overdue_loan_pct'])} "
                "for the portfolio.",
                {"loan_type": t.Loan_Type, "overdue_pct": pct(t.overdue_pct),
                 "overdue_balance": money(t.overdue_balance)})
    if len(lt):
        t = lt.iloc[0]
        add("Largest loan category by amount",
            f"{t.Loan_Type} is the largest category with {money(t.loan_amount)} "
            f"({pct(t.share_of_loan_amount_pct)} of total loan amount) across {int(t.loans)} loans.",
            {"loan_type": t.Loan_Type, "loan_amount": money(t.loan_amount),
             "share": pct(t.share_of_loan_amount_pct)})
    add("Overall collection rate",
        f"Repayments received are {money(k['repayments_received'])} against "
        f"{money(k['amount_due'])} due, a collection rate of {pct(k['collection_rate_pct'])}; "
        f"{money(k['outstanding_amount'])} remains outstanding.",
        {"collection_rate": pct(k["collection_rate_pct"]),
         "amount_due": money(k["amount_due"]),
         "repayments_received": money(k["repayments_received"])})
    if len(res.risk) and caps_ok(res, "risk"):
        hi = res.risk[res.risk["Risk_Category"].astype(str).str.lower() == cfg.RISK_ORDER[-1].lower()]
        if len(hi):
            t = hi.iloc[0]
            add("Exposure in the highest risk category",
                f"{int(t.loans)} loans ({pct(t.share_of_loans_pct)} of loans) sit in the "
                f"'{t.Risk_Category}' project risk category and account for "
                f"{pct(t.share_of_outstanding_pct)} of the outstanding amount ({money(t.outstanding)}).",
                {"risk_category": str(t.Risk_Category), "loans": int(t.loans),
                 "share_of_outstanding": pct(t.share_of_outstanding_pct)})
    if len(res.monthly) >= 2:
        a, b = res.monthly.iloc[-2], res.monthly.iloc[-1]
        add("Latest month versus previous month",
            f"For {b.Month} the collection rate is {pct(b.collection_rate_pct)} compared with "
            f"{pct(a.collection_rate_pct)} in {a.Month}; outstanding for the month is "
            f"{money(b.outstanding)} versus {money(a.outstanding)}.",
            {"latest_month": b.Month, "latest_collection_rate": pct(b.collection_rate_pct),
             "previous_month": a.Month, "previous_collection_rate": pct(a.collection_rate_pct)})
    if len(brr):
        t = brr.sort_values("loan_amount", ascending=False).iloc[0]
        add("Branch concentration of loan amount",
            f"{t.Branch_Name} holds {pct(t.share_of_loan_amount_pct)} of the total loan amount "
            f"({money(t.loan_amount)}).",
            {"branch": t.Branch_Name, "share_of_loan_amount": pct(t.share_of_loan_amount_pct)})
    return obs


def caps_ok(res: AnalysisResult, key: str) -> bool:
    return bool(res.capabilities.get(key))


# ------------------------------------------------------------------ AI context
def build_ai_context(res: AnalysisResult, max_branches: int = 12) -> dict[str, Any]:
    """Compact, aggregated context for the model - no customer-level rows."""
    k = res.kpis

    def disp(v, kind):
        return money(v) if kind == "money" else pct(v) if kind == "pct" else v

    kpi_ctx = {
        "total_customers": k["total_customers"],
        "customers_with_loans": k["customers_with_loans"],
        "total_loans": k["total_loans"],
        "average_loan_amount": disp(k["average_loan_amount"], "money"),
        "total_loan_amount": disp(k["total_loan_amount"], "money"),
        "repayments_received": disp(k["repayments_received"], "money"),
        "amount_due": disp(k["amount_due"], "money"),
        "outstanding_amount": disp(k["outstanding_amount"], "money"),
        "collection_rate": disp(k["collection_rate_pct"], "pct"),
        "overdue_loan_count": k["overdue_loan_count"] if k["overdue_loan_count"] is not None else NOT_AVAILABLE,
        "overdue_loan_percentage": disp(k["overdue_loan_pct"], "pct"),
        "overdue_balance": disp(k["overdue_balance"], "money"),
    }

    def rows(df, cols_money, cols_pct, keep):
        out = []
        for _, r in df.iterrows():
            d = {}
            for c in keep:
                v = r[c]
                d[c] = disp(v, "money") if c in cols_money else disp(v, "pct") if c in cols_pct \
                    else (int(v) if isinstance(v, (np.integer,)) else v)
            out.append(d)
        return out

    m_cols = {"loan_amount", "repayments_received", "outstanding", "overdue_balance", "amount_due",
              "amount_paid"}
    p_cols = {"overdue_pct", "share_of_loan_amount_pct", "share_of_loans_pct",
              "share_of_outstanding_pct", "collection_rate_pct"}
    top_branches = res.branch.head(max_branches)
    ctx = {
        "reporting_period": res.period,
        "kpis": kpi_ctx,
        "branches_ranked_by_outstanding": rows(
            top_branches, m_cols, p_cols,
            ["Branch_Name", "loans", "loan_amount", "share_of_loan_amount_pct", "outstanding",
             "overdue_loans", "overdue_balance", "overdue_pct"]),
        "loan_categories_ranked_by_loan_amount": rows(
            res.loan_type, m_cols, p_cols,
            ["Loan_Type", "loans", "loan_amount", "share_of_loan_amount_pct", "outstanding",
             "overdue_loans", "overdue_pct"]),
        "risk_distribution": (rows(res.risk, m_cols, p_cols,
                                   ["Risk_Category", "loans", "outstanding", "share_of_loans_pct",
                                    "share_of_outstanding_pct"])
                              if len(res.risk) else NOT_AVAILABLE),
        "monthly_trend_last_6": rows(res.monthly.tail(6), m_cols, p_cols,
                                     ["Month", "amount_due", "amount_paid", "outstanding",
                                      "collection_rate_pct"]) if len(res.monthly) else NOT_AVAILABLE,
        "definitions": {n: d for n, d in KPI_DEFINITIONS[:8]},
        "data_quality_flags": {a: int(b) for a, b in res.data_quality.items() if b},
        "notes": res.notes,
    }
    return ctx


# ------------------------------------------------------------------- anomalies
def detect_anomalies(res: AnalysisResult, data: dict[str, pd.DataFrame] | None = None) -> pd.DataFrame:
    """Simple rule-based flags. A flag is a prompt for review, NOT proof of fraud."""
    flags: list[dict[str, Any]] = []
    rep, ll = res.repayments, res.loan_level

    def add(rule, ids, id_col, detail):
        for i, d in zip(ids, detail):
            flags.append({"rule": rule, "record_type": id_col, "record_id": i, "detail": d})

    m = rep["Amount_Paid"] > rep["Amount_Due"] * 1.5
    add("R1 Payment far above amount due", rep.loc[m, "Repayment_ID"], "Repayment_ID",
        [f"Paid {money(p)} vs due {money(d)}" for p, d in zip(rep.loc[m, "Amount_Paid"], rep.loc[m, "Amount_Due"])])
    m = rep["Amount_Paid"] < 0
    add("R2 Negative payment amount", rep.loc[m, "Repayment_ID"], "Repayment_ID",
        [f"Amount_Paid = {v:,.0f}" for v in rep.loc[m, "Amount_Paid"]])
    if "Overdue_Days" in rep.columns:
        m = rep["Overdue_Days"] > cfg.ANOMALY_OVERDUE_DAYS
        add(f"R3 Overdue more than {cfg.ANOMALY_OVERDUE_DAYS} days", rep.loc[m, "Repayment_ID"],
            "Repayment_ID", [f"Overdue_Days = {v:,.0f}" for v in rep.loc[m, "Overdue_Days"]])
        m = (rep["Overdue_Days"] > 0) & (rep["Amount_Paid"] >= rep["Amount_Due"]) & rep["Payment_Date"].isna() \
            if "Payment_Date" in rep.columns else pd.Series(False, index=rep.index)
        add("R4 Marked overdue but fully paid with no payment date", rep.loc[m, "Repayment_ID"],
            "Repayment_ID", ["Overdue_Days > 0 yet Amount_Paid >= Amount_Due, no Payment_Date"] * int(m.sum()))
    if "Payment_Status" in rep.columns:
        s = rep["Payment_Status"].astype(str).str.lower()
        m = (s == "paid") & (rep["Amount_Paid"] < rep["Amount_Due"])
        add("R5 Status 'Paid' but paid less than due", rep.loc[m, "Repayment_ID"], "Repayment_ID",
            [f"Paid {money(p)} vs due {money(d)}" for p, d in zip(rep.loc[m, "Amount_Paid"], rep.loc[m, "Amount_Due"])])
    # loan amount outliers within loan type (IQR rule)
    for lt, grp in ll.groupby("Loan_Type"):
        if len(grp) < 8:
            continue
        q1, q3 = grp["Loan_Amount"].quantile([.25, .75])
        hi = q3 + cfg.ANOMALY_IQR_MULTIPLIER * (q3 - q1)
        m = grp["Loan_Amount"] > hi
        add(f"R6 Loan amount unusually high for {lt}", grp.loc[m, "Loan_ID"], "Loan_ID",
            [f"Loan_Amount {money(v)} vs typical upper bound {money(hi)}" for v in grp.loc[m, "Loan_Amount"]])
    if {"EMI_Amount", "Loan_Tenure_Months"} <= set(ll.columns):
        m = (ll["EMI_Amount"] * ll["Loan_Tenure_Months"] < ll["Loan_Amount"] * 0.98) & ll["EMI_Amount"].notna()
        add("R7 EMI x tenure is less than the loan amount", ll.loc[m, "Loan_ID"], "Loan_ID",
            ["Total EMIs do not cover the principal"] * int(m.sum()))
    m = ll["Loan_Status"].astype(str).str.lower().eq("closed") & (ll["outstanding"] > 0)
    add("R8 Loan marked Closed but amount outstanding", ll.loc[m, "Loan_ID"], "Loan_ID",
        [f"Outstanding {money(v)}" for v in ll.loc[m, "outstanding"]])
    return pd.DataFrame(flags, columns=["rule", "record_type", "record_id", "detail"])


def anomaly_summary(flags: pd.DataFrame, examples: int = 3) -> list[dict[str, Any]]:
    out = []
    for rule, grp in flags.groupby("rule"):
        out.append({"rule": rule, "flagged_records": int(len(grp)),
                    "examples": [f"{r.record_id}: {r.detail}" for r in grp.head(examples).itertuples()]})
    return out


# ------------------------------------------------------------------- what-if
def what_if_overdue_reduction(res: AnalysisResult, reduction_pct: float) -> dict[str, Any]:
    k = res.kpis
    if k["overdue_balance"] is None:
        raise ValueError(NOT_AVAILABLE)
    r = max(0.0, min(100.0, float(reduction_pct))) / 100
    recovered = k["overdue_balance"] * r
    new_out = k["outstanding_amount"] - recovered
    new_rec = k["repayments_received"] + recovered
    return {
        "scenario": f"Overdue balance reduced by {reduction_pct:g}% through recovery",
        "assumption": "The reduction is treated as cash actually collected on overdue records.",
        "overdue_balance_before": money(k["overdue_balance"]),
        "overdue_balance_after": money(k["overdue_balance"] - recovered),
        "amount_recovered": money(recovered),
        "outstanding_before": money(k["outstanding_amount"]),
        "outstanding_after": money(new_out),
        "repayments_received_before": money(k["repayments_received"]),
        "repayments_received_after": money(new_rec),
        "collection_rate_before": pct(k["collection_rate_pct"], 2),
        "collection_rate_after": pct(_div(new_rec, k["amount_due"]), 2),
        "not_estimated": "Overdue loan COUNT is not estimated: it depends on which loans are recovered.",
        "_raw": {"recovered": recovered, "outstanding_after": new_out},
    }


# --------------------------------------------------------- period comparison
COMPARE_KEYS = [
    ("total_customers", "Total customers", "int"), ("total_loans", "Total loans", "int"),
    ("total_loan_amount", "Total loan amount", "money"),
    ("repayments_received", "Repayments received", "money"),
    ("outstanding_amount", "Outstanding amount", "money"),
    ("collection_rate_pct", "Collection rate", "pct"),
    ("overdue_loan_count", "Overdue loans", "int"), ("overdue_loan_pct", "Overdue percentage", "pct"),
    ("overdue_balance", "Overdue balance", "money"),
]


def compare_results(a: AnalysisResult, b: AnalysisResult) -> dict[str, Any]:
    """a = earlier period, b = later period."""
    rows = []
    for key, label, kind in COMPARE_KEYS:
        va, vb = a.kpis.get(key), b.kpis.get(key)
        if va is None or vb is None:
            rows.append({"KPI": label, "Earlier": NOT_AVAILABLE, "Later": NOT_AVAILABLE,
                         "Change": NOT_AVAILABLE, "Change %": NOT_AVAILABLE})
            continue
        f = money if kind == "money" else (pct if kind == "pct" else (lambda x: f"{x:,.0f}"))
        ch = vb - va
        chf = (f"{ch:+.2f} pp" if kind == "pct" else
               (("+" if ch >= 0 else "-") + (money(abs(ch)) if kind == "money" else f"{abs(ch):,.0f}")))
        rows.append({"KPI": label, "Earlier": f(va), "Later": f(vb), "Change": chf,
                     "Change %": (f"{ch / va * 100:+.1f}%" if va and kind != "pct" else "n/a")})
    bc = a.branch[["Branch_Name", "outstanding"]].merge(
        b.branch[["Branch_Name", "outstanding"]], on="Branch_Name", suffixes=("_earlier", "_later"))
    bc["change"] = bc["outstanding_later"] - bc["outstanding_earlier"]
    bc = bc.sort_values("change", ascending=False)
    warnings = []
    if a.period == b.period:
        warnings.append("Both workbooks show the same reporting period; check you uploaded two different months.")
    if set(a.capabilities.items()) != set(b.capabilities.items()):
        warnings.append("The workbooks have different available columns; some KPIs may not be comparable.")
    return {"table": pd.DataFrame(rows), "branch_outstanding_change": bc, "warnings": warnings,
            "earlier_period": a.period, "later_period": b.period}
