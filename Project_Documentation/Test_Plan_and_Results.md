# Test plan and results

Automated: `python -m pytest -v` -> **46 passed** (full log in `test_evidence/pytest_results.txt`).

| Test case (brief, Phase 10) | Expected result | Automated test | Result |
|-----------------------------|-----------------|----------------|--------|
| Valid final workbook | Sheets load, previews appear | `test_valid_workbook`, `test_streamlit_app_end_to_end` | Pass |
| Workbook missing a sheet | Clear error | `test_missing_sheet` | Pass |
| Missing required column | Sheet and column named | `test_missing_column_names_sheet_and_column` | Pass |
| Empty sheet / blank values | Reported, no misleading calculations | `test_empty_sheet`, `test_blank_required_values...`, `test_entirely_blank...`, `test_duplicates_and_blanks_are_handled` | Pass |
| Wrong / corrupt file | Clear error | `test_wrong_file_type`, `test_corrupt_file` | Pass |
| Question outside available data | "Cannot be determined" | `test_unsupported_questions_are_declined`, `test_unsupported_never_reaches_model` | Pass |
| Same prompt, same context | Same facts | `test_template_mode_is_labelled_and_consistent` (deterministic); live model uses temperature 0.2 + fixed seed | Pass (template) |
| AI invents a number | Detected | `test_grounding_check_flags_invented_numbers`, `test_ollama_path_and_invented_number_is_flagged` | Pass |
| New workbook uploaded | KPIs recalculated, new report | `test_streamlit_app_end_to_end`, `test_period_comparison` | Pass |
| KPIs correct, no double counting | Equal to independent calculation | `test_kpis_match_independent_brute_force`, `test_no_double_counting...`, `test_group_tables_reconcile...` | Pass |
| Report structure | All required sections, tables, charts | `test_docx_has_required_sections`, `test_pdf_builds` | Pass |
| Model unavailable / failing | Falls back to labelled template text | `test_model_not_installed_falls_back`, `test_model_failure_falls_back_to_template` | Pass |

## Manual tests to perform and screenshot on your machine

1. Upload your real Part 1 workbook; confirm KPIs agree with your Power BI dashboard (sanity check of definitions).
2. Start Ollama, pull a model, click *Re-check AI connection*; ask the five starter questions and review wording.
3. Upload a copy with a column deleted - capture the validation error.
4. Generate and open the Word report; check charts and tables; complete the reviewer table.

## Known limitation of this evidence

The automated tests mock Ollama (no GPU/model in the build environment). The sample evidence in `test_evidence/` and
`sample_reports/` was therefore generated in **template mode** and says so. Re-run `python make_evidence.py` on a
machine with Ollama to regenerate the same files with real AI text.
