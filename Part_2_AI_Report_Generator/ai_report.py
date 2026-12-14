"""
ai_report.py - prompt templates, model calls (Ollama) and output checks.

* Python (analysis.py) calculates; the model only explains.
* If Ollama / the model is unavailable the functions fall back to
  deterministic template text (offline_text.py) and label it as such.
* Every model answer is scanned for numbers that do not appear in the
  supplied figures, so invented values are flagged for the reviewer.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

import config as cfg
import offline_text
from analysis import AnalysisResult, build_ai_context

# ------------------------------------------------------------------ prompts
SYSTEM_PROMPT = (
    "You are assisting a management analyst at a bank. You explain figures that were already calculated "
    "by Python. You never calculate new totals, never invent figures or facts, and never claim that a "
    "customer will default or that fraud occurred. All data is synthetic training data."
)

RULES = """Rules:
- Use ONLY the figures supplied below. Quote figures exactly as written there (same digits, same format).
- Do not invent figures or facts. Do not recalculate the supplied metrics.
- Separate observed facts from possible explanations; introduce any explanation with "may" or "possible".
- Do not claim that a customer will default or that fraud occurred.
- If evidence is insufficient, say so plainly."""

PROMPT_EXEC_SUMMARY = """Write a concise monthly management summary covering:
1. Overall loan portfolio position
2. Repayment and outstanding position
3. Important branch or loan-category observations
4. Areas management may wish to investigate

Use these four headings (markdown '## '). Keep it under 300 words.

{rules}

Financial summary (calculated by Python):
{context}
"""

PROMPT_QA = """Answer the manager's question using only the supplied calculated summaries.
If information is missing, explain what is missing. Do not guess.
Reply in 2-4 sentences. Start with the direct answer, then add one sentence of context.

{rules}

Business summaries (calculated by Python):
{context}

Manager's question:
{question}
"""

PROMPT_OBSERVATION = """Explain the business relevance of ONE measured observation and suggest what
management could investigate. Reply in exactly this format:
**Why it may matter:** <one or two sentences, using 'may'>
**Suggested review action:** <one sentence starting with a verb>

{rules}
- Do not state a cause as proven.

Observation {obs_id}: {title}
Calculated observation: {observation}
Supporting figures: {evidence}
Portfolio context: {context}
"""

PROMPT_RECOMMENDATIONS = """Write 4 to 6 recommendations for management, as markdown bullets.
Each bullet must start with the observation id in square brackets, e.g. "- [OBS-2] ...", and must be an area
to REVIEW or INVESTIGATE that is directly supported by that observation. Do not recommend approving or
rejecting loans. Do not invent figures.

{rules}

Observations (calculated by Python):
{observations}
"""

PROMPT_ANOMALY = """A set of simple Python rules flagged the records below. For each rule, explain in one or two
sentences why the flagged pattern may need investigation (for example data-entry error, timing difference or a
genuine exception). A flag is NOT proof of fraud or misconduct - say so once at the start.

{rules}

Flag summary (calculated by Python):
{summary}
"""

PROMPT_SCENARIO = """Explain the hypothetical scenario below in plain business language (3-5 sentences):
what changes, by how much, and what it does NOT tell us. State clearly that it is an illustration, not a forecast.

{rules}

Scenario (calculated by Python):
{scenario}
"""

PROMPT_COMPARISON = """Explain the differences between two reporting periods using only the calculated comparison
below. Mention the largest changes first, note any warnings about comparability, and suggest what to check
(for example new loans issued, timing of repayments). Do not state causes as proven.

{rules}

Comparison (calculated by Python):
{comparison}
"""


# ------------------------------------------------------------------ client
class AIUnavailable(RuntimeError):
    pass


def _installed_models(client) -> list[str]:
    resp = client.list()
    items = resp["models"] if isinstance(resp, dict) else getattr(resp, "models", [])
    names = []
    for m in items:
        n = (m.get("model") or m.get("name")) if isinstance(m, dict) else (getattr(m, "model", None) or getattr(m, "name", None))
        if n:
            names.append(n)
    return names


class AIClient:
    """backend: 'auto' (Ollama if ready, else template), 'ollama', or 'template'."""

    def __init__(self, backend: str = "auto", model: str = cfg.DEFAULT_OLLAMA_MODEL,
                 host: str = cfg.DEFAULT_OLLAMA_HOST):
        self.backend, self.model, self.host = backend, model, host
        self.mode = "template"
        self.status = "Template mode: no AI model is used; text is assembled from calculated figures."
        self.installed: list[str] = []
        self._client = None
        if backend != "template":
            self._init_ollama()

    def _init_ollama(self) -> None:
        try:
            import ollama  # noqa: WPS433
            client = ollama.Client(host=self.host)
            self.installed = _installed_models(client)
        except Exception as exc:
            self.status = (f"Ollama is not reachable at {self.host} ({type(exc).__name__}). Install and start "
                           "Ollama, then run `ollama pull " + self.model + "`. Using template mode.")
            return
        wanted = self.model.strip()
        ok = any(n == wanted or n == f"{wanted}:latest" or n.startswith(wanted + ":") for n in self.installed)
        if not ok:
            self.status = (f"Ollama is running but model '{wanted}' is not installed (installed: "
                           f"{self.installed or 'none'}). Run `ollama pull {wanted}`. Using template mode.")
            return
        self._client, self.mode = client, "ollama"
        self.status = f"Connected to Ollama ({self.host}) using model '{wanted}'."

    @property
    def label(self) -> str:
        return (f"AI-generated (Ollama, model {self.model}) - requires human review"
                if self.mode == "ollama" else
                "Template text assembled from calculated figures (no AI model used) - requires human review")

    def generate(self, prompt: str, system: str = SYSTEM_PROMPT, max_tokens: int = cfg.AI_MAX_TOKENS) -> str:
        if self.mode != "ollama" or self._client is None:
            raise AIUnavailable(self.status)
        resp = self._client.chat(
            model=self.model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            options={"temperature": cfg.AI_TEMPERATURE, "seed": cfg.AI_SEED, "num_predict": max_tokens},
        )
        return str(resp["message"]["content"]).strip()


# --------------------------------------------------------- grounding check
_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
_SCALES = (1, 1e3, 1e5, 1e6, 1e7, 1e9)


def _numbers(text: str) -> list[float]:
    out = []
    for tok in _NUM.findall(text):
        try:
            out.append(float(tok.replace(",", "")))
        except ValueError:
            pass
    return out


def _supported(x: float, allowed: list[float]) -> bool:
    if x == int(x) and x <= 10:                       # list markers, "3 branches", etc.
        return True
    if 1900 <= x <= 2100 and x == int(x):             # years
        return True
    for a in allowed:
        for s in _SCALES:
            v = x * s
            if abs(v - a) <= 0.051 or (a and abs(v - a) / abs(a) <= 0.006):
                return True
    return False


def find_unsupported_numbers(text: str, supplied: Any) -> list[str]:
    """Numbers in `text` that cannot be traced to the supplied figures."""
    src = supplied if isinstance(supplied, str) else json.dumps(supplied, default=str, ensure_ascii=False)
    allowed = _numbers(src)
    bad, seen = [], set()
    for tok in _NUM.findall(text):
        val = float(tok.replace(",", ""))
        if not _supported(val, allowed) and tok not in seen:
            bad.append(tok)
            seen.add(tok)
    return bad


# ------------------------------------------------------------------ outputs
@dataclass
class AIOutput:
    text: str
    mode: str                      # "ollama" | "template"
    label: str
    unsupported_numbers: list[str] = field(default_factory=list)
    prompt: str = ""
    error: str | None = None


def _ctx_text(obj: Any) -> str:
    return json.dumps(obj, indent=1, default=str, ensure_ascii=False)


def _run(client: AIClient, prompt: str, fallback: str, supplied: Any, max_tokens: int = cfg.AI_MAX_TOKENS) -> AIOutput:
    if client.mode == "ollama":
        try:
            text = client.generate(prompt, max_tokens=max_tokens)
            if text:
                return AIOutput(text, "ollama", client.label, find_unsupported_numbers(text, supplied), prompt)
            err = "The model returned an empty answer."
        except Exception as exc:
            err = f"Model call failed ({type(exc).__name__}: {exc}). Template text was used instead."
        return AIOutput(fallback, "template", "Template text (model call failed) - requires human review",
                        [], prompt, err)
    return AIOutput(fallback, "template", client.label, [], prompt)


def generate_executive_summary(client: AIClient, res: AnalysisResult) -> AIOutput:
    ctx = build_ai_context(res)
    prompt = PROMPT_EXEC_SUMMARY.format(rules=RULES, context=_ctx_text(ctx))
    return _run(client, prompt, offline_text.executive_summary(res), ctx, 650)


def explain_observation(client: AIClient, res: AnalysisResult, obs: dict[str, Any]) -> AIOutput:
    ctx = build_ai_context(res)
    portfolio = {k: ctx["kpis"][k] for k in ("total_loans", "total_loan_amount", "outstanding_amount",
                                              "overdue_loan_count", "overdue_loan_percentage")}
    prompt = PROMPT_OBSERVATION.format(rules=RULES, obs_id=obs["id"], title=obs["title"],
                                       observation=obs["observation"], evidence=_ctx_text(obs["evidence"]),
                                       context=_ctx_text(portfolio))
    return _run(client, prompt, offline_text.explain_observation(obs), [obs, portfolio], 250)


def generate_recommendations(client: AIClient, observations: list[dict[str, Any]]) -> AIOutput:
    payload = [{"id": o["id"], "observation": o["observation"]} for o in observations]
    prompt = PROMPT_RECOMMENDATIONS.format(rules=RULES, observations=_ctx_text(payload))
    return _run(client, prompt, offline_text.recommendations(observations), payload, 500)


def answer_question(client: AIClient, qa_result) -> AIOutput:
    """Phrase the Python-calculated answer. Unsupported questions never reach the model."""
    if not qa_result.supported:
        return AIOutput(qa_result.facts, "template", "Cannot be determined from the workbook summaries")
    prompt = PROMPT_QA.format(rules=RULES, context=_ctx_text(qa_result.context), question=qa_result.question)
    return _run(client, prompt, qa_result.facts, qa_result.context, 300)


def explain_anomalies(client: AIClient, summary: list[dict[str, Any]]) -> AIOutput:
    prompt = PROMPT_ANOMALY.format(rules=RULES, summary=_ctx_text(summary))
    return _run(client, prompt, offline_text.anomalies(summary), summary, 600)


def explain_scenario(client: AIClient, scenario: dict[str, Any]) -> AIOutput:
    sc = {k: v for k, v in scenario.items() if not k.startswith("_")}
    prompt = PROMPT_SCENARIO.format(rules=RULES, scenario=_ctx_text(sc))
    return _run(client, prompt, offline_text.scenario(sc), sc, 300)


def explain_comparison(client: AIClient, comparison: dict[str, Any]) -> AIOutput:
    payload = {"earlier_period": comparison["earlier_period"], "later_period": comparison["later_period"],
               "kpi_changes": comparison["table"].to_dict("records"),
               "largest_branch_outstanding_increases": comparison["branch_outstanding_change"].head(3)
               .round(0).to_dict("records"), "warnings": comparison["warnings"]}
    prompt = PROMPT_COMPARISON.format(rules=RULES, comparison=_ctx_text(payload))
    return _run(client, prompt, offline_text.comparison(comparison), payload, 500)
