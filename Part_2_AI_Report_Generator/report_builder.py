"""
report_builder.py - management report as Word (.docx, python-docx) and PDF (ReportLab).

Both formats are produced from the same content, so they always agree.
AI/template narrative is always labelled; a methodology & limitations section and a
human-review section are always included.
"""
from __future__ import annotations

import io
import re
from datetime import datetime
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from docx import Document  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Pt, RGBColor  # noqa: E402

import config as cfg  # noqa: E402
from analysis import KPI_DEFINITIONS, NOT_AVAILABLE, AnalysisResult, kpi_table, money, pct  # noqa: E402

NAVY, TEAL, GREY = "1F3A5F", "2A7F8E", "F2F5F8"
HUMAN_REVIEW_STATEMENT = (
    "This report was prepared with software assistance. All figures were calculated by Python from the "
    "uploaded workbook; narrative text may be AI-generated. A human reviewer must check the report "
    "before it is treated as a management document."
)


# ------------------------------------------------------------------- charts
def _style(ax, title):
    ax.set_title(title, fontsize=11, fontweight="bold", color="#" + NAVY, loc="left")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(labelsize=8)


def _png(fig) -> bytes:
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", dpi=170)
    plt.close(fig)
    return buf.getvalue()


def chart_branch_outstanding(res: AnalysisResult) -> bytes:
    d = res.branch[res.branch["loans"] > 0].sort_values("outstanding")
    fig, ax = plt.subplots(figsize=(6.4, 3.3))
    ax.barh(d["Branch_Name"], d["outstanding"] / 1e3, color="#" + TEAL)
    _style(ax, f"Outstanding amount by branch ({cfg.CURRENCY} thousand)")
    return _png(fig)


def chart_loan_types(res: AnalysisResult) -> bytes:
    d = res.loan_type.sort_values("loan_amount")
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    ax.barh(d["Loan_Type"], d["loan_amount"] / 1e6, color="#" + NAVY)
    _style(ax, f"Total loan amount by category ({cfg.CURRENCY} million)")
    return _png(fig)


def chart_risk(res: AnalysisResult) -> bytes | None:
    if not len(res.risk):
        return None
    cols = {"low": "#5BA66B", "medium": "#E3B23C", "high": "#C8553D"}
    colours = [cols.get(str(r).lower(), "#9AA5B1") for r in res.risk["Risk_Category"]]
    fig, axs = plt.subplots(1, 2, figsize=(6.4, 2.8))
    axs[0].bar(res.risk["Risk_Category"].astype(str), res.risk["loans"], color=colours)
    _style(axs[0], "Loans")
    axs[1].bar(res.risk["Risk_Category"].astype(str), res.risk["outstanding"] / 1e3, color=colours)
    _style(axs[1], f"Outstanding ({cfg.CURRENCY} thousand)")
    return _png(fig)


def chart_monthly(res: AnalysisResult) -> bytes | None:
    if len(res.monthly) < 2:
        return None
    m = res.monthly
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    ax.plot(m["Month"], m["collection_rate_pct"], marker="o", ms=3, color="#" + TEAL)
    ax.set_ylim(max(0, m["collection_rate_pct"].min() - 5), 101)
    step = max(1, len(m) // 8)
    ax.set_xticks(range(0, len(m), step))
    ax.set_xticklabels(m["Month"].iloc[::step], rotation=45, ha="right")
    _style(ax, "Collection rate by due month (%)")
    return _png(fig)


# --------------------------------------------------------- shared content
def parse_blocks(text: str) -> list[tuple[str, str]]:
    """Small markdown subset -> [('h'|'bullet'|'p', text)]."""
    blocks = []
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        m = re.match(r"^#{1,6}\s+(.*)$", line)
        if m:
            blocks.append(("h", m.group(1).strip("* ")))
        elif re.match(r"^([-*•]|\d+[.)])\s+", line):
            blocks.append(("bullet", re.sub(r"^([-*•]|\d+[.)])\s+", "", line)))
        else:
            blocks.append(("p", line))
    return blocks


def _tables(res: AnalysisResult) -> dict[str, tuple[list[str], list[list[str]]]]:
    b = res.branch
    branch_rows = [[r.Branch_Name, f"{r.loans:,}", money(r.loan_amount), money(r.repayments_received),
                    money(r.outstanding), f"{r.overdue_loans:,}", pct(r.overdue_pct)] for r in b.itertuples()]
    lt = [[r.Loan_Type, f"{r.loans:,}", money(r.loan_amount), pct(r.share_of_loan_amount_pct),
           money(r.outstanding), f"{r.overdue_loans:,}", pct(r.overdue_pct)] for r in res.loan_type.itertuples()]
    risk = [[str(r.Risk_Category), f"{r.loans:,}", pct(r.share_of_loans_pct), money(r.outstanding),
             pct(r.share_of_outstanding_pct)] for r in res.risk.itertuples()]
    kt = kpi_table(res)
    return {
        "kpi": (["KPI", "Value"], kt.values.tolist()),
        "branch": (["Branch", "Loans", "Loan amount", "Repaid", "Outstanding", "Overdue loans", "Overdue %"], branch_rows),
        "loan_type": (["Loan category", "Loans", "Loan amount", "% of amount", "Outstanding", "Overdue loans", "Overdue %"], lt),
        "risk": (["Risk category", "Loans", "% of loans", "Outstanding", "% of outstanding"], risk),
    }


def _dq_lines(res: AnalysisResult) -> list[str]:
    flagged = {a: b for a, b in res.data_quality.items() if b}
    if not flagged:
        return ["No data-quality flags were raised by the automated checks."]
    return [f"{a.replace('_', ' ').capitalize()}: {b:,}" for a, b in flagged.items()]


def _sections(res, ai, observations, review):
    """Return ordered report content shared by DOCX and PDF."""
    exec_out = ai.get("exec_summary")
    rec_out = ai.get("recommendations")
    expl = ai.get("explanations", {})
    return exec_out, rec_out, expl


# --------------------------------------------------------------------- DOCX
def _shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def _add_runs(par, text, size=None, color=None, italic=False):
    for i, part in enumerate(re.split(r"\*\*", text)):
        if not part:
            continue
        r = par.add_run(part)
        r.bold = i % 2 == 1
        r.italic = italic
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = RGBColor.from_string(color)


def _doc_table(doc, header, rows, widths=None, font=8.5, align_right_from=1):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.autofit = False
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        _shade(c, NAVY)
        r = c.paragraphs[0].add_run(h)
        r.bold, r.font.size = True, Pt(font)
        r.font.color.rgb = RGBColor(255, 255, 255)
        if i >= align_right_from:
            c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for n, row in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            run = p.add_run(str(v))
            run.font.size = Pt(font)
            if i >= align_right_from:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            if n % 2:
                _shade(cells[i], GREY)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph()
    return t


def _footer(section, text):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text + "  |  Page ")
    r.font.size = Pt(8)
    r.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
    run = p.add_run()
    run.font.size = Pt(8)
    for kind, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        if kind:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = txt
        run._r.append(el)


def _narrative(doc, text, label=None):
    if label:
        p = doc.add_paragraph()
        _add_runs(p, f"[{label}]", size=8.5, color="7A8794", italic=True)
    for kind, t in parse_blocks(text):
        if kind == "h":
            doc.add_heading(t, level=3)
        elif kind == "bullet":
            _add_runs(doc.add_paragraph(style="List Bullet"), t)
        else:
            _add_runs(doc.add_paragraph(), t)


def build_docx(res: AnalysisResult, ai: dict[str, Any], observations: list[dict[str, Any]],
               review: list[dict[str, str]] | None = None, source_name: str = "") -> bytes:
    exec_out, rec_out, expl = _sections(res, ai, observations, review)
    tabs = _tables(res)
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2)
    sec.top_margin = sec.bottom_margin = Cm(2)
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(10.5)
    st.paragraph_format.space_after = Pt(6)
    for name, size, col in (("Heading 1", 16, NAVY), ("Heading 2", 13, TEAL), ("Heading 3", 11, NAVY)):
        h = doc.styles[name]
        h.font.name, h.font.size, h.font.bold = "Calibri", Pt(size), True
        h.font.color.rgb = RGBColor.from_string(col)
        h.paragraph_format.space_before, h.paragraph_format.space_after = Pt(12), Pt(4)
    _footer(sec, f"{cfg.PROJECT_NAME} | Synthetic data | Draft - human review required")

    # --- cover
    for _ in range(4):
        doc.add_paragraph()
    p = doc.add_paragraph()
    _add_runs(p, "**Monthly Management Report**", size=28, color=NAVY)
    p = doc.add_paragraph()
    _add_runs(p, cfg.PROJECT_NAME, size=16, color=TEAL)
    doc.add_paragraph()
    _doc_table(doc, ["Reporting detail", ""], [
        ["Reporting period (repayment due dates)", res.period],
        ["Report generated", datetime.now().strftime("%d %b %Y, %H:%M")],
        ["Source workbook", source_name or "Uploaded workbook"],
        ["Narrative generated by", (exec_out.label if exec_out else "Not generated")],
    ], widths=[7, 10], font=10, align_right_from=9)
    p = doc.add_paragraph()
    _add_runs(p, f"**Disclaimer.** {cfg.DATA_DISCLAIMER}", size=9.5, color="9A3B2E")
    _add_runs(doc.add_paragraph(), HUMAN_REVIEW_STATEMENT, size=9.5, italic=True)
    doc.add_page_break()

    # --- 1 executive summary
    doc.add_heading("1. Executive summary", 1)
    if exec_out:
        _narrative(doc, exec_out.text, exec_out.label)
        if exec_out.unsupported_numbers:
            _add_runs(doc.add_paragraph(), "**Reviewer alert:** these numbers in the summary could not be traced to "
                      "the calculated figures - verify before use: " + ", ".join(exec_out.unsupported_numbers),
                      size=9.5, color="9A3B2E")
    else:
        _add_runs(doc.add_paragraph(), "Executive summary has not been generated.", italic=True)
    doc.add_heading("Key performance indicators", 2)
    _doc_table(doc, *tabs["kpi"], widths=[8, 8], font=10)

    # --- 2 portfolio overview
    doc.add_heading("2. Portfolio overview", 1)
    k = res.kpis
    _add_runs(doc.add_paragraph(),
              f"The portfolio has **{k['total_loans']:,}** in-scope loans with a total value of "
              f"**{money(k['total_loan_amount'])}**, held by {k['customers_with_loans']:,} of "
              f"{k['total_customers']:,} customers. Loan status split: "
              + ", ".join(f"{a} {b:,}" for a, b in k["loan_status_counts"].items()) + ".")
    _doc_table(doc, *tabs["loan_type"], font=8)
    doc.add_picture(io.BytesIO(chart_loan_types(res)), width=Cm(14))

    # --- 3 repayment
    doc.add_heading("3. Repayment performance", 1)
    od = (f"{k['overdue_loan_count']:,} loans ({pct(k['overdue_loan_pct'])}) are overdue with an overdue balance of "
          f"{money(k['overdue_balance'])}." if k["overdue_loan_count"] is not None else f"Overdue measures: {NOT_AVAILABLE}.")
    _add_runs(doc.add_paragraph(),
              f"Repayments received total **{money(k['repayments_received'])}** against {money(k['amount_due'])} due "
              f"(collection rate {pct(k['collection_rate_pct'])}). The outstanding amount is "
              f"**{money(k['outstanding_amount'])}**. {od}")
    mc = chart_monthly(res)
    if mc:
        doc.add_picture(io.BytesIO(mc), width=Cm(14))
    else:
        _add_runs(doc.add_paragraph(), f"Monthly trend: {NOT_AVAILABLE}.", italic=True)

    # --- 4 branch
    doc.add_page_break()
    doc.add_heading("4. Branch performance", 1)
    _doc_table(doc, *tabs["branch"], font=8)
    doc.add_picture(io.BytesIO(chart_branch_outstanding(res)), width=Cm(14))
    top = res.branch.iloc[0]
    _add_runs(doc.add_paragraph(), f"{top.Branch_Name} has the highest outstanding amount ({money(top.outstanding)}).")

    # --- 5 risk
    doc.add_heading("5. Risk observations", 1)
    if len(res.risk):
        _doc_table(doc, *tabs["risk"], font=9)
        rc = chart_risk(res)
        if rc:
            doc.add_picture(io.BytesIO(rc), width=Cm(14))
    else:
        _add_runs(doc.add_paragraph(), f"Risk distribution: {NOT_AVAILABLE}.", italic=True)
    _add_runs(doc.add_paragraph(), "Risk categories are simplified project indicators, not official credit-risk grades "
              "or regulatory classifications. Each loan is shown under the highest category found on any of its "
              "repayment records.", italic=True, size=9.5)

    # --- 6 insights
    doc.add_heading("6. Management insights", 1)
    _add_runs(doc.add_paragraph(), "Each observation below was measured by Python. The explanation is an AI-assisted "
              "interpretation, not an established cause.", size=9.5, italic=True)
    for o in observations:
        doc.add_heading(f"{o['id']}  {o['title']}", 3)
        _add_runs(doc.add_paragraph(), f"**Observed (Python-calculated):** {o['observation']}")
        e = expl.get(o["id"])
        if e:
            _narrative(doc, e.text, e.label)
            if e.unsupported_numbers:
                _add_runs(doc.add_paragraph(), "Reviewer alert - untraced numbers: " + ", ".join(e.unsupported_numbers),
                          size=9, color="9A3B2E")

    # --- 7 recommendations
    doc.add_heading("7. Recommendations", 1)
    if rec_out:
        _narrative(doc, rec_out.text, "AI-generated suggestions for review - " + rec_out.label)
    else:
        _add_runs(doc.add_paragraph(), "Recommendations have not been generated.", italic=True)

    # --- 8 methodology
    doc.add_heading("8. Methodology and limitations", 1)
    doc.add_heading("Metric definitions", 3)
    for n, d in KPI_DEFINITIONS:
        _add_runs(doc.add_paragraph(style="List Bullet"), f"**{n}:** {d}")
    doc.add_heading("Data period and quality", 3)
    _add_runs(doc.add_paragraph(), f"Reporting period (repayment due dates): {res.period}.")
    for line in _dq_lines(res):
        _add_runs(doc.add_paragraph(style="List Bullet"), line)
    doc.add_heading("Limitations", 3)
    for line in [cfg.DATA_DISCLAIMER,
                 "The latest month may be incomplete; recent instalments may not yet be paid.",
                 "Overdue is measured at loan level; a flag or pattern is a prompt for review, not proof of default or fraud.",
                 "AI text can contain errors. Numbers in AI text are checked against the supplied figures, but wording "
                 "and interpretation still need human judgement.",
                 "This tool does not make or support automated loan approval decisions."]:
        _add_runs(doc.add_paragraph(style="List Bullet"), line)

    # --- 9 human review
    doc.add_heading("9. Human review", 1)
    _add_runs(doc.add_paragraph(), HUMAN_REVIEW_STATEMENT)
    rows = []
    review = review or []
    rmap = {r.get("id"): r for r in review}
    for o in observations:
        r = rmap.get(o["id"], {})
        rows.append([o["id"], o["title"], r.get("verdict", "Pending review"), r.get("comment", "")])
    if rows:
        _doc_table(doc, ["ID", "Observation", "Reviewer verdict", "Comment"], rows, widths=[1.6, 6.5, 3.2, 5.7],
                   font=8.5, align_right_from=9)
    _add_runs(doc.add_paragraph(), "Reviewer name / date: ______________________________")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------- PDF
def _rl_inline(t: str) -> str:
    t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)


def build_pdf(res: AnalysisResult, ai: dict[str, Any], observations: list[dict[str, Any]],
              review: list[dict[str, str]] | None = None, source_name: str = "") -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    # Unicode font so the rupee sign renders; fall back to Helvetica (currency text) if unavailable.
    font, bold = "Helvetica", "Helvetica-Bold"
    sym = cfg.CURRENCY
    for reg, bld in (("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
                     ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
                     ("/Library/Fonts/Arial Unicode.ttf", "/Library/Fonts/Arial Unicode.ttf")):
        try:
            pdfmetrics.registerFont(TTFont("AppFont", reg))
            pdfmetrics.registerFont(TTFont("AppFont-Bold", bld))
            pdfmetrics.registerFontFamily("AppFont", normal="AppFont", bold="AppFont-Bold")
            font, bold = "AppFont", "AppFont-Bold"
            break
        except Exception:
            continue
    fix = (lambda s: s) if font == "AppFont" else (lambda s: s.replace("₹", "Rs. "))

    exec_out, rec_out, expl = _sections(res, ai, observations, review)
    tabs = _tables(res)
    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["Normal"], fontName=font, fontSize=9.5, leading=13, spaceAfter=5)
    small = ParagraphStyle("s", parent=body, fontSize=8, textColor=colors.HexColor("#7A8794"))
    h1 = ParagraphStyle("h1", parent=body, fontName=bold, fontSize=15, textColor=colors.HexColor("#" + NAVY),
                        spaceBefore=12, spaceAfter=6)
    h3 = ParagraphStyle("h3", parent=body, fontName=bold, fontSize=10.5, textColor=colors.HexColor("#" + NAVY),
                        spaceBefore=6, spaceAfter=3)
    title = ParagraphStyle("t", parent=body, fontName=bold, fontSize=26, textColor=colors.HexColor("#" + NAVY), leading=30)

    def P(t, st=body):
        return Paragraph(fix(_rl_inline(t)), st)

    def table(header, rows, widths=None, fs=7.5, left=(0,)):
        from reportlab.lib.enums import TA_LEFT, TA_RIGHT
        from reportlab.platypus import KeepTogether

        def cell(text, col, head=False):
            st = ParagraphStyle("c", parent=body, fontName=bold if head else font, fontSize=fs, leading=fs + 2.5,
                                spaceAfter=0, alignment=TA_LEFT if col in left else TA_RIGHT,
                                textColor=colors.white if head else colors.black)
            return Paragraph(fix(_rl_inline(str(text))), st)

        data = [[cell(h, i, True) for i, h in enumerate(header)]] + \
               [[cell(c, i) for i, c in enumerate(r)] for r in rows]
        t = Table(data, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#" + NAVY)),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#" + GREY)]),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#C9D1D9")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        return [KeepTogether([t]) if len(rows) <= 14 else t, Spacer(1, 8)]

    def narrative(text, label=None):
        out = []
        if label:
            out.append(P(f"[{label}]", small))
        for kind, t in parse_blocks(text):
            out.append(P(t, h3) if kind == "h" else P("• " + t) if kind == "bullet" else P(t))
        return out

    def img(png, w=14):
        from reportlab.lib.utils import ImageReader
        iw, ih = ImageReader(io.BytesIO(png)).getSize()
        return Image(io.BytesIO(png), width=w * cm, height=w * cm * ih / iw)

    k = res.kpis
    s: list = [Spacer(1, 4 * cm), P("**Monthly Management Report**", title),
               P(cfg.PROJECT_NAME, ParagraphStyle("sub", parent=body, fontSize=14, textColor=colors.HexColor("#" + TEAL))),
               Spacer(1, 18)]
    s += table(["Reporting detail", ""], [["Reporting period (repayment due dates)", res.period],
                                          ["Report generated", datetime.now().strftime("%d %b %Y, %H:%M")],
                                          ["Source workbook", source_name or "Uploaded workbook"],
                                          ["Narrative generated by", exec_out.label if exec_out else "Not generated"]],
               [6.5 * cm, 10 * cm], 9, left=(0, 1))
    s += [P(f"**Disclaimer.** {cfg.DATA_DISCLAIMER}"), P(HUMAN_REVIEW_STATEMENT), PageBreak()]

    s.append(P("1. Executive summary", h1))
    if exec_out:
        s += narrative(exec_out.text, exec_out.label)
        if exec_out.unsupported_numbers:
            s.append(P("**Reviewer alert:** untraced numbers in the summary - verify: " + ", ".join(exec_out.unsupported_numbers)))
    s.append(P("Key performance indicators", h3))
    s += table(*tabs["kpi"], widths=[8 * cm, 8 * cm], fs=9)

    s.append(P("2. Portfolio overview", h1))
    s.append(P(f"The portfolio has **{k['total_loans']:,}** in-scope loans with a total value of "
               f"**{money(k['total_loan_amount'])}**, held by {k['customers_with_loans']:,} of {k['total_customers']:,} customers."))
    s += table(*tabs["loan_type"])
    s.append(img(chart_loan_types(res)))

    s.append(P("3. Repayment performance", h1))
    od = (f"{k['overdue_loan_count']:,} loans ({pct(k['overdue_loan_pct'])}) are overdue; overdue balance {money(k['overdue_balance'])}."
          if k["overdue_loan_count"] is not None else f"Overdue measures: {NOT_AVAILABLE}.")
    s.append(P(f"Repayments received total **{money(k['repayments_received'])}** against {money(k['amount_due'])} due "
               f"(collection rate {pct(k['collection_rate_pct'])}). Outstanding amount: **{money(k['outstanding_amount'])}**. {od}"))
    mc = chart_monthly(res)
    if mc:
        s.append(img(mc))

    s.append(PageBreak())
    s.append(P("4. Branch performance", h1))
    s += table(*tabs["branch"])
    s.append(img(chart_branch_outstanding(res)))

    s.append(P("5. Risk observations", h1))
    if len(res.risk):
        s += table(*tabs["risk"], fs=8.5)
        rc = chart_risk(res)
        if rc:
            s.append(img(rc))
    else:
        s.append(P(f"Risk distribution: {NOT_AVAILABLE}."))
    s.append(P("Risk categories are simplified project indicators, not official credit-risk grades.", small))

    s.append(P("6. Management insights", h1))
    for o in observations:
        s.append(P(f"{o['id']}  {o['title']}", h3))
        s.append(P(f"**Observed (Python-calculated):** {o['observation']}"))
        e = expl.get(o["id"])
        if e:
            s += narrative(e.text, e.label)
    s.append(P("7. Recommendations", h1))
    if rec_out:
        s += narrative(rec_out.text, "AI-generated suggestions for review - " + rec_out.label)

    s.append(P("8. Methodology and limitations", h1))
    for n, d in KPI_DEFINITIONS:
        s.append(P(f"• **{n}:** {d}"))
    s.append(P(f"Reporting period (repayment due dates): {res.period}."))
    for line in _dq_lines(res):
        s.append(P("• " + line))
    s.append(P("• " + cfg.DATA_DISCLAIMER))
    s.append(P("• The latest month may be incomplete. A flag or pattern is a prompt for review, not proof of default or fraud."))

    s.append(P("9. Human review", h1))
    s.append(P(HUMAN_REVIEW_STATEMENT))
    rmap = {r.get("id"): r for r in (review or [])}
    rows = [[o["id"], o["title"], rmap.get(o["id"], {}).get("verdict", "Pending review"),
             rmap.get(o["id"], {}).get("comment", "")] for o in observations]
    if rows:
        s += table(["ID", "Observation", "Reviewer verdict", "Comment"], rows, [1.6 * cm, 5.6 * cm, 3.0 * cm, 6.8 * cm],
                   8, left=(0, 1, 2, 3))
    s.append(P("Reviewer name / date: ______________________________"))

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(font, 7.5)
        canvas.setFillColor(colors.HexColor("#666666"))
        canvas.drawCentredString(A4[0] / 2, 1.1 * cm, f"{cfg.PROJECT_NAME} | Synthetic data | Draft - human review required | Page {doc.page}")
        canvas.restoreState()

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm,
                      bottomMargin=2 * cm, title="Monthly Management Report").build(s, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
