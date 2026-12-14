# Part 2 submission checklist (Q17 - Q25)

| Q | Required evidence | Where |
|---|-------------------|-------|
| Q17 | `app.py`, validation code, screenshots (valid upload + error) | `Part_2_AI_Report_Generator/app.py`, `validation.py`; **screenshots: capture per `screenshots/README.md`** |
| Q18 | `analysis.py`, KPI output table, calculation rules | `analysis.py`; `Project_Documentation/test_evidence/kpi_output.csv`, `KPI_Definitions.md` |
| Q19 | `ai_report.py`, prompts, sample AI output | `ai_report.py`, `Prompt_Design.md`, `test_evidence/executive_summary_sample.md` |
| Q20 | Five questions + one unsupported | `test_evidence/qa_transcript.md` (7 supported + 3 unsupported); screenshots from the app |
| Q21 | Five observations, AI explanations, human review | `test_evidence/insights_and_review.md` (9 observations) |
| Q22 | Generated `.docx` and PDF | `sample_reports/Sample_Management_Report.docx` / `.pdf` |
| Q23 (opt.) | Rules, examples, AI explanation | `analysis.detect_anomalies`; `test_evidence/anomaly_flags.csv`, `anomaly_explanation.md` |
| Q24 (opt.) | Scenario input, calculation, explanation | `test_evidence/what_if_10pct.md` |
| Q25 (opt.) | Comparison table and narrative | `test_evidence/period_comparison.md` |

Checklist from the brief:

- [x] Working Streamlit app with Excel upload
- [x] Workbook validation (sheets + columns)
- [x] KPI module + documented definitions
- [x] Generative-AI integration + prompt templates (Ollama, with labelled template fallback)
- [x] Q&A with >= 5 tested questions
- [x] >= 5 evidence-based insights + AI-assisted recommendations (9 generated)
- [x] Complete Word management report
- [x] PDF report
- [x] Test evidence and known limitations (screenshots still to be captured by you)
- [ ] Push to GitHub with Part 1 files added (see root `README.md`)
- [x] Optional: anomaly explanation, what-if analysis, period comparison

## Before you submit

1. Run the app on your **real** `Banking_Risk_Analysis_Final.xlsx`; adjust `config.py` if names/definitions differ.
2. Regenerate evidence: `python make_evidence.py path/to/Banking_Risk_Analysis_Final.xlsx` (with Ollama running).
3. Replace the pre-filled "human review" verdicts with your own judgement of each recommendation.
4. Capture the screenshots listed in `screenshots/README.md`.
5. Copy your Part 1 files into `Part_1_Data_Analytics/` and push the repository.
