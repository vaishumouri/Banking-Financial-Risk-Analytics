# Responsible AI, privacy and quality rules - how each is met

| Rule | Implementation |
|------|----------------|
| Use only synthetic data; nothing real to external AI | Default model is local Ollama; disclaimer on every screen, report and prompt; no external API is called |
| Prefer aggregates over customer-level records | `build_ai_context()` sends only aggregates (test: no customer/loan/repayment IDs in context) |
| Python is the source of truth for numbers | All KPIs in `analysis.py`; the model never receives raw rows |
| Never let AI invent missing figures | Prompt rules + number-grounding check + "Not available in the supplied data" for missing columns |
| Label AI interpretations | Every narrative block carries a label: AI-generated (model name) or template text; recommendations are labelled as AI-generated suggestions |
| Human review before use | Reviewer table in the app and report; footer on every page: "Draft - human review required" |
| Risk categories are simplified indicators | Stated in the app, report cover, risk section and limitations |
| Unusual value = flag, not proof | Anomaly screen, prompt and report wording say so explicitly |
| No automated approve/reject decisions | Such questions are declined; no scoring or decision feature exists |
