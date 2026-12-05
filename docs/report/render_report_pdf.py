"""Render the report Markdown and its local screenshot appendix to a draft PDF."""

from __future__ import annotations

import html
import math
import sys
from pathlib import Path

import mistune
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    Image,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "docs" / "report" / "REPORT_TEMPLATE.md"
DEFAULT_OUTPUT = ROOT / "output" / "pdf" / "Idea_Generator_Report_UPDATED_DRAFT.pdf"
ASSET_DIR = ROOT / "tmp" / "pdfs" / "report_assets"
PAGE_W, PAGE_H = letter
MARGIN_X = 0.66 * inch
MARGIN_TOP = 0.68 * inch
MARGIN_BOTTOM = 0.62 * inch
CONTENT_W = PAGE_W - 2 * MARGIN_X
MAX_SCREENSHOT_H = PAGE_H - MARGIN_TOP - MARGIN_BOTTOM - 0.65 * inch


def register_fonts() -> tuple[str, str, str]:
    font_dir = Path("C:/Windows/Fonts")
    regular = font_dir / "arial.ttf"
    bold = font_dir / "arialbd.ttf"
    italic = font_dir / "ariali.ttf"
    if regular.exists() and bold.exists() and italic.exists():
        pdfmetrics.registerFont(TTFont("ReportArial", str(regular)))
        pdfmetrics.registerFont(TTFont("ReportArial-Bold", str(bold)))
        pdfmetrics.registerFont(TTFont("ReportArial-Italic", str(italic)))
        pdfmetrics.registerFontFamily(
            "ReportArial", normal="ReportArial", bold="ReportArial-Bold",
            italic="ReportArial-Italic", boldItalic="ReportArial-Bold",
        )
        return "ReportArial", "ReportArial-Bold", "ReportArial-Italic"
    return "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"


FONT, FONT_BOLD, FONT_ITALIC = register_fonts()


def make_styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "ReportTitle", parent=base["Title"], fontName=FONT_BOLD,
            fontSize=23, leading=28, alignment=TA_LEFT,
            textColor=colors.HexColor("#124b52"), spaceAfter=8,
        ),
        "subtitle": ParagraphStyle(
            "ReportSubtitle", parent=base["Normal"], fontName=FONT,
            fontSize=9, leading=12, textColor=colors.HexColor("#52616b"),
            spaceAfter=5,
        ),
        "body": ParagraphStyle(
            "ReportBody", parent=base["BodyText"], fontName=FONT,
            fontSize=8.4, leading=11.2, textColor=colors.HexColor("#1d2933"),
            spaceAfter=6, alignment=TA_LEFT,
        ),
        "h2": ParagraphStyle(
            "ReportH2", parent=base["Heading2"], fontName=FONT_BOLD,
            fontSize=14, leading=17, textColor=colors.HexColor("#124b52"),
            spaceBefore=9, spaceAfter=5, keepWithNext=True,
        ),
        "h3": ParagraphStyle(
            "ReportH3", parent=base["Heading3"], fontName=FONT_BOLD,
            fontSize=10.4, leading=13, textColor=colors.HexColor("#214d53"),
            spaceBefore=7, spaceAfter=4, keepWithNext=True,
        ),
        "small": ParagraphStyle(
            "ReportSmall", parent=base["BodyText"], fontName=FONT,
            fontSize=7.4, leading=9.2, textColor=colors.HexColor("#283943"),
            spaceAfter=3,
        ),
        "table": ParagraphStyle(
            "ReportTable", parent=base["BodyText"], fontName=FONT,
            fontSize=6.5, leading=8, textColor=colors.HexColor("#1d2933"),
            spaceAfter=0,
        ),
        "table_head": ParagraphStyle(
            "ReportTableHead", parent=base["BodyText"], fontName=FONT_BOLD,
            fontSize=6.5, leading=8, textColor=colors.HexColor("#ffffff"),
            spaceAfter=0,
        ),
        "code": ParagraphStyle(
            "ReportCode", parent=base["Code"], fontName="Courier",
            fontSize=6.4, leading=8, textColor=colors.HexColor("#1d2933"),
            leftIndent=5, rightIndent=5, spaceBefore=3, spaceAfter=5,
            backColor=colors.HexColor("#f0f4f5"), borderPadding=5,
        ),
        "caption": ParagraphStyle(
            "ReportCaption", parent=base["BodyText"], fontName=FONT,
            fontSize=7.5, leading=9.5, textColor=colors.HexColor("#52616b"),
            spaceBefore=4, spaceAfter=9,
        ),
    }


STYLES = make_styles()


def inline_markup(nodes: list[dict]) -> str:
    chunks = []
    for node in nodes:
        kind = node.get("type")
        raw = html.escape(node.get("raw", ""), quote=False)
        if kind == "text":
            chunks.append(raw.replace("\n", " "))
        elif kind == "strong":
            chunks.append(f"<b>{inline_markup(node.get('children', []))}</b>")
        elif kind == "emphasis":
            chunks.append(f"<i>{inline_markup(node.get('children', []))}</i>")
        elif kind == "codespan":
            chunks.append(f"<font name='Courier' color='#25434a'>{raw}</font>")
        elif kind == "link":
            label = inline_markup(node.get("children", []))
            url = node.get("attrs", {}).get("url", "")
            if url.startswith(("https://", "http://", "mailto:")):
                safe_url = html.escape(url, quote=True)
                chunks.append(f"<link href='{safe_url}' color='#087d83'>{label}</link>")
            else:
                chunks.append(label)
        elif kind == "image":
            chunks.append(inline_markup(node.get("children", [])))
        elif kind in ("softbreak", "linebreak"):
            chunks.append("<br/>" if kind == "linebreak" else " ")
        elif kind == "inline_html":
            if node.get("raw", "").lower().startswith("<br"):
                chunks.append("<br/>")
            else:
                chunks.append(raw)
        elif node.get("children"):
            chunks.append(inline_markup(node["children"]))
        else:
            chunks.append(raw)
    return "".join(chunks)


def draw_architecture() -> Flowable:
    d = Drawing(CONTENT_W, 205)
    fill = colors.HexColor("#eaf3f4")
    stroke = colors.HexColor("#3d7479")
    ink = colors.HexColor("#1d4146")

    def box(x, y, w, h, label):
        d.add(Rect(x, y, w, h, rx=5, ry=5, fillColor=fill, strokeColor=stroke, strokeWidth=0.8))
        lines = label.split("\n")
        for i, line in enumerate(lines):
            d.add(String(x + w / 2, y + h / 2 + (len(lines)-1)*4 - i*9 - 2.5,
                         line, fontName=FONT_BOLD, fontSize=7.2,
                         textAnchor="middle", fillColor=ink))

    def arrow(x1, y1, x2, y2):
        d.add(Line(x1, y1, x2, y2, strokeColor=stroke, strokeWidth=1))
        angle = math.atan2(y2-y1, x2-x1)
        size = 4
        p1 = (x2, y2)
        p2 = (x2-size*math.cos(angle-0.45), y2-size*math.sin(angle-0.45))
        p3 = (x2-size*math.cos(angle+0.45), y2-size*math.sin(angle+0.45))
        d.add(Polygon([*p1, *p2, *p3], fillColor=stroke, strokeColor=stroke))

    box(196, 174, 130, 25, "Student browser")
    box(184, 132, 155, 28, "M1 Gateway and UI")
    box(184, 88, 155, 28, "M3 Orchestrator")
    box(12, 132, 130, 28, "M2 PostgreSQL")
    box(360, 132, 130, 28, "M7 Analyst / M8 Ideation")
    box(360, 88, 130, 28, "M12 Critic")
    box(15, 43, 110, 30, "M6 Knowledge")
    box(144, 43, 110, 30, "M9/M10 Scorer")
    box(273, 43, 100, 30, "M11 Verdict")
    box(391, 43, 100, 30, "M13 AgenticOps")
    box(15, 2, 110, 26, "M4 Ingestion")
    box(190, 2, 110, 26, "M5 Tool Layer")
    box(365, 2, 125, 26, "Public APIs + Redis")
    arrow(261, 174, 261, 160)
    arrow(214, 132, 142, 132)
    arrow(261, 132, 261, 116)
    arrow(339, 145, 360, 145)
    arrow(339, 100, 360, 100)
    arrow(214, 88, 93, 73)
    arrow(261, 88, 199, 73)
    arrow(291, 88, 323, 73)
    arrow(315, 88, 440, 73)
    arrow(125, 15, 190, 15)
    arrow(300, 15, 365, 15)
    return d


def make_table(node: dict):
    children = node.get("children", [])
    head = next((x for x in children if x["type"] == "table_head"), None)
    body = next((x for x in children if x["type"] == "table_body"), None)
    rows = []
    if head:
        rows.append([Paragraph(inline_markup(cell.get("children", [])), STYLES["table_head"])
                     for cell in head.get("children", [])])
    if body:
        for row in body.get("children", []):
            rows.append([Paragraph(inline_markup(cell.get("children", [])), STYLES["table"])
                         for cell in row.get("children", [])])
    if not rows:
        return Spacer(1, 1)
    n = len(rows[0])
    if n == 4:
        ratios = [0.55, 2.45, 1.55, 2.55]
    elif n == 9:
        ratios = [1.55] + [0.70] * 8
    elif n == 5:
        ratios = [2.0] + [1.28] * 4
    else:
        ratios = [CONTENT_W / inch / n] * n
    total = sum(ratios)
    widths = [CONTENT_W * r / total for r in ratios]
    table = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#315a60")),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#bac9cc")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f7f7")]),
    ]))
    return table


def image_segments(image_path: Path) -> list[Path]:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    with PILImage.open(image_path) as im:
        width, height = im.size
        max_h_pixels = width * (MAX_SCREENSHOT_H / CONTENT_W)
        count = max(1, math.ceil(height / max_h_pixels))
        if count == 1:
            return [image_path]
        result = []
        for index in range(count):
            top = round(index * height / count)
            bottom = round((index + 1) * height / count)
            crop = im.crop((0, top, width, bottom))
            target = ASSET_DIR / f"{image_path.stem}-part-{index+1:02}.png"
            crop.save(target)
            result.append(target)
        return result


def page_decor(canvas, doc):
    canvas.saveState()
    if doc.page > 1:
        canvas.setStrokeColor(colors.HexColor("#d2dfe1"))
        canvas.line(MARGIN_X, PAGE_H - 0.48 * inch, PAGE_W - MARGIN_X, PAGE_H - 0.48 * inch)
        canvas.setFont(FONT, 7)
        canvas.setFillColor(colors.HexColor("#65757a"))
        canvas.drawString(MARGIN_X, PAGE_H - 0.38 * inch, "IDEA GENERATOR | WORKING REPORT DRAFT")
        canvas.drawRightString(PAGE_W - MARGIN_X, 0.35 * inch, f"Page {doc.page}")
    else:
        canvas.setTitle("Idea Generator with Go / No-Go — Working Draft")
        canvas.setAuthor("Faizan Ahmed and Abdul Mueed")
    canvas.restoreState()


def render(output: Path):
    text = SOURCE.read_text(encoding="utf-8")
    md = mistune.create_markdown(renderer="ast", plugins=["table"])
    nodes = md(text)
    output.parent.mkdir(parents=True, exist_ok=True)
    doc = BaseDocTemplate(
        str(output), pagesize=letter, leftMargin=MARGIN_X, rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP, bottomMargin=MARGIN_BOTTOM,
        title="Idea Generator with Go / No-Go — Working Draft",
        author="Faizan Ahmed and Abdul Mueed",
    )
    frame = Frame(MARGIN_X, MARGIN_BOTTOM, CONTENT_W,
                  PAGE_H - MARGIN_TOP - MARGIN_BOTTOM, id="normal", showBoundary=0)
    doc.addPageTemplates([PageTemplate(id="report", frames=[frame], onPage=page_decor)])
    story = []
    in_appendix = False
    next_image_label = None
    screenshot_number = 0

    for node in nodes:
        kind = node.get("type")
        if kind == "blank_line":
            continue
        if kind == "heading":
            label = inline_markup(node.get("children", []))
            level = node.get("attrs", {}).get("level", 2)
            plain = "".join(x.get("raw", "") for x in node.get("children", []))
            if plain.strip().lower() == "screenshots and captions":
                story.append(PageBreak())
                in_appendix = True
                story.append(Paragraph(label, STYLES["h2"]))
                continue
            if in_appendix and level == 3:
                if screenshot_number > 0:
                    story.append(PageBreak())
                screenshot_number += 1
                next_image_label = plain
            style = STYLES["title"] if level == 1 else STYLES["h2"] if level == 2 else STYLES["h3"]
            story.append(Paragraph(label, style))
            continue
        if kind == "paragraph":
            children = node.get("children", [])
            if len(children) == 1 and children[0].get("type") == "image":
                img_node = children[0]
                raw_url = img_node.get("attrs", {}).get("url", "")
                img_path = (SOURCE.parent / raw_url).resolve()
                if not img_path.is_file():
                    story.append(Paragraph(f"[Screenshot file missing: {html.escape(raw_url)}]", STYLES["body"]))
                    continue
                segments = image_segments(img_path)
                for part, segment in enumerate(segments, start=1):
                    if part > 1:
                        story.append(PageBreak())
                        story.append(Paragraph(f"{html.escape(next_image_label or img_path.stem)} — continued ({part}/{len(segments)})", STYLES["h3"]))
                    flow = Image(str(segment))
                    flow._restrictSize(CONTENT_W, MAX_SCREENSHOT_H)
                    flow.hAlign = "CENTER"
                    story.append(flow)
                next_image_label = None
                continue
            markup = inline_markup(children)
            style = STYLES["small"] if markup.startswith("<i>") and "Working draft" in markup else STYLES["body"]
            story.append(Paragraph(markup, style))
            continue
        if kind == "table":
            story.append(Spacer(1, 3))
            story.append(make_table(node))
            story.append(Spacer(1, 6))
            continue
        if kind == "block_code":
            info = node.get("attrs", {}).get("info", "")
            if info == "mermaid":
                story.append(Paragraph("System architecture", STYLES["h3"]))
                story.append(draw_architecture())
            else:
                code = html.escape(node.get("raw", ""), quote=False).replace("\n", "<br/>")
                story.append(Paragraph(code, STYLES["code"]))

    doc.build(story)
    return output


if __name__ == "__main__":
    target = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_OUTPUT
    print(render(target))
