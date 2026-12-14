"""
qa.py - question routing for the "Ask AI" screen.

Python decides WHICH calculated summary answers a question and writes the
calculated facts. The language model (ai_report.py) then phrases / explains
those facts. Questions the workbook cannot answer are detected here and are
never sent to the model as if they were answerable.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable

import pandas as pd

import config as cfg
from analysis import AnalysisResult, NOT_AVAILABLE, money, pct

STARTER_QUESTIONS = [
    "Which branch has the highest outstanding amount?",
    "Which loan category has the largest total loan amount?",
    "How many loans are overdue?",
    "Which branch should management review first based on the available overdue figures?",
    "What changed most noticeably in the repayment summary?",
    "Which loan category has the highest overdue percentage?",
    "How is the portfolio spread across the risk categories?",
]

SUPERLATIVE = ("highest", "most", "largest", "top", "biggest", "maximum", "greatest", "worst", "max")


@dataclass
class QAResult:
    question: str
    supported: bool
    intent: str
    facts: str                       # calculated answer (always shown)
    table: pd.DataFrame | None = None
    context: dict[str, Any] = field(default_factory=dict)


def _has(q: str, *words: str) -> bool:
    return any(w in q for w in words)


def _fmt(df: pd.DataFrame, money_cols=(), pct_cols=(), int_cols=(), rename=None) -> pd.DataFrame:
    out = df.copy()
    for c in money_cols:
        if c in out:
            out[c] = out[c].map(money)
    for c in pct_cols:
        if c in out:
            out[c] = out[c].map(pct)
    for c in int_cols:
        if c in out:
            out[c] = out[c].map(lambda v: f"{int(v):,}")
    return out.rename(columns=rename or {})


BRANCH_COLS = ["Branch_Name", "loans", "loan_amount", "outstanding", "overdue_loans",
               "overdue_balance", "overdue_pct"]
BRANCH_FMT = dict(money_cols=["loan_amount", "outstanding", "overdue_balance"],
                  pct_cols=["overdue_pct"], int_cols=["loans", "overdue_loans"],
                  rename={"Branch_Name": "Branch", "loans": "Loans", "loan_amount": "Loan amount",
                          "outstanding": "Outstanding", "overdue_loans": "Overdue loans",
                          "overdue_balance": "Overdue balance", "overdue_pct": "Overdue %"})
TYPE_COLS = ["Loan_Type", "loans", "loan_amount", "outstanding", "overdue_loans", "overdue_pct"]
TYPE_FMT = dict(money_cols=["loan_amount", "outstanding"], pct_cols=["overdue_pct"],
                int_cols=["loans", "overdue_loans"],
                rename={"Loan_Type": "Loan category", "loans": "Loans", "loan_amount": "Loan amount",
                        "outstanding": "Outstanding", "overdue_loans": "Overdue loans",
                        "overdue_pct": "Overdue %"})


def _res(q, intent, facts, table=None, **ctx) -> QAResult:
    return QAResult(q, True, intent, facts, table, {"calculated_answer": facts, **ctx})


# ------------------------------------------------------------------ handlers
def _branch_detail(q: str, r: AnalysisResult, name: str) -> QAResult:
    row = r.branch[r.branch["Branch_Name"] == name].iloc[0]
    facts = (f"{name}: {int(row.loans):,} loans worth {money(row.loan_amount)}; repayments received "
             f"{money(row.repayments_received)}; outstanding {money(row.outstanding)}; "
             f"{int(row.overdue_loans):,} overdue loans ({pct(row.overdue_pct)}) with an overdue "
             f"balance of {money(row.overdue_balance)}.")
    return _res(q, "branch_detail", facts, _fmt(r.branch[r.branch.Branch_Name == name][BRANCH_COLS], **BRANCH_FMT))


def _branch_highest_outstanding(q, r):
    t = r.branch.iloc[0]
    tot = r.kpis["outstanding_amount"]
    facts = (f"{t.Branch_Name} has the highest outstanding amount: {money(t.outstanding)}, which is "
             f"{pct(t.outstanding / tot * 100 if tot else 0)} of the portfolio outstanding of {money(tot)}.")
    return _res(q, "branch_highest_outstanding", facts, _fmt(r.branch.head(5)[BRANCH_COLS], **BRANCH_FMT),
                top_branches=r.branch.head(5)[BRANCH_COLS].to_dict("records"))


def _branch_review_first(q, r):
    if not r.capabilities.get("overdue"):
        return QAResult(q, False, "unsupported", f"{NOT_AVAILABLE}: overdue figures are missing.")
    b = r.branch[r.branch["loans"] > 0].sort_values("overdue_balance", ascending=False)
    top = b.iloc[0]
    elig = b[b["loans"] >= cfg.MIN_LOANS_FOR_RATE_COMPARISON].sort_values("overdue_pct", ascending=False)
    facts = (f"Based only on overdue figures, {top.Branch_Name} ranks first by overdue balance "
             f"({money(top.overdue_balance)} across {int(top.overdue_loans)} overdue loans).")
    if len(elig) and elig.iloc[0].Branch_Name != top.Branch_Name:
        e = elig.iloc[0]
        facts += (f" {e.Branch_Name} has the highest overdue percentage ({pct(e.overdue_pct)}). "
                  "The two measures point to different branches, so management may wish to look at both.")
    elif len(elig):
        facts += f" It also has the highest overdue percentage ({pct(top.overdue_pct)})."
    facts += " This ranking uses overdue figures only and does not establish a cause."
    return _res(q, "branch_review_first", facts, _fmt(b.head(5)[BRANCH_COLS], **BRANCH_FMT),
                top_branches_by_overdue_balance=b.head(5)[BRANCH_COLS].to_dict("records"))


def _branch_highest_overdue(q, r):
    return _branch_review_first(q, r)


def _branch_summary(q, r):
    facts = (f"There are {len(r.branch)} branches. Ranked by outstanding amount, {r.branch.iloc[0].Branch_Name} "
             f"is first ({money(r.branch.iloc[0].outstanding)}) and {r.branch.iloc[-1].Branch_Name} is last "
             f"({money(r.branch.iloc[-1].outstanding)}).")
    return _res(q, "branch_summary", facts, _fmt(r.branch[BRANCH_COLS], **BRANCH_FMT),
                branches=r.branch[BRANCH_COLS].to_dict("records"))


def _type_largest(q, r):
    t = r.loan_type.iloc[0]
    facts = (f"{t.Loan_Type} has the largest total loan amount: {money(t.loan_amount)} "
             f"({pct(t.share_of_loan_amount_pct)} of the portfolio) across {int(t.loans):,} loans.")
    return _res(q, "loan_type_largest", facts, _fmt(r.loan_type[TYPE_COLS], **TYPE_FMT),
                loan_categories=r.loan_type[TYPE_COLS].to_dict("records"))


def _type_overdue(q, r):
    if not r.capabilities.get("overdue"):
        return QAResult(q, False, "unsupported", f"{NOT_AVAILABLE}: overdue figures are missing.")
    e = r.loan_type[r.loan_type["loans"] >= cfg.MIN_LOANS_FOR_RATE_COMPARISON].sort_values(
        "overdue_pct", ascending=False)
    t = e.iloc[0]
    facts = (f"{t.Loan_Type} has the highest overdue percentage at {pct(t.overdue_pct)} "
             f"({int(t.overdue_loans):,} of {int(t.loans):,} loans), compared with "
             f"{pct(r.kpis['overdue_loan_pct'])} for the whole portfolio.")
    return _res(q, "loan_type_overdue", facts, _fmt(e[TYPE_COLS], **TYPE_FMT),
                loan_categories=e[TYPE_COLS].to_dict("records"))


def _type_summary(q, r):
    t = r.loan_type
    facts = f"There are {len(t)} loan categories; {t.iloc[0].Loan_Type} is the largest by amount ({money(t.iloc[0].loan_amount)})."
    return _res(q, "loan_type_summary", facts, _fmt(t[TYPE_COLS], **TYPE_FMT),
                loan_categories=t[TYPE_COLS].to_dict("records"))


def _need_overdue(fn):
    def wrapper(q, r):
        if not r.capabilities.get("overdue"):
            return QAResult(q, False, "unsupported",
                            f"{NOT_AVAILABLE}: the workbook has no Overdue_Days / Payment_Status column.")
        return fn(q, r)
    return wrapper


@_need_overdue
def _overdue_count(q, r):
    k = r.kpis
    facts = (f"{k['overdue_loan_count']:,} loans are overdue, which is {pct(k['overdue_loan_pct'])} of "
             f"{k['total_loans']:,} in-scope loans. A loan is overdue when at least one repayment record "
             f"has Overdue_Days > {cfg.OVERDUE_DAYS_THRESHOLD} and is not fully paid.")
    return _res(q, "overdue_count", facts, None, overdue_loans=k["overdue_loan_count"],
                overdue_percentage=pct(k["overdue_loan_pct"]), overdue_balance=money(k["overdue_balance"]))


@_need_overdue
def _overdue_balance(q, r):
    k = r.kpis
    facts = (f"The overdue balance is {money(k['overdue_balance'])}, which is "
             f"{pct(k['overdue_balance_share_of_outstanding_pct'])} of the {money(k['outstanding_amount'])} outstanding.")
    return _res(q, "overdue_balance", facts)


def _outstanding(q, r):
    k = r.kpis
    facts = (f"The outstanding amount is {money(k['outstanding_amount'])}, against {money(k['amount_due'])} "
             f"due and {money(k['repayments_received'])} received (collection rate {pct(k['collection_rate_pct'])}).")
    return _res(q, "outstanding", facts)


def _repayments(q, r):
    k = r.kpis
    facts = (f"Repayments received total {money(k['repayments_received'])} against {money(k['amount_due'])} due "
             f"(collection rate {pct(k['collection_rate_pct'])}).")
    return _res(q, "repayments", facts)


def _trend(q, r):
    m = r.monthly
    if len(m) < 2:
        return QAResult(q, False, "unsupported", f"{NOT_AVAILABLE}: at least two months of dated repayments are needed.")
    a, b = m.iloc[-2], m.iloc[-1]
    metrics = {"amount due": ("amount_due", money), "amount paid": ("amount_paid", money),
               "outstanding amount": ("outstanding", money), "collection rate": ("collection_rate_pct", pct)}
    changes = []
    for label, (col, f) in metrics.items():
        base = a[col]
        rel = (b[col] - base) / base * 100 if base else 0
        changes.append((abs(rel), label, col, f, rel))
    changes.sort(reverse=True)
    _, label, col, f, rel = changes[0]
    facts = (f"Comparing {b.Month} with {a.Month} (by due month), the largest relative movement is in "
             f"{label}: {f(a[col])} to {f(b[col])} ({rel:+.1f}%). Collection rate moved from "
             f"{pct(a.collection_rate_pct)} to {pct(b.collection_rate_pct)}. The latest month may be incomplete "
             "(recent instalments may not yet be paid), so read its movement with care.")
    tab = m.tail(6)[["Month", "amount_due", "amount_paid", "outstanding", "collection_rate_pct"]]
    return _res(q, "repayment_trend", facts,
                _fmt(tab, money_cols=["amount_due", "amount_paid", "outstanding"], pct_cols=["collection_rate_pct"],
                     rename={"amount_due": "Amount due", "amount_paid": "Amount paid",
                             "outstanding": "Outstanding", "collection_rate_pct": "Collection rate"}),
                months=tab.assign(**{c: tab[c].map(money) for c in ["amount_due", "amount_paid", "outstanding"]},
                                  collection_rate_pct=tab["collection_rate_pct"].map(pct)).to_dict("records"))


def _risk(q, r):
    if not len(r.risk):
        return QAResult(q, False, "unsupported", f"{NOT_AVAILABLE}: the workbook has no Risk_Category column.")
    parts = [f"{x.Risk_Category}: {int(x.loans):,} loans ({pct(x.share_of_loans_pct)}), "
             f"{pct(x.share_of_outstanding_pct)} of outstanding" for x in r.risk.itertuples()]
    facts = "Loans by highest risk category - " + "; ".join(parts) + ". Categories are simplified project indicators."
    tab = _fmt(r.risk, money_cols=["loan_amount", "outstanding"],
               pct_cols=["share_of_loans_pct", "share_of_outstanding_pct"], int_cols=["loans"],
               rename={"loans": "Loans", "loan_amount": "Loan amount", "outstanding": "Outstanding",
                       "share_of_loans_pct": "% of loans", "share_of_outstanding_pct": "% of outstanding"})
    return _res(q, "risk_distribution", facts, tab, risk=tab.to_dict("records"))


def _customers(q, r):
    k = r.kpis
    return _res(q, "customers", f"There are {k['total_customers']:,} distinct customers, of whom "
                f"{k['customers_with_loans']:,} hold at least one in-scope loan.")


def _loans_count(q, r):
    k = r.kpis
    st = ", ".join(f"{a}: {b:,}" for a, b in k["loan_status_counts"].items())
    return _res(q, "loans_count", f"There are {k['total_loans']:,} in-scope loans ({st}), with a total loan "
                f"amount of {money(k['total_loan_amount'])}.")


def _loan_amount(q, r):
    k = r.kpis
    return _res(q, "loan_amount", f"The total loan amount is {money(k['total_loan_amount'])} across "
                f"{k['total_loans']:,} loans (average {money(k['average_loan_amount'])}).")


def _data_quality(q, r):
    flagged = {a: b for a, b in r.data_quality.items() if b}
    facts = ("Data-quality flags: " + "; ".join(f"{a.replace('_', ' ')} = {b}" for a, b in flagged.items())
             if flagged else "No data-quality flags were raised by the checks.")
    return _res(q, "data_quality", facts)


def _summary(q, r):
    k = r.kpis
    facts = (f"Portfolio: {k['total_loans']:,} loans worth {money(k['total_loan_amount'])}; repayments received "
             f"{money(k['repayments_received'])}; outstanding {money(k['outstanding_amount'])}; "
             f"{k['overdue_loan_count'] if k['overdue_loan_count'] is not None else NOT_AVAILABLE} overdue loans "
             f"({pct(k['overdue_loan_pct'])}).")
    return _res(q, "summary", facts)


UNSUPPORTED_REASON = {
    "prediction": "The workbook contains historical records only; it cannot predict future defaults or trends.",
    "customer": "Customer-level / personal details are intentionally not used in AI answers; the app works from aggregated summaries.",
    "fraud": "The workbook cannot establish fraud or misconduct; flagged values are only prompts for human review.",
    "decision": "This tool must not approve or reject loans; those decisions need human credit assessment.",
}


def answer_question(question: str, res: AnalysisResult) -> QAResult:
    q = re.sub(r"\s+", " ", question.lower().strip())
    if not q:
        return QAResult(question, False, "empty", "Please type a question.")

    if _has(q, "predict", "forecast", "will default", "going to default", "next month", "next year", "likely to default"):
        return QAResult(question, False, "unsupported", UNSUPPORTED_REASON["prediction"])
    if _has(q, "fraud", "misconduct", "criminal"):
        return QAResult(question, False, "unsupported", UNSUPPORTED_REASON["fraud"])
    if _has(q, "approve", "reject this", "should we lend", "grant a loan"):
        return QAResult(question, False, "unsupported", UNSUPPORTED_REASON["decision"])
    if _has(q, "customer name", "which customer", "phone", "address of", "account number", "salary of", "who is"):
        return QAResult(question, False, "unsupported", UNSUPPORTED_REASON["customer"])

    for name in res.branch["Branch_Name"].astype(str):
        if name.lower() in q:
            return _branch_detail(question, res, name)

    sup = _has(q, *SUPERLATIVE)
    branch = _has(q, "branch")
    category = _has(q, "loan category", "loan type", "categor", "product", "loan types")

    rules: list[tuple[bool, Callable]] = [
        (branch and _has(q, "review", "investigate", "attention", "priorit", "first", "concern"), _branch_review_first),
        (branch and _has(q, "outstanding", "unpaid", "pending", "arrears"), _branch_highest_outstanding),
        (branch and _has(q, "overdue", "late"), _branch_highest_overdue),
        (branch and _has(q, "performance", "compare", "list", "all", "summary", "breakdown"), _branch_summary),
        (_has(q, "risk"), _risk),
        (category and _has(q, "overdue", "late") , _need_overdue(_type_overdue)),
        (category and (sup or _has(q, "amount", "total", "value", "size")), _type_largest),
        (category, _type_summary),
        (_has(q, "change", "trend", "noticeabl", "month", "movement", "compared", "versus") and
         _has(q, "repayment", "outstanding", "collection", "paid", "payment"), _trend),
        (_has(q, "overdue", "delinquen", "late") and _has(q, "how many", "number", "count"), _overdue_count),
        (_has(q, "overdue", "delinquen", "late") and _has(q, "balance", "amount", "value"), _overdue_balance),
        (_has(q, "overdue", "delinquen", "late"), _overdue_count),
        (_has(q, "outstanding", "unpaid", "arrears"), _outstanding),
        (_has(q, "repayment", "received", "collected", "collection", "paid"), _repayments),
        (_has(q, "customer") and _has(q, "how many", "number", "total", "count"), _customers),
        (_has(q, "loan amount", "portfolio value", "disbursed", "portfolio size"), _loan_amount),
        (_has(q, "loan") and _has(q, "how many", "number", "count", "total loans"), _loans_count),
        (_has(q, "data quality", "missing", "duplicate", "blank"), _data_quality),
        (_has(q, "summary", "overview", "snapshot", "position"), _summary),
    ]
    for cond, fn in rules:
        if cond:
            return fn(question, res)

    return QAResult(
        question, False, "unsupported",
        "The workbook summaries do not contain enough information to answer this. I can answer questions about "
        "totals, branches, loan categories, overdue loans, outstanding amounts, repayments, risk categories and "
        "monthly repayment movement.")
