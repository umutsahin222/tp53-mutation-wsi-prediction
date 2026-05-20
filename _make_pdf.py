"""One-shot: convert REPORT.md to REPORT.pdf using reportlab Platypus.

Supports the markdown features actually used in REPORT.md:
  - ATX headings (#, ##, ###)
  - Paragraphs with **bold** and *italic*
  - Bullet lists ("- ...")
  - Pipe tables
  - Images ![alt](path)
  - Horizontal rule (---) -> spacer
"""

import os
import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

# Register DejaVu Sans (bundled with matplotlib) for full Unicode coverage —
# Turkish letters, floor brackets, sigma, etc. Default Helvetica only covers Latin-1.
DEJAVU_DIR = r"C:\Anaconda3\Lib\site-packages\matplotlib\mpl-data\fonts\ttf"
pdfmetrics.registerFont(TTFont("DejaVu", f"{DEJAVU_DIR}\\DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DejaVu-Bold", f"{DEJAVU_DIR}\\DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DejaVu-Oblique", f"{DEJAVU_DIR}\\DejaVuSans-Oblique.ttf"))
pdfmetrics.registerFont(TTFont("DejaVu-BoldOblique", f"{DEJAVU_DIR}\\DejaVuSans-BoldOblique.ttf"))
pdfmetrics.registerFont(TTFont("DejaVuMono", f"{DEJAVU_DIR}\\DejaVuSansMono.ttf"))
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold",
                   italic="DejaVu-Oblique", boldItalic="DejaVu-BoldOblique")

INPUT_MD = "REPORT.md"
OUTPUT_PDF = "REPORT.pdf"
PAGE_W, PAGE_H = A4
LEFT = RIGHT = 1.8 * cm
TOP = BOTTOM = 1.8 * cm
CONTENT_W = PAGE_W - LEFT - RIGHT

styles = getSampleStyleSheet()

S_TITLE = ParagraphStyle("Title", parent=styles["Title"], fontName="DejaVu-Bold",
                         fontSize=18, leading=22, spaceAfter=10, alignment=1)
S_AUTHOR = ParagraphStyle("Author", parent=styles["Normal"], fontName="DejaVu",
                          fontSize=11, leading=14, spaceAfter=14, alignment=1,
                          textColor=colors.grey)
S_H1 = ParagraphStyle("H1", parent=styles["Heading1"], fontName="DejaVu-Bold",
                      fontSize=14, leading=18, spaceBefore=14, spaceAfter=8,
                      textColor=colors.HexColor("#1f3a5f"))
S_H2 = ParagraphStyle("H2", parent=styles["Heading2"], fontName="DejaVu-Bold",
                      fontSize=12, leading=15, spaceBefore=10, spaceAfter=6,
                      textColor=colors.HexColor("#2c5282"))
S_BODY = ParagraphStyle("Body", parent=styles["Normal"], fontName="DejaVu",
                        fontSize=10, leading=14, spaceAfter=6, alignment=4)  # 4=justify
S_BULLET = ParagraphStyle("Bullet", parent=S_BODY, leftIndent=14, bulletIndent=4,
                          spaceAfter=2)
S_CAPTION = ParagraphStyle("Caption", parent=S_BODY, fontName="DejaVu-Oblique",
                           fontSize=9, leading=11, textColor=colors.grey,
                           alignment=1, spaceAfter=10)


def md_inline_to_rl(text):
    """Convert **bold** / *italic* / `code` to reportlab inline tags."""
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    # Re-allow our own tags after escaping by working only on `text` not yet containing them.
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", text)
    text = re.sub(r"`([^`]+)`", r'<font face="DejaVuMono">\1</font>', text)
    return text


def parse_table(lines):
    """Given a list of pipe-table lines (header, separator, rows...), return Table flowable."""
    def split_row(line):
        line = line.strip().strip("|")
        return [c.strip() for c in line.split("|")]

    header = split_row(lines[0])
    rows = [split_row(l) for l in lines[2:]]  # lines[1] is the separator
    n_cols = len(header)

    data = [[Paragraph(md_inline_to_rl(c), S_BODY) for c in header]]
    for r in rows:
        # pad short rows
        r = r + [""] * (n_cols - len(r))
        data.append([Paragraph(md_inline_to_rl(c), S_BODY) for c in r[:n_cols]])

    col_widths = [CONTENT_W / n_cols] * n_cols
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dee9f6")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#1f3a5f")),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def image_flowable(path, max_w=CONTENT_W * 0.85):
    if not os.path.isfile(path):
        return Paragraph(f"[missing image: {path}]", S_BODY)
    from PIL import Image as PILImage
    with PILImage.open(path) as im:
        w, h = im.size
    aspect = h / w
    pdf_w = min(max_w, w * 0.5)  # 0.5 keeps DPI reasonable
    pdf_h = pdf_w * aspect
    if pdf_h > PAGE_H - TOP - BOTTOM - 3 * cm:
        pdf_h = PAGE_H - TOP - BOTTOM - 3 * cm
        pdf_w = pdf_h / aspect
    img = Image(path, width=pdf_w, height=pdf_h)
    img.hAlign = "CENTER"
    return img


def parse_markdown(md_text):
    """Return a list of reportlab flowables."""
    lines = md_text.split("\n")
    flow = []
    i = 0
    title_seen = False
    author_pending = False

    while i < len(lines):
        line = lines[i].rstrip()

        # Horizontal rule -> small spacer
        if re.fullmatch(r"-{3,}", line.strip()):
            flow.append(Spacer(1, 4))
            i += 1
            continue

        # Title (first '# ' line)
        if line.startswith("# ") and not title_seen:
            flow.append(Paragraph(md_inline_to_rl(line[2:].strip()), S_TITLE))
            title_seen = True
            author_pending = True
            i += 1
            # consume blank lines, then the bold author line
            while i < len(lines) and lines[i].strip() == "":
                i += 1
            if i < len(lines) and lines[i].lstrip().startswith("**"):
                author_txt = lines[i].strip()
                # strip outer ** **
                author_txt = re.sub(r"^\*\*(.+)\*\*$", r"\1", author_txt)
                flow.append(Paragraph(md_inline_to_rl(author_txt), S_AUTHOR))
                i += 1
                author_pending = False
            continue

        # Headings
        if line.startswith("## "):
            flow.append(Paragraph(md_inline_to_rl(line[3:].strip()), S_H1))
            i += 1
            continue
        if line.startswith("### "):
            flow.append(Paragraph(md_inline_to_rl(line[4:].strip()), S_H2))
            i += 1
            continue

        # Image
        m_img = re.match(r"!\[[^\]]*\]\(([^)]+)\)", line.strip())
        if m_img:
            flow.append(image_flowable(m_img.group(1).strip()))
            # Optional italic caption immediately below
            j = i + 1
            while j < len(lines) and lines[j].strip() == "":
                j += 1
            if j < len(lines) and lines[j].lstrip().startswith("*") and not lines[j].lstrip().startswith("**"):
                cap = lines[j].strip()
                # strip a single leading/trailing '*'
                cap = re.sub(r"^\*(.+)\*$", r"\1", cap)
                flow.append(Paragraph(md_inline_to_rl(cap), S_CAPTION))
                i = j + 1
            else:
                flow.append(Spacer(1, 6))
                i += 1
            continue

        # Pipe table: header line starts with '|' and next line is '|---'
        if line.lstrip().startswith("|") and i + 1 < len(lines) and re.search(r"\|[-: |]+\|", lines[i + 1]):
            tbl_lines = [line]
            j = i + 1
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                tbl_lines.append(lines[j])
                j += 1
            flow.append(parse_table(tbl_lines))
            flow.append(Spacer(1, 6))
            i = j
            continue

        # Bullet list (collect consecutive '- ' lines)
        if line.lstrip().startswith("- "):
            while i < len(lines) and lines[i].lstrip().startswith("- "):
                bullet_txt = lines[i].lstrip()[2:]
                flow.append(Paragraph(md_inline_to_rl(bullet_txt), S_BULLET, bulletText="•"))
                i += 1
            flow.append(Spacer(1, 4))
            continue

        # Numbered list
        if re.match(r"^\d+\.\s", line.lstrip()):
            while i < len(lines) and re.match(r"^\d+\.\s", lines[i].lstrip()):
                ltxt = lines[i].lstrip()
                num = re.match(r"^(\d+)\.\s+(.*)", ltxt)
                flow.append(Paragraph(md_inline_to_rl(num.group(2)), S_BULLET,
                                      bulletText=f"{num.group(1)}."))
                i += 1
            flow.append(Spacer(1, 4))
            continue

        # Blank line -> small spacer
        if line.strip() == "":
            i += 1
            continue

        # Default: regular paragraph (may span multiple non-empty lines)
        para_lines = [line]
        i += 1
        while i < len(lines) and lines[i].strip() != "" and not lines[i].startswith(("#", "- ", "|", "!")) \
                and not re.fullmatch(r"-{3,}", lines[i].strip()):
            para_lines.append(lines[i].rstrip())
            i += 1
        para = " ".join(para_lines).strip()
        flow.append(Paragraph(md_inline_to_rl(para), S_BODY))

    return flow


def main():
    with open(INPUT_MD, encoding="utf-8") as f:
        md = f.read()
    story = parse_markdown(md)

    doc = SimpleDocTemplate(
        OUTPUT_PDF, pagesize=A4,
        leftMargin=LEFT, rightMargin=RIGHT,
        topMargin=TOP, bottomMargin=BOTTOM,
        title="TP53 Prediction from WSI — Project Report",
        author="Umut Sahin",
    )

    def add_page_number(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.grey)
        canvas.drawRightString(PAGE_W - RIGHT, BOTTOM - 8 * mm, f"Page {doc.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=add_page_number, onLaterPages=add_page_number)
    print(f"Saved {OUTPUT_PDF}")


if __name__ == "__main__":
    main()
