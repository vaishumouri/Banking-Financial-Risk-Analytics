# Part 2 - AI-Powered Financial Analysis & Report Generator

A Streamlit application that extends the Part 1 Banking & Financial Risk Analytics project.
A manager uploads the **final Part 1 workbook**, sees Python-calculated KPIs, asks questions in plain
English, receives grounded AI explanations and downloads a Word/PDF management report.

> **Design rule:** Python calculates every number. The AI only explains calculated summaries, and every
> AI answer is scanned for numbers that cannot be traced to the supplied figures.

## 1. Quick start

```bash
cd Part_2_AI_Report_Generator
python -m venv .venv
# Windows:  .venv\Scripts\activate        macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Open the URL Streamlit prints (usually http://localhost:8501), then on screen **1. Upload Data** upload
`Banking_Risk_Analysis_Final.xlsx` from Part 1.

No Part 1 file at hand? Click **Use bundled SAMPLE workbook** (synthetic stand-in, regenerate with
`python generate_sample_workbook.py`). For the capstone submission use your real Part 1 workbook.

## 2. Enable the Generative AI model (Ollama, no API cost)

1. Install Ollama from https://ollama.com and start it.
2. Pull a model that fits your computer, e.g. `ollama pull llama3.2` (smaller: `llama3.2:1b`; larger: `llama3.1:8b`).
3. In the app sidebar set **AI mode** to *Auto* or *Ollama only* and enter the model name. Click **Re-check AI connection**.

If Ollama or the model is missing the app **does not crash**: it switches to **Template mode**, which writes
the narrative from calculated figures with no AI model. Every output is labelled with how it was produced
(AI-generated vs template text), so you can never mistake one for the other.

## 3. Adapting to your real workbook

Open `config.py` - it is the only file you should need to edit:

* `SHEET_*` / `SHEET_ALIASES` - sheet names;
* `REQUIRED_COLUMNS` / `OPTIONAL_COLUMNS` / `COLUMN_ALIASES` - column names (e.g. `{"Loan_Applications": {"Loan_Amt": "Loan_Amount"}}`);
* `EXCLUDED_LOAN_STATUSES`, `OVERDUE_DAYS_THRESHOLD`, `RISK_ORDER` - reuse your Part 1 definitions;
* `CURRENCY`, `DEFAULT_OLLAMA_MODEL`.

The original workbook is never renamed or changed; aliases are applied to an in-memory copy.
Missing *optional* columns (e.g. `Risk_Category`) are reported and the related outputs show
"Not available in the supplied data".

## 4. Files

| File | Responsibility |
|------|----------------|
| `app.py` | Streamlit interface (5 screens) and workflow |
| `validation.py` | Load workbook, check sheets/columns/blank/non-numeric values |
| `analysis.py` | KPI calculation, summaries, observations, anomalies, what-if, period comparison, AI context |
| `qa.py` | Routes a question to the right calculated summary; declines unsupported questions |
| `ai_report.py` | Prompt templates, Ollama calls, number-grounding check |
| `offline_text.py` | Template-mode narrative used when no model is available |
| `report_builder.py` | Word (python-docx) and PDF (ReportLab) report with charts |
| `config.py` | Workbook names, KPI scope, AI settings |
| `generate_sample_workbook.py` | Synthetic demo workbook generator |
| `make_evidence.py` | Regenerates submission evidence (Q&A transcript, insights, sample reports) |
| `tests/` | 46 automated tests |

## 5. The five screens

1. **Upload Data** - validation status, record counts, sheet previews, clear errors.
2. **Financial Summary** - KPIs, branch / loan-category / risk / monthly views, definitions, data-quality checks.
3. **Ask AI** - starter questions, free-text questions, calculated answer + AI explanation + supporting table.
4. **Generate Report** - generate, edit, record human review, download `.docx` and `.pdf`.
5. **Scenario Analysis** (optional) - what-if (reduce overdue balance by X%), anomaly flags with AI explanation, two-period comparison.

## 6. Testing

```bash
python -m pytest -q          # 46 tests, ~20 s
```

Covers validation failures, KPI reconciliation against an independent brute-force calculation, double-counting
guards, supported/unsupported questions, invented-number detection, Ollama success/failure/missing-model paths
(with a mocked Ollama), Word/PDF generation and an end-to-end run of the Streamlit app.
See `../Project_Documentation/Test_Plan_and_Results.md`.

## 7. Known limitations

* The live Ollama path was tested with a mocked client; run the app against your installed model and
  capture screenshots as final evidence. Small local models can still produce weak wording - the grounding
  check flags untraceable numbers but cannot judge interpretation quality.
* Q&A uses keyword routing over a fixed set of summaries. Anything else is declined by design.
* The grounding check accepts rounded restatements (e.g. "5.65 million") and ignores small integers (<= 10).
* The latest month is often incomplete (recent instalments unpaid), so month-on-month movement should be read with care.
* All data is synthetic; risk categories are simplified project indicators.
