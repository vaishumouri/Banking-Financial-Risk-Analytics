import sys
import types

import pytest

import ai_report as ai
import analysis as an
import qa


@pytest.mark.parametrize("question,intent", [
    ("Which branch has the highest outstanding amount?", "branch_highest_outstanding"),
    ("Which loan category has the largest total loan amount?", "loan_type_largest"),
    ("How many loans are overdue?", "overdue_count"),
    ("Which branch should management review first based on the available overdue figures?", "branch_review_first"),
    ("What changed most noticeably in the repayment summary?", "repayment_trend"),
    ("Which loan category has the highest overdue percentage?", "loan_type_overdue"),
    ("How is the portfolio spread across the risk categories?", "risk_distribution"),
])
def test_supported_questions(res, question, intent):
    r = qa.answer_question(question, res)
    assert r.supported and r.intent == intent and r.facts


def test_answers_match_python_numbers(res):
    r = qa.answer_question("How many loans are overdue?", res)
    assert f"{res.kpis['overdue_loan_count']:,}" in r.facts
    top = res.branch.iloc[0]
    assert top.Branch_Name in qa.answer_question("Which branch has the highest outstanding amount?", res).facts


@pytest.mark.parametrize("question", [
    "What is the weather in Mumbai today?",
    "Will Delhi Connaught default next year?",
    "Give me the phone number of customer C0001",
    "Was there fraud in Pune?",
    "Should we approve this loan?",
    "",
])
def test_unsupported_questions_are_declined(res, question):
    r = qa.answer_question(question, res)
    assert not r.supported


def test_unsupported_never_reaches_model(res):
    class Boom(ai.AIClient):
        mode = "ollama"
        def generate(self, *a, **k):
            raise AssertionError("model must not be called")
    c = Boom("template")
    out = ai.answer_question(c, qa.answer_question("What is the weather?", res))
    assert "Cannot be determined" in out.label


def test_grounding_check_flags_invented_numbers(res):
    ctx = an.build_ai_context(res)
    good = f"There are {res.kpis['total_loans']} loans and {an.pct(res.kpis['overdue_loan_pct'])} overdue."
    assert ai.find_unsupported_numbers(good, ctx) == []
    bad = "Total loans are 1,234,567 and the overdue rate is 77.7%."
    assert set(ai.find_unsupported_numbers(bad, ctx)) == {"1,234,567", "77.7"}


class FakeOllama:
    reply = "Overview: portfolio has 844 loans."
    fail = False

    class Client:
        def __init__(self, host=None):
            pass

        def list(self):
            return {"models": [{"model": "llama3.2:latest"}]}

        def chat(self, model, messages, options):
            if FakeOllama.fail:
                raise RuntimeError("connection reset")
            assert options["temperature"] <= 0.3 and "seed" in options
            assert messages[0]["role"] == "system" and "Do not invent" in messages[1]["content"]
            return {"message": {"content": FakeOllama.reply}}


@pytest.fixture()
def fake_ollama(monkeypatch):
    mod = types.SimpleNamespace(Client=FakeOllama.Client)
    monkeypatch.setitem(sys.modules, "ollama", mod)
    FakeOllama.fail = False
    return FakeOllama


def test_ollama_path_and_invented_number_is_flagged(res, fake_ollama):
    fake_ollama.reply = "The bank has 844 loans, and exactly 98,765,432 are at risk."
    c = ai.AIClient("auto", "llama3.2")
    assert c.mode == "ollama"
    out = ai.generate_executive_summary(c, res)
    assert out.mode == "ollama" and out.unsupported_numbers == ["98,765,432"]
    assert "Rules:" in out.prompt and "Financial summary" in out.prompt


def test_model_not_installed_falls_back(res, fake_ollama):
    c = ai.AIClient("auto", "mistral")
    assert c.mode == "template" and "ollama pull mistral" in c.status


def test_model_failure_falls_back_to_template(res, fake_ollama):
    c = ai.AIClient("auto", "llama3.2")
    fake_ollama.fail = True
    out = ai.generate_executive_summary(c, res)
    assert out.mode == "template" and out.error and "Overall loan portfolio position" in out.text


def test_template_mode_is_labelled_and_consistent(res):
    c = ai.AIClient("template")
    a, b = ai.generate_executive_summary(c, res), ai.generate_executive_summary(c, res)
    assert a.text == b.text and "no AI model" in a.label
    assert ai.find_unsupported_numbers(a.text, an.build_ai_context(res)) == []
