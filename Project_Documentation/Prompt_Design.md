# Prompt design (`ai_report.py`)

## Principles applied

| Principle (from the brief) | How it is implemented |
|----------------------------|-----------------------|
| Define role and audience | `SYSTEM_PROMPT`: assistant for a bank management analyst; synthetic data |
| Provide period and context | The context JSON starts with `reporting_period`, KPI definitions and notes |
| Supply only calculated summaries | `build_ai_context()` sends aggregates only - **no customer, loan or repayment IDs** (tested) |
| Never invent figures | `RULES` block in every prompt; plus automatic check `find_unsupported_numbers()` |
| Separate facts from explanations | Observations are Python text; the model only adds "Why it may matter" / "Suggested review action" |
| Consistent structure | Fixed headings / output formats per prompt |
| Say when data is insufficient | Rules + unsupported questions never reach the model |
| Consistency across runs | `temperature=0.2`, fixed `seed=42` |

## Prompts

| Template | Used for | Output format |
|----------|----------|---------------|
| `PROMPT_EXEC_SUMMARY` | Executive summary | Four `##` headings, < 300 words |
| `PROMPT_QA` | Manager question | 2-4 sentences, direct answer first |
| `PROMPT_OBSERVATION` | One measured observation | `**Why it may matter:**` / `**Suggested review action:**` |
| `PROMPT_RECOMMENDATIONS` | Recommendations | 4-6 bullets, each tagged `[OBS-n]` |
| `PROMPT_ANOMALY` | Rule flags | Per-rule explanation; "a flag is not proof" |
| `PROMPT_SCENARIO` | What-if | 3-5 sentences, "illustration, not a forecast" |
| `PROMPT_COMPARISON` | Two periods | Largest changes first + comparability warnings |

Shared `RULES` text:

```
- Use ONLY the figures supplied below. Quote figures exactly as written there.
- Do not invent figures or facts. Do not recalculate the supplied metrics.
- Separate observed facts from possible explanations; introduce any explanation with "may" or "possible".
- Do not claim that a customer will default or that fraud occurred.
- If evidence is insufficient, say so plainly.
```

## Output checks

1. **Number grounding** - every number in the answer must appear in the supplied context (rounded restatements such as
   "5.65 million" are accepted; list markers <= 10 and years are ignored). Untraceable numbers are shown to the reviewer
   in the app and in the Word/PDF report.
2. **Fallback** - if the model is unreachable, not installed, errors, or returns nothing, template text is used and labelled.
3. **Human review** - the report includes a reviewer table (Supported / Partly supported / Not supported + comment).

## Q&A flow

`question -> qa.answer_question()` (Python picks the calculated summary and writes the calculated answer)
`-> ai_report.answer_question()` (model rephrases / adds context from that summary only)
`-> display: calculated answer + AI explanation + supporting table`.
Predictions, fraud, loan decisions, personal/customer details and anything outside the summaries are declined with a reason.
