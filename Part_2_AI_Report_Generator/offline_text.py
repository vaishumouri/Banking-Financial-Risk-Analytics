"""
offline_text.py - deterministic "template mode" narrative.

Used when no AI model is available (no Ollama, model not pulled, or the call
failed). It writes only from Python-calculated figures, so the whole app and
report still work - and the output is clearly labelled as template text, not
AI-generated text.
"""
from __future__ import annotations

from typing import Any

from analysis import AnalysisResult, NOT_AVAILABLE, money, pct

RELEVANCE = {
    "Highest outstanding amount by branch":
        ("A concentration of unpaid balances in one branch may point to collection effort or portfolio mix "
         "worth a closer look; the figure alone does not show why.",
         "Review that branch's repayment follow-up process and compare its loan mix with other branches."),
    "Largest overdue balance by branch":
        ("A large overdue balance increases the amount management may need to chase; it may partly reflect "
         "the size of the branch's portfolio.",
         "Compare overdue balance with branch portfolio size and review the oldest overdue records."),
    "Highest overdue percentage by branch":
        ("A share of overdue loans well above the portfolio average may indicate weaker repayment follow-up "
         "or a riskier customer mix in that branch.",
         "Check follow-up procedures and loan-type mix at that branch before drawing conclusions."),
    "Loan category with the highest overdue percentage":
        ("A category with an above-average overdue percentage may warrant a look at its repayment trend.",
         "Examine repayment trends for this category and compare them with its portfolio size."),
    "Largest loan category by amount":
        ("A dominant category means portfolio results are sensitive to how that category performs.",
         "Track repayment performance of this category separately in monthly reviews."),
    "Overall collection rate":
        ("The collection rate summarises how much of the amount due has actually been received; the remaining "
         "gap is the outstanding amount.",
         "Break the outstanding amount down by branch and age to see where collection effort is needed."),
    "Exposure in the highest risk category":
        ("If a small share of loans carries a large share of outstanding amounts, attention may be best "
         "focused there. Categories are simplified project indicators, not credit grades.",
         "Review the loans in the highest category and the rules used to assign it."),
    "Latest month versus previous month":
        ("A movement between months may reflect timing (recent instalments not yet paid) as much as a real change.",
         "Check new loan issuance, instalment timing and the completeness of the latest month."),
    "Branch concentration of loan amount":
        ("A large share of lending in one branch concentrates exposure there.",
         "Review whether the concentration is intended and how that branch performs on overdue measures."),
}


def executive_summary(res: AnalysisResult) -> str:
    k = res.kpis
    lines = [
        f"## Overall loan portfolio position",
        f"For the period {res.period}, the portfolio contains {k['total_loans']:,} in-scope loans held by "
        f"{k['customers_with_loans']:,} customers (of {k['total_customers']:,} customers on record), with a total "
        f"loan amount of {money(k['total_loan_amount'])} (average {money(k['average_loan_amount'])} per loan).",
        "",
        "## Repayment and outstanding position",
        f"Repayments received are {money(k['repayments_received'])} against {money(k['amount_due'])} due, a "
        f"collection rate of {pct(k['collection_rate_pct'])}. The outstanding amount is {money(k['outstanding_amount'])}.",
    ]
    if k["overdue_loan_count"] is not None:
        lines.append(f"{k['overdue_loan_count']:,} loans ({pct(k['overdue_loan_pct'])}) are overdue, with an overdue "
                     f"balance of {money(k['overdue_balance'])}.")
    else:
        lines.append(f"Overdue measures: {NOT_AVAILABLE}.")
    lines += ["", "## Branch and loan-category observations"]
    b = res.branch.iloc[0]
    lines.append(f"{b.Branch_Name} has the highest outstanding amount ({money(b.outstanding)}). "
                 f"{res.loan_type.iloc[0].Loan_Type} is the largest loan category "
                 f"({pct(res.loan_type.iloc[0].share_of_loan_amount_pct)} of loan amount).")
    if res.capabilities.get("overdue"):
        e = res.loan_type[res.loan_type["loans"] >= 5].sort_values("overdue_pct", ascending=False)
        if len(e):
            lines.append(f"{e.iloc[0].Loan_Type} has the highest overdue percentage ({pct(e.iloc[0].overdue_pct)}).")
    lines += ["", "## Areas management may wish to investigate"]
    from analysis import build_observations
    for o in build_observations(res)[:4]:
        lines.append(f"- {o['title']}: {o['observation']}")
    lines += ["", "Note: these figures were calculated in Python; this text was assembled from templates "
              "(no AI model used). The figures alone do not establish causes."]
    return "\n".join(lines)


def explain_observation(obs: dict[str, Any]) -> str:
    why, action = RELEVANCE.get(obs["title"], (
        "This pattern may be relevant to portfolio monitoring; the figures alone do not establish a cause.",
        "Investigate the underlying records before drawing conclusions."))
    return f"**Why it may matter:** {why}\n**Suggested review action:** {action}"


def recommendations(observations: list[dict[str, Any]]) -> str:
    out = []
    for o in observations[:6]:
        _, action = RELEVANCE.get(o["title"], ("", "Investigate the underlying records."))
        out.append(f"- [{o['id']}] {action}")
    return "\n".join(out)


def anomalies(summary: list[dict[str, Any]]) -> str:
    if not summary:
        return "No records were flagged by the simple rules used."
    out = ["A flag is a prompt for human review, not proof of error, fraud or misconduct.", ""]
    for s in summary:
        out.append(f"- **{s['rule']}** - {s['flagged_records']} record(s). Possible reasons include data-entry "
                   "errors, timing differences or genuine exceptions; check the source records. "
                   f"Examples: {'; '.join(s['examples'])}")
    return "\n".join(out)


def scenario(sc: dict[str, Any]) -> str:
    return (f"Scenario: {sc['scenario']}. Under this hypothetical, {sc['amount_recovered']} would be recovered, "
            f"reducing the overdue balance from {sc['overdue_balance_before']} to {sc['overdue_balance_after']} and the "
            f"outstanding amount from {sc['outstanding_before']} to {sc['outstanding_after']}. The collection rate "
            f"would move from {sc['collection_rate_before']} to {sc['collection_rate_after']}. "
            f"{sc['not_estimated']} This is an illustration, not a forecast.")


def comparison(cmp: dict[str, Any]) -> str:
    t = cmp["table"]
    lines = [f"Comparison of {cmp['earlier_period']} (earlier) with {cmp['later_period']} (later):"]
    for r in t.itertuples():
        lines.append(f"- {r.KPI}: {r.Earlier} -> {r.Later} ({r.Change})")
    lines.append("Differences are calculated by Python; check the periods and definitions match before relying on them.")
    return "\n".join(lines)
