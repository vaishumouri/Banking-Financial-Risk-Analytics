import io

import pytest
from docx import Document

import ai_report as ai
import analysis as an
import report_builder as rb


@pytest.fixture(scope="module")
def pack(res):
    c = ai.AIClient("template")
    obs = an.build_observations(res)
    return obs, {"exec_summary": ai.generate_executive_summary(c, res),
                 "recommendations": ai.generate_recommendations(c, obs),
                 "explanations": {o["id"]: ai.explain_observation(c, res, o) for o in obs}}


def test_docx_has_required_sections(res, pack):
    obs, ai_out = pack
    data = rb.build_docx(res, ai_out, obs, [{"id": obs[0]["id"], "verdict": "Supported", "comment": "ok"}], "x.xlsx")
    doc = Document(io.BytesIO(data))
    heads = [p.text for p in doc.paragraphs if p.style.name.startswith("Heading 1")]
    for h in ["Executive summary", "Portfolio overview", "Repayment performance", "Branch performance",
              "Risk observations", "Management insights", "Recommendations", "Methodology and limitations", "Human review"]:
        assert any(h in x for x in heads), h
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "synthetic training data" in text and "human reviewer must check" in text
    assert len(doc.tables) >= 6 and len(doc.inline_shapes) >= 3


def test_pdf_builds(res, pack):
    obs, ai_out = pack
    data = rb.build_pdf(res, ai_out, obs, [], "x.xlsx")
    assert data[:5] == b"%PDF-" and len(data) > 20_000


def test_report_contains_python_figures(res, pack):
    obs, ai_out = pack
    doc = Document(io.BytesIO(rb.build_docx(res, ai_out, obs)))
    cells = {c.text for t in doc.tables for r in t.rows for c in r.cells}
    assert an.money(res.kpis["total_loan_amount"]) in cells


def test_streamlit_app_end_to_end():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(__import__("pathlib").Path(__file__).resolve().parents[1] / "app.py"), default_timeout=180).run()
    assert not at.exception
    next(b for b in at.button if "SAMPLE" in b.label).click().run()
    assert not at.exception and any("Validation passed" in s.value for s in at.success)
    for screen in ["2. Financial Summary", "3. Ask AI", "4. Generate Report", "5. Scenario Analysis"]:
        at.sidebar.radio[0].set_value(screen).run()
        assert not at.exception, screen
    at.sidebar.radio[0].set_value("3. Ask AI").run()
    at.text_area[0].set_value("Which branch has the highest outstanding amount?").run()
    next(b for b in at.button if b.label == "Ask").click().run()
    assert not at.exception and any("Calculated answer" in s.value for s in at.success)
    at.text_area[0].set_value("What is the weather today?").run()
    next(b for b in at.button if b.label == "Ask").click().run()
    assert any("Cannot be determined" in w.value for w in at.warning)
    at.sidebar.radio[0].set_value("4. Generate Report").run()
    next(b for b in at.button if b.label.startswith("Generate AI")).click().run()
    assert not at.exception
    next(b for b in at.button if b.label == "Build Word and PDF report").click().run()
    assert not at.exception and at.session_state["report_docx"][:2] == b"PK"
