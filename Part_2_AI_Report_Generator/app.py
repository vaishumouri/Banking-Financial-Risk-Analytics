"""
app.py - Streamlit interface for the Banking & Financial Risk Analytics AI Report Generator.

Run:  streamlit run app.py
Screens: 1 Upload Data | 2 Financial Summary | 3 Ask AI | 4 Generate Report | 5 Scenario Analysis
"""
from __future__ import annotations

import copy
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

import ai_report as ai
import analysis as an
import config as cfg
import qa
import report_builder as rb
import validation as val

HERE = Path(__file__).parent
SAMPLE = HERE / "sample_data" / "Banking_Risk_Analysis_Final_SAMPLE.xlsx"
SAMPLE_PREV = HERE / "sample_data" / "Banking_Risk_Analysis_Final_SAMPLE_PrevMonth.xlsx"
SCREENS = ["1. Upload Data", "2. Financial Summary", "3. Ask AI", "4. Generate Report", "5. Scenario Analysis"]
VERDICTS = ["Pending review", "Supported", "Partly supported", "Not supported"]

st.set_page_config(page_title="Banking Risk AI Report Generator", page_icon="🏦", layout="wide")


# ----------------------------------------------------------------- state helpers
def ss(key, default=None):
    return st.session_state.get(key, default)


def reset_ai_outputs():
    for k in list(st.session_state):
        if k.startswith(("edit_", "ai_", "qa_history", "review_df", "report_")):
            del st.session_state[k]


def load_source(source, name: str):
    result = val.validate_workbook(source, name)
    st.session_state["validation"] = result
    reset_ai_outputs()
    if result.ok:
        res = an.analyse(result.data)
        st.session_state.update(result=res, observations=an.build_observations(res), source_name=name)
    else:
        for k in ("result", "observations", "source_name"):
            st.session_state.pop(k, None)


def get_client() -> ai.AIClient:
    key = (ss("backend_choice"), ss("model_name"), ss("host"), ss("recheck", 0))
    if ss("ai_client_key") != key:
        backend = {"Auto (Ollama if available)": "auto", "Ollama only": "ollama",
                   "Template mode (no AI model)": "template"}[ss("backend_choice", "Auto (Ollama if available)")]
        st.session_state["ai_client"] = ai.AIClient(backend, ss("model_name", cfg.DEFAULT_OLLAMA_MODEL),
                                                    ss("host", cfg.DEFAULT_OLLAMA_HOST))
        st.session_state["ai_client_key"] = key
    return st.session_state["ai_client"]


def show_ai(out: ai.AIOutput, show_text=True):
    st.caption(out.label)
    if show_text:
        st.markdown(out.text)
    if out.error:
        st.warning(out.error)
    if out.unsupported_numbers:
        st.warning("Reviewer check: these numbers in the AI text could not be traced to the calculated figures - "
                   "verify before use: " + ", ".join(out.unsupported_numbers))


def need_data() -> bool:
    if not ss("result"):
        st.info("Upload and validate a workbook on screen **1. Upload Data** first.")
        return False
    return True


# ---------------------------------------------------------------------- sidebar
with st.sidebar:
    st.title("🏦 Risk AI Report")
    screen = st.radio("Screen", SCREENS, label_visibility="collapsed")
    st.divider()
    st.subheader("AI settings")
    st.selectbox("AI mode", ["Auto (Ollama if available)", "Ollama only", "Template mode (no AI model)"], key="backend_choice")
    st.text_input("Ollama model", cfg.DEFAULT_OLLAMA_MODEL, key="model_name")
    st.text_input("Ollama host", cfg.DEFAULT_OLLAMA_HOST, key="host")
    if st.button("Re-check AI connection"):
        st.session_state["recheck"] = ss("recheck", 0) + 1
    client = get_client()
    (st.success if client.mode == "ollama" else st.warning)(client.status)
    st.divider()
    st.caption(cfg.DATA_DISCLAIMER)
    st.caption("Python calculates every figure. AI only explains. A human must review the report.")

st.title(cfg.APP_TITLE)

# ======================================================================= SCREEN 1
if screen == SCREENS[0]:
    st.header("1. Upload Data")
    st.write("Upload the **final Part 1 workbook** (`Banking_Risk_Analysis_Final.xlsx`). The file is read in "
             "memory and is never modified.")
    up = st.file_uploader("Excel workbook (.xlsx)", type=["xlsx"], key="uploader")
    c1, c2 = st.columns([1, 3])
    if c1.button("Use bundled SAMPLE workbook (synthetic demo)"):
        load_source(str(SAMPLE), SAMPLE.name)
    c2.caption("The sample is a stand-in so the app can be demonstrated without Part 1 files. "
               "For the capstone, upload your real Part 1 workbook.")
    if up is not None and ss("loaded_upload") != (up.name, up.size):
        st.session_state["loaded_upload"] = (up.name, up.size)
        load_source(up, up.name)

    v: val.ValidationResult | None = ss("validation")
    if v:
        st.subheader(f"File: {v.file_name}")
        if v.ok:
            st.success("Validation passed. All required sheets and columns were found.")
        else:
            st.error("Validation failed - analysis is stopped until the workbook is fixed.")
            for e in v.errors:
                st.error(e)
        if v.warnings:
            with st.expander(f"{len(v.warnings)} data warning(s)", expanded=not v.ok):
                for w in v.warnings:
                    st.warning(w)
        if v.sheet_summary:
            st.dataframe(pd.DataFrame(v.sheet_summary), hide_index=True)
        if v.ok:
            tabs = st.tabs(list(v.data))
            for tab, (name, df) in zip(tabs, v.data.items()):
                with tab:
                    st.caption(f"{len(df):,} records, {df.shape[1]} columns - showing first 10 rows")
                    st.dataframe(df.head(10), hide_index=True)

# ======================================================================= SCREEN 2
elif screen == SCREENS[1]:
    st.header("2. Financial Summary")
    if need_data():
        res: an.AnalysisResult = ss("result")
        k = res.kpis
        st.caption(f"Source: {ss('source_name')} | Reporting period (repayment due dates): {res.period}")
        a = st.columns(3)
        a[0].metric("Total customers", f"{k['total_customers']:,}")
        a[1].metric("Total loans (in scope)", f"{k['total_loans']:,}")
        a[2].metric("Total loan amount", an.money(k["total_loan_amount"]))
        b = st.columns(3)
        b[0].metric("Repayments received", an.money(k["repayments_received"]))
        b[1].metric("Outstanding amount", an.money(k["outstanding_amount"]))
        b[2].metric("Collection rate", an.pct(k["collection_rate_pct"]))
        c = st.columns(3)
        c[0].metric("Overdue loans", f"{k['overdue_loan_count']:,}" if k["overdue_loan_count"] is not None else "n/a")
        c[1].metric("Overdue percentage", an.pct(k["overdue_loan_pct"]))
        c[2].metric("Overdue balance", an.money(k["overdue_balance"]))

        t1, t2, t3, t4 = st.tabs(["Branches", "Loan categories", "Risk distribution", "Monthly trend"])
        with t1:
            st.dataframe(qa._fmt(res.branch[["Branch_Name"] + (["Region"] if "Region" in res.branch else []) +
                                            qa.BRANCH_COLS[1:]], **qa.BRANCH_FMT), hide_index=True)
            st.bar_chart(res.branch.set_index("Branch_Name")["outstanding"], horizontal=True)
        with t2:
            st.dataframe(qa._fmt(res.loan_type[qa.TYPE_COLS], **qa.TYPE_FMT), hide_index=True)
            st.bar_chart(res.loan_type.set_index("Loan_Type")["loan_amount"], horizontal=True)
        with t3:
            if len(res.risk):
                st.dataframe(qa._fmt(res.risk, money_cols=["loan_amount", "outstanding"],
                                     pct_cols=["share_of_loans_pct", "share_of_outstanding_pct"], int_cols=["loans"]),
                             hide_index=True)
                st.bar_chart(res.risk.set_index("Risk_Category")["outstanding"])
                st.caption("Simplified project indicators, not official credit-risk grades.")
            else:
                st.info(an.NOT_AVAILABLE)
        with t4:
            if len(res.monthly):
                st.line_chart(res.monthly.set_index("Month")["collection_rate_pct"])
                st.dataframe(qa._fmt(res.monthly, money_cols=["amount_due", "amount_paid", "outstanding", "overdue_balance"],
                                     pct_cols=["collection_rate_pct"], int_cols=["records"]), hide_index=True)
            else:
                st.info(an.NOT_AVAILABLE)
        with st.expander("KPI definitions and calculation rules"):
            for n, d in an.KPI_DEFINITIONS:
                st.markdown(f"**{n}** - {d}")
        with st.expander("Data-quality checks"):
            flagged = {a_: b_ for a_, b_ in res.data_quality.items() if b_}
            st.write(flagged or "No data-quality flags were raised.")
            st.dataframe(pd.DataFrame(res.data_quality.items(), columns=["Check", "Count"]), hide_index=True)

# ======================================================================= SCREEN 3
elif screen == SCREENS[2]:
    st.header("3. Ask AI")
    if need_data():
        res = ss("result")
        st.write("Ask a question about the workbook. Python finds the relevant calculated figures; the AI explains "
                 "them. Questions the workbook cannot answer are declined rather than guessed.")
        st.caption("Starter questions")
        cols = st.columns(2)
        for i, q in enumerate(qa.STARTER_QUESTIONS):
            cols[i % 2].button(q, key=f"starter_{i}", on_click=lambda q=q: st.session_state.update(question_text=q))
        question = st.text_area("Your question", key="question_text", height=80)
        if st.button("Ask", type="primary") and question.strip():
            with st.spinner("Calculating and asking the model..."):
                qr = qa.answer_question(question, res)
                out = ai.answer_question(client, qr)
            hist = ss("qa_history", [])
            hist.insert(0, {"qr": qr, "out": out})
            st.session_state["qa_history"] = hist
        for n, item in enumerate(ss("qa_history", [])):
            qr, out = item["qr"], item["out"]
            with st.container(border=True):
                st.markdown(f"**Q:** {qr.question}")
                if not qr.supported:
                    st.warning("Cannot be determined from the workbook. " + qr.facts)
                else:
                    st.success("**Calculated answer:** " + qr.facts)
                    if out.mode == "ollama":
                        st.markdown("**AI explanation**")
                        show_ai(out)
                    if qr.table is not None:
                        st.caption("Supporting figures")
                        st.dataframe(qr.table, hide_index=True, key=f"qa_tab_{n}")

# ======================================================================= SCREEN 4
elif screen == SCREENS[3]:
    st.header("4. Generate Report")
    if need_data():
        res = ss("result")
        obs = ss("observations")
        st.write("Generate the narrative, review and edit it, record your review, then download the report.")
        if st.button("Generate AI summary, insights and recommendations", type="primary"):
            bar = st.progress(0.0, text="Executive summary...")
            ex = ai.generate_executive_summary(client, res)
            expl = {}
            for i, o in enumerate(obs):
                bar.progress((i + 1) / (len(obs) + 2), text=f"Explaining {o['id']}...")
                expl[o["id"]] = ai.explain_observation(client, res, o)
            bar.progress(0.95, text="Recommendations...")
            rec = ai.generate_recommendations(client, obs)
            bar.empty()
            st.session_state.update(ai_exec=ex, ai_expl=expl, ai_rec=rec, edit_exec=ex.text, edit_rec=rec.text)
            for oid, e in expl.items():
                st.session_state[f"edit_expl_{oid}"] = e.text
            st.session_state["review_df"] = pd.DataFrame(
                {"id": [o["id"] for o in obs], "observation": [o["title"] for o in obs],
                 "verdict": "Pending review", "comment": ""})

        if not ss("ai_exec"):
            st.info("Click the button above to generate the report content.")
        else:
            ex, expl, rec = ss("ai_exec"), ss("ai_expl"), ss("ai_rec")
            t1, t2, t3, t4 = st.tabs(["Executive summary", "Insights", "Recommendations", "Human review"])
            with t1:
                show_ai(ex, show_text=False)
                st.text_area("Edit if needed (your edits go into the report)", key="edit_exec", height=380)
            with t2:
                st.caption("Observed facts are calculated by Python; explanations are AI-assisted.")
                for o in obs:
                    with st.expander(f"{o['id']}  {o['title']}", expanded=False):
                        st.markdown(f"**Observed:** {o['observation']}")
                        show_ai(expl[o["id"]], show_text=False)
                        st.text_area("Explanation", key=f"edit_expl_{o['id']}", height=120)
            with t3:
                show_ai(rec, show_text=False)
                st.text_area("Recommendations (AI-generated suggestions)", key="edit_rec", height=220)
            with t4:
                st.write("For each recommendation, record whether it is supported by its observation.")
                edited = st.data_editor(
                    ss("review_df"), hide_index=True, key="review_editor",
                    disabled=["id", "observation"],
                    column_config={"verdict": st.column_config.SelectboxColumn("Reviewer verdict", options=VERDICTS, required=True),
                                   "comment": st.column_config.TextColumn("Comment")})
                st.session_state["review_df"] = edited

            st.divider()
            if st.button("Build Word and PDF report"):
                ex2, rec2 = copy.copy(ex), copy.copy(rec)
                ex2.text, rec2.text = ss("edit_exec", ex.text), ss("edit_rec", rec.text)
                expl2 = {}
                for oid, e in expl.items():
                    e2 = copy.copy(e)
                    e2.text = ss(f"edit_expl_{oid}", e.text)
                    expl2[oid] = e2
                pack = {"exec_summary": ex2, "recommendations": rec2, "explanations": expl2}
                review = [{"id": r.id, "verdict": r.verdict, "comment": r.comment} for r in ss("review_df").itertuples()]
                with st.spinner("Building report..."):
                    st.session_state["report_docx"] = rb.build_docx(res, pack, obs, review, ss("source_name", ""))
                    st.session_state["report_pdf"] = rb.build_pdf(res, pack, obs, review, ss("source_name", ""))
            if ss("report_docx"):
                stamp = date.today().strftime("%Y%m%d")
                d1, d2 = st.columns(2)
                d1.download_button("Download Word report (.docx)", ss("report_docx"),
                                   file_name=f"Management_Report_{stamp}.docx",
                                   mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
                d2.download_button("Download PDF report", ss("report_pdf"), file_name=f"Management_Report_{stamp}.pdf",
                                   mime="application/pdf")
                st.success("Report ready. Remember: a human reviewer must check it before it is used as a management document.")

# ======================================================================= SCREEN 5
else:
    st.header("5. Scenario Analysis (optional features)")
    if need_data():
        res = ss("result")
        tw, ta, tc = st.tabs(["What-if scenario", "Anomaly flags", "Compare two periods"])

        with tw:
            if res.kpis["overdue_balance"] is None:
                st.info(an.NOT_AVAILABLE)
            else:
                pctv = st.slider("Reduction in overdue balance (%)", 0, 100, 10)
                sc = an.what_if_overdue_reduction(res, pctv)
                st.table(pd.DataFrame({
                    "Measure": ["Overdue balance", "Outstanding amount", "Repayments received", "Collection rate"],
                    "Before": [sc["overdue_balance_before"], sc["outstanding_before"], sc["repayments_received_before"],
                               sc["collection_rate_before"]],
                    "After": [sc["overdue_balance_after"], sc["outstanding_after"], sc["repayments_received_after"],
                              sc["collection_rate_after"]]}))
                st.caption(sc["assumption"] + " " + sc["not_estimated"])
                if st.button("Explain this scenario"):
                    st.session_state["ai_scenario"] = ai.explain_scenario(client, sc)
                if ss("ai_scenario"):
                    show_ai(ss("ai_scenario"))

        with ta:
            flags = an.detect_anomalies(res)
            st.caption("Simple rules only. A flag is a prompt for review, NOT proof of fraud, misconduct or default.")
            if flags.empty:
                st.success("No records flagged.")
            else:
                summ = flags.groupby("rule").size().reset_index(name="flagged records")
                st.dataframe(summ, hide_index=True)
                pick = st.selectbox("Show flagged records for rule", ["(all)"] + list(summ["rule"]))
                st.dataframe(flags if pick == "(all)" else flags[flags["rule"] == pick], hide_index=True)
                if st.button("Explain flags with AI"):
                    st.session_state["ai_anom"] = ai.explain_anomalies(client, an.anomaly_summary(flags))
                if ss("ai_anom"):
                    show_ai(ss("ai_anom"))

        with tc:
            st.write("The workbook loaded on screen 1 is treated as the **later** period. Add the **earlier** one here.")
            up2 = st.file_uploader("Earlier-period workbook (.xlsx)", type=["xlsx"], key="uploader2")
            use_prev = st.button("Use bundled sample 'previous month' workbook")
            src2 = None
            if use_prev:
                src2, name2 = str(SAMPLE_PREV), SAMPLE_PREV.name
            elif up2 is not None:
                src2, name2 = up2, up2.name
            if src2 is not None:
                v2 = val.validate_workbook(src2, name2)
                if not v2.ok:
                    for e in v2.errors:
                        st.error(e)
                else:
                    st.session_state["res2"] = an.analyse(v2.data)
                    st.session_state["cmp"] = an.compare_results(st.session_state["res2"], res)
                    st.session_state.pop("ai_cmp", None)
            if ss("cmp"):
                cmp = ss("cmp")
                for w in cmp["warnings"]:
                    st.warning(w)
                st.caption(f"Earlier: {cmp['earlier_period']}  |  Later: {cmp['later_period']}")
                st.dataframe(cmp["table"], hide_index=True)
                if st.button("Explain differences with AI"):
                    st.session_state["ai_cmp"] = ai.explain_comparison(client, cmp)
                if ss("ai_cmp"):
                    show_ai(ss("ai_cmp"))
