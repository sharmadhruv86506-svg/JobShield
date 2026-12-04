from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

STYLES = getSampleStyleSheet()
BODY = ParagraphStyle("body", parent=STYLES["BodyText"], fontSize=10, leading=14)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=8, textColor=colors.grey)
HEAD = ParagraphStyle("head", parent=STYLES["Heading3"], spaceBefore=10, spaceAfter=4)
RISK_COLORS = {"high": "#b91c1c", "medium": "#b45309", "low": "#0f766e", "not": "#475569"}


def safe(text):
    # The built-in PDF font only supports basic Latin characters
    text = str(text).encode("latin-1", "replace").decode("latin-1")
    return escape(text)


def para(text, style=BODY):
    return Paragraph(safe(text), style)


def build_pdf(post, result, company, guidance, ai):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, title="JobShield Report",
                            leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm)
    color = RISK_COLORS.get(result["risk"].split()[0].lower(), "#475569")
    risk_style = ParagraphStyle("risk", parent=STYLES["Title"], textColor=colors.HexColor(color))
    parts = [Paragraph("JobShield Screening Report", STYLES["Title"]),
             para("This is a screening result, not proof that a post is real or fake.", SMALL),
             Spacer(1, 10),
             Paragraph(safe(result["risk"]), risk_style),
             para(f"ML model: {result['ml']}"),
             para(f"Red flags found: {len(result['findings'])}"),
             Paragraph("Evidence from the post", HEAD)]
    for item in result["findings"]:
        parts.append(para(f"{item['name']} ({item['level']}): \"{item['line']}\""))
    if not result["findings"]:
        parts.append(para("No rule matched. This does not mean the post is safe."))
    parts.append(Paragraph("Company domain check", HEAD))
    parts.append(para(f"Status: {company['status']}"))
    for line in company["details"]:
        parts.append(para(line))
    if ai.get("summary"):
        parts.append(Paragraph("AI explanation", HEAD))
        parts.append(para(ai["summary"]))
        for step in ai.get("next_steps", []):
            parts.append(para("- " + step))
        parts.append(para("AI can make mistakes. It does not decide the risk level.", SMALL))
    if guidance:
        parts.append(Paragraph("Why this matters (guidance)", HEAD))
        for g in guidance:
            parts.append(para(f"{g['title']}: {g['text']}"))
            parts.append(para(f"Source: {g['source']} - {g['url']}", SMALL))
    parts.append(Paragraph("Post excerpt", HEAD))
    parts.append(para(" ".join(post.split())[:600]))
    parts.append(Spacer(1, 12))
    parts.append(para("Do not pay money or share OTP or bank details. Confirm the job on the "
                      "company's official website. If you lost money, call 1930 or report at "
                      "cybercrime.gov.in.", SMALL))
    doc.build(parts)
    return buffer.getvalue()