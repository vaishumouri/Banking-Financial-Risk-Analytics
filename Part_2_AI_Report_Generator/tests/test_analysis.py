import numpy as np
import pandas as pd
import pytest

import analysis as an
import config as cfg


def test_kpis_match_independent_brute_force(raw, res):
    loans, rep = raw["Loan_Applications"], raw["Repayment_History"]
    ok = loans[~loans.Loan_Status.str.lower().isin(["rejected"])]
    k = res.kpis
    assert k["total_customers"] == raw["Customer_Details"].Customer_ID.nunique()
    assert k["total_loans"] == ok.Loan_ID.nunique()
    assert k["total_loan_amount"] == pytest.approx(ok.Loan_Amount.sum())

    # plain-python loop for repayment-level numbers
    ids = set(ok.Loan_ID)
    received = outstanding = 0.0
    overdue_loans = set()
    for r in rep.itertuples():
        if r.Loan_ID not in ids:
            continue
        paid = max(r.Amount_Paid, 0)
        received += paid
        short = max(r.Amount_Due - paid, 0)
        outstanding += short
        if r.Overdue_Days > 0 and short > 0:
            overdue_loans.add(r.Loan_ID)
    assert k["repayments_received"] == pytest.approx(received)
    assert k["outstanding_amount"] == pytest.approx(outstanding)
    assert k["overdue_loan_count"] == len(overdue_loans)
    assert k["overdue_loan_pct"] == pytest.approx(len(overdue_loans) / len(ok) * 100)


def test_no_double_counting_of_loan_amount(res):
    # loan amount must not be multiplied by the number of repayment rows
    assert res.branch["loan_amount"].sum() == pytest.approx(res.kpis["total_loan_amount"])
    assert res.loan_type["loan_amount"].sum() == pytest.approx(res.kpis["total_loan_amount"])
    assert res.loan_level["Loan_ID"].is_unique


def test_group_tables_reconcile_to_totals(res):
    k = res.kpis
    for df in (res.branch, res.loan_type):
        assert df["outstanding"].sum() == pytest.approx(k["outstanding_amount"])
        assert df["overdue_loans"].sum() == k["overdue_loan_count"]
    assert res.risk["loans"].sum() == k["total_loans"]
    assert res.monthly["amount_paid"].sum() == pytest.approx(k["repayments_received"])


def test_rejected_loans_out_of_scope(res):
    assert res.data_quality["loans_out_of_scope"] == 56


def test_duplicates_and_blanks_are_handled(validated):
    d = {k: v.copy() for k, v in validated.data.items()}
    d["Loan_Applications"] = pd.concat([d["Loan_Applications"], d["Loan_Applications"].iloc[:3]])
    d["Repayment_History"].loc[:2, "Amount_Paid"] = np.nan
    out = an.analyse(d)
    assert out.data_quality["duplicate_loans"] == 3
    assert out.data_quality["repayments_missing_paid"] >= 3
    base = an.analyse(validated.data)
    assert out.kpis["total_loans"] == base.kpis["total_loans"]


def test_missing_overdue_columns_degrade_gracefully(validated):
    d = {k: v.copy() for k, v in validated.data.items()}
    d["Repayment_History"] = d["Repayment_History"].drop(columns=["Overdue_Days", "Payment_Status", "Risk_Category"])
    out = an.analyse(d)
    assert out.kpis["overdue_loan_count"] is None
    assert an.kpi_table(out).set_index("KPI").loc["Overdue loans", "Value"] == an.NOT_AVAILABLE
    assert out.risk.empty


def test_observations_at_least_five_with_evidence(res):
    obs = an.build_observations(res)
    assert len(obs) >= 5 and all(o["evidence"] and o["observation"] for o in obs)
    assert len({o["id"] for o in obs}) == len(obs)


def test_ai_context_has_no_customer_level_data(res):
    import json
    txt = json.dumps(an.build_ai_context(res), default=str)
    import re
    assert not re.search(r"\bC\d{4}\b|\bL\d{4}\b|\bR\d{6}\b", txt)   # no customer / loan / repayment ids


def test_anomaly_rules_find_planted_records(res):
    flags = an.detect_anomalies(res)
    rules = set(flags["rule"])
    assert any(r.startswith("R1") for r in rules) and any(r.startswith("R2") for r in rules)
    assert any(r.startswith("R6") for r in rules)


def test_what_if(res):
    sc = an.what_if_overdue_reduction(res, 10)
    k = res.kpis
    assert sc["_raw"]["recovered"] == pytest.approx(k["overdue_balance"] * 0.1)
    assert sc["_raw"]["outstanding_after"] == pytest.approx(k["outstanding_amount"] - k["overdue_balance"] * 0.1)
    assert an.what_if_overdue_reduction(res, 150)["_raw"]["recovered"] == pytest.approx(k["overdue_balance"])


def test_period_comparison():
    import validation
    from conftest import PREV, SAMPLE
    a = an.analyse(validation.validate_workbook(str(PREV)).data)
    b = an.analyse(validation.validate_workbook(str(SAMPLE)).data)
    cmp = an.compare_results(a, b)
    assert not cmp["warnings"]
    row = cmp["table"].set_index("KPI").loc["Outstanding amount"]
    assert row["Change"].startswith("+")
    same = an.compare_results(b, b)
    assert same["warnings"]
