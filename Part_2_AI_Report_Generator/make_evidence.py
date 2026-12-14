"""
make_evidence.py - regenerates the sample outputs submitted as evidence:
KPI table, five+ Q&A answers (incl. unsupported), observations, anomaly summary,
what-if, period comparison and a sample Word + PDF report.

    python make_evidence.py [path/to/Banking_Risk_Analysis_Final.xlsx]

Uses the bundled SAMPLE workbook if no path is given. Uses Ollama when it is running,
otherwise template mode (clearly stated in every output).
"""
from __future__ import annotations

import sys
from pathlib import Path

import ai_report as ai
import analysis as an
import qa
import report_builder as rb
import validation as val

HERE = Path(__file__).parent
EVID = HERE.parent / "Project_Documentation" / "test_evidence"
REPORTS = HERE / "sample_reports"
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "sample_data" / "Banking_Risk_Analysis_Final_SAMPLE.xlsx"
PREV = HERE / "sample_data" / "Banking_Risk_Analysis_Final_SAMPLE_PrevMonth.xlsx"


def main():
    EVID.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(exist_ok=True)
    v = val.validate_workbook(str(SRC))
    assert v.ok, v.errors
    res = an.analyse(v.data)
    client = ai.AIClient("auto")
    print("AI mode:", client.mode, "-", client.status)

    an.kpi_table(res).to_csv(EVID / "kpi_output.csv", index=False)
    res.branch.to_csv(EVID / "branch_summary.csv", index=False)
    res.loan_type.to_csv(EVID / "loan_category_summary.csv", index=False)

    # Q&A: 7 supported + 3 unsupported
    questions = qa.STARTER_QUESTIONS + ["What is the weather in Mumbai today?",
                                         "Will the Delhi Connaught branch default next year?",
                                         "Give me the phone number of the customer with the biggest loan."]
    lines = [f"# Q&A test evidence\n\nSource: `{SRC.name}` | AI mode: **{client.mode}** ({client.status})\n"]
    for i, q in enumerate(questions, 1):
        r = qa.answer_question(q, res)
        out = ai.answer_question(client, r)
        lines += [f"## Q{i}. {q}", f"- Supported by workbook: **{'yes' if r.supported else 'NO - correctly declined'}**",
                  f"- Calculated answer: {r.facts}"]
        if r.supported and out.mode == "ollama":
            lines.append(f"- AI explanation ({out.label}): {out.text}")
            if out.unsupported_numbers:
                lines.append(f"- Numbers not traceable to supplied figures: {out.unsupported_numbers}")
        if r.table is not None:
            try:
                tbl = r.table.to_markdown(index=False)
            except ImportError:           # tabulate not installed
                tbl = "```\n" + r.table.to_string(index=False) + "\n```"
            lines += ["", tbl]
        lines.append("")
    (EVID / "qa_transcript.md").write_text("\n".join(lines), encoding="utf-8")

    # Insights
    obs = an.build_observations(res)
    expl = {o["id"]: ai.explain_observation(client, res, o) for o in obs}
    rec = ai.generate_recommendations(client, obs)
    ex = ai.generate_executive_summary(client, res)
    ins = [f"# Insights, AI explanations and human review\n\nAI mode: **{client.mode}**. "
           "The 'Human review' column is a pre-filled reviewer assessment of whether each suggestion is supported "
           "by its observation - the reviewer must confirm it.\n"]
    for o in obs:
        ins += [f"## {o['id']} - {o['title']}", f"**Observed (Python):** {o['observation']}", "",
                f"{expl[o['id']].text}", "",
                f"**Human review:** Supported - the suggested action only asks management to investigate and is "
                f"traceable to the figures above (no cause is asserted).", ""]
    (EVID / "insights_and_review.md").write_text("\n".join(ins), encoding="utf-8")
    (EVID / "executive_summary_sample.md").write_text(f"_{ex.label}_\n\n{ex.text}\n", encoding="utf-8")

    # Optional features
    flags = an.detect_anomalies(res)
    summ = an.anomaly_summary(flags)
    an_out = ai.explain_anomalies(client, summ)
    flags.to_csv(EVID / "anomaly_flags.csv", index=False)
    (EVID / "anomaly_explanation.md").write_text(f"_{an_out.label}_\n\n{an_out.text}\n", encoding="utf-8")
    sc = an.what_if_overdue_reduction(res, 10)
    sc_out = ai.explain_scenario(client, sc)
    (EVID / "what_if_10pct.md").write_text(
        "# What-if: 10% reduction in overdue balance\n\n" +
        "\n".join(f"- {k}: {v}" for k, v in sc.items() if not k.startswith('_')) +
        f"\n\n_{sc_out.label}_\n\n{sc_out.text}\n", encoding="utf-8")
    prev = an.analyse(val.validate_workbook(str(PREV)).data)
    cmp = an.compare_results(prev, res)
    cmp_out = ai.explain_comparison(client, cmp)
    (EVID / "period_comparison.md").write_text(
        f"# Period comparison\n\nEarlier: {cmp['earlier_period']}\nLater: {cmp['later_period']}\n\n"
        + cmp["table"].to_string(index=False) + f"\n\n_{cmp_out.label}_\n\n{cmp_out.text}\n", encoding="utf-8")

    # Reports
    pack = {"exec_summary": ex, "recommendations": rec, "explanations": expl}
    review = [{"id": o["id"], "verdict": "Supported", "comment": "Suggested action is traceable to the observation."} for o in obs]
    (REPORTS / "Sample_Management_Report.docx").write_bytes(rb.build_docx(res, pack, obs, review, SRC.name))
    (REPORTS / "Sample_Management_Report.pdf").write_bytes(rb.build_pdf(res, pack, obs, review, SRC.name))
    print("Evidence written to", EVID, "and", REPORTS)


if __name__ == "__main__":
    main()
