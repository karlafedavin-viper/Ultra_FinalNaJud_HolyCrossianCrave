"""Build the HolyCrossiansCrave project paper as a DOCX.

Usage:
    .venv/bin/python docs/make_paper.py                 # first pass
    .venv/bin/python docs/make_paper.py --pages p.json  # final pass
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
IMAGES = DOCS / "paper-images" / "print"

MAROON = RGBColor(0x7B, 0x1E, 0x2B)
DARK = RGBColor(0x2A, 0x1A, 0x1C)
GRAY = RGBColor(0x5A, 0x4A, 0x4E)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
MAROON_HEX = "7B1E2B"
ROSE_HEX = "FBF3F4"
CODE_HEX = "F7F7F9"
BORDER_HEX = "D9C9CC"

BODY_FONT = "Times New Roman"
CODE_FONT = "Consolas"

TOC_ENTRIES = [
    (1, "I. INTRODUCTION"),
    (2, "1.1 Background of the Study"),
    (2, "1.2 Statement of the Problem"),
    (2, "1.3 Objectives of the Study"),
    (2, "1.4 Significance of the Study"),
    (2, "1.5 Scope and Limitations"),
    (1, "II. THE SYSTEM"),
    (2, "2.1 System Overview"),
    (2, "2.2 System Architecture"),
    (2, "2.3 Users and Roles"),
    (2, "2.4 Core Features"),
    (2, "2.5 Data Structures"),
    (2, "2.6 Algorithms"),
    (2, "2.7 Database Design"),
    (2, "2.8 Order Lifecycle and Sales Tracking"),
    (2, "2.9 System Flowchart"),
    (2, "2.10 Validation, Security, and Error Handling"),
    (2, "2.11 Testing Results"),
    (2, "2.12 Running the System"),
    (1, "III. GRAPHICAL USER INTERFACE"),
    (2, "3.1 Design Direction"),
    (2, "3.2 Authentication Screens"),
    (2, "3.3 Student Interface"),
    (2, "3.4 Vendor Interface"),
    (2, "3.5 Administrator Interface"),
    (2, "3.6 Responsive Layout and Feedback"),
    (1, "IV. CODE"),
    (2, "4.1 Project Structure"),
    (2, "4.2 Application Factory"),
    (2, "4.3 Authentication and Role-Based Access"),
    (2, "4.4 Cart Hash Map and Undo Stack"),
    (2, "4.5 Menu Search and Sorting"),
    (2, "4.6 Checkout Transaction"),
    (2, "4.7 Order State Machine"),
    (2, "4.8 Vendor Priority Queue"),
    (2, "4.9 Vendor Approval"),
    (2, "4.10 Database Schema"),
    (2, "4.11 Automated Tests"),
    (2, "4.12 Code Quality and Maintainability"),
    (1, "V. CONCLUSION AND RECOMMENDATIONS"),
    (1, "REFERENCES"),
    (1, "APPENDIX A — TEST CASE SUMMARY"),
    (1, "APPENDIX B — SOURCE FILE INDEX"),
]


# ---------------------------------------------------------------------------
# Low-level formatting helpers
# ---------------------------------------------------------------------------

def set_run_font(run, name=BODY_FONT, size=12, bold=None, italic=None, color=None):
    run.font.name = name
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), name)


def shade_cell(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def set_cell_margins(cell, top=60, start=90, bottom=60, end=90):
    tcpr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for tag, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = OxmlElement(f"w:{tag}")
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
        mar.append(node)
    tcpr.append(mar)


def set_table_borders(table, color=BORDER_HEX, size=4):
    tblpr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), str(size))
        node.set(qn("w:space"), "0")
        node.set(qn("w:color"), color)
        borders.append(node)
    tblpr.append(borders)


def remove_table_borders(table):
    tblpr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), "nil")
        borders.append(node)
    tblpr.append(borders)


def repeat_header(row):
    trpr = row._tr.get_or_add_trPr()
    node = OxmlElement("w:tblHeader")
    node.set(qn("w:val"), "true")
    trpr.append(node)


def keep_row_together(row):
    trpr = row._tr.get_or_add_trPr()
    node = OxmlElement("w:cantSplit")
    node.set(qn("w:val"), "true")
    trpr.append(node)


def bottom_border(paragraph, color=MAROON_HEX, size=6, space=2):
    ppr = paragraph._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), str(space))
    bottom.set(qn("w:color"), color)
    pbdr.append(bottom)
    ppr.append(pbdr)


def add_field(paragraph, instruction, placeholder="1"):
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instruction} "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = placeholder
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(separate)
    run._r.append(text)
    run._r.append(end)


def page_number_footer(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("Page ")
    set_run_font(run, BODY_FONT, 9, color=GRAY)
    add_field(paragraph, "PAGE", "1")
    run = paragraph.add_run(" of ")
    set_run_font(run, BODY_FONT, 9, color=GRAY)
    add_field(paragraph, "NUMPAGES", "1")
    for run in paragraph.runs:
        set_run_font(run, BODY_FONT, 9, color=GRAY)


# ---------------------------------------------------------------------------
# Document styles and structure
# ---------------------------------------------------------------------------

def configure_styles(doc):
    styles = doc.styles

    normal = styles["Normal"]
    normal.font.name = BODY_FONT
    normal.font.size = Pt(12)
    normal.font.color.rgb = RGBColor(0, 0, 0)
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), BODY_FONT)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.space_before = Pt(0)

    specs = {
        "Heading 1": (14, 18, 10),
        "Heading 2": (12, 12, 6),
        "Heading 3": (12, 10, 4),
    }
    for name, (size, before, after) in specs.items():
        style = styles[name]
        style.font.name = BODY_FONT
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.italic = False
        style.font.color.rgb = RGBColor(0, 0, 0)
        rpr = style.element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            rpr.append(rfonts)
        for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rfonts.set(qn(attr), BODY_FONT)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.line_spacing = 1.15
        style.paragraph_format.keep_with_next = True

    for name in ("List Bullet", "List Number"):
        style = styles[name]
        style.font.name = BODY_FONT
        style.font.size = Pt(12)
        style.paragraph_format.line_spacing = 1.15
        style.paragraph_format.space_after = Pt(3)


def setup_section(section):
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.header_distance = Inches(0.45)
    section.footer_distance = Inches(0.45)


def add_header_footer(doc):
    section = doc.sections[0]
    section.different_first_page_header_footer = True

    header = section.header
    para = header.paragraphs[0]
    para.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = para.add_run("HolyCrossiansCrave  ·  Data Structures and Algorithms Project Paper")
    set_run_font(run, BODY_FONT, 8.5, color=GRAY, italic=True)
    bottom_border(para, MAROON_HEX, 4, 1)

    footer = section.footer
    page_number_footer(footer.paragraphs[0])

    # First page: no running header or page number.
    section.first_page_header.paragraphs[0].text = ""
    section.first_page_footer.paragraphs[0].text = ""


def add_portrait_section(doc):
    section = doc.add_section(WD_SECTION.NEW_PAGE)
    section.orientation = WD_ORIENT.PORTRAIT
    setup_section(section)
    section.different_first_page_header_footer = False
    section.header.is_linked_to_previous = True
    section.footer.is_linked_to_previous = True
    return section


def add_landscape_section(doc):
    section = doc.add_section(WD_SECTION.NEW_PAGE)
    section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width = Inches(11)
    section.page_height = Inches(8.5)
    section.top_margin = Inches(0.9)
    section.bottom_margin = Inches(0.8)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.header_distance = Inches(0.4)
    section.footer_distance = Inches(0.4)
    section.different_first_page_header_footer = False
    section.header.is_linked_to_previous = True
    section.footer.is_linked_to_previous = True
    return section


# ---------------------------------------------------------------------------
# Content helpers
# ---------------------------------------------------------------------------

def h1(doc, text):
    para = doc.add_paragraph(style="Heading 1")
    para.paragraph_format.page_break_before = True
    run = para.add_run(text)
    set_run_font(run, BODY_FONT, 14, bold=True, color=RGBColor(0, 0, 0))
    bottom_border(para, MAROON_HEX, 6, 3)
    return para


def h2(doc, text):
    para = doc.add_paragraph(style="Heading 2")
    run = para.add_run(text)
    set_run_font(run, BODY_FONT, 12, bold=True, color=RGBColor(0, 0, 0))
    return para


def h3(doc, text):
    para = doc.add_paragraph(style="Heading 3")
    run = para.add_run(text)
    set_run_font(run, BODY_FONT, 12, bold=True, italic=True, color=RGBColor(0, 0, 0))
    return para


def body(doc, text, indent=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=6,
         size=12, italic=False):
    para = doc.add_paragraph()
    para.alignment = align
    para.paragraph_format.line_spacing = 1.5
    para.paragraph_format.space_after = Pt(space_after)
    if indent:
        para.paragraph_format.first_line_indent = Inches(0.5)
    run = para.add_run(text)
    set_run_font(run, BODY_FONT, size, italic=italic)
    return para


def lead(doc, text):
    return body(doc, text, indent=False)


def bullet(doc, text, level=0):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    para.paragraph_format.line_spacing = 1.15
    para.paragraph_format.space_after = Pt(3)
    para.paragraph_format.left_indent = Inches(0.55 + 0.3 * level)
    para.paragraph_format.first_line_indent = Inches(-0.25)
    run = para.add_run("•  " + text)
    set_run_font(run, BODY_FONT, 12)
    return para


def numbered(doc, number, text):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    para.paragraph_format.line_spacing = 1.15
    para.paragraph_format.space_after = Pt(3)
    para.paragraph_format.left_indent = Inches(0.6)
    para.paragraph_format.first_line_indent = Inches(-0.3)
    run = para.add_run(f"{number}.  {text}")
    set_run_font(run, BODY_FONT, 12)
    return para


def spacer(doc, points=4):
    para = doc.add_paragraph()
    para.paragraph_format.space_before = Pt(0)
    para.paragraph_format.space_after = Pt(0)
    para.paragraph_format.line_spacing = Pt(points)
    return para


def figure_caption(doc, label, text):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_before = Pt(4)
    para.paragraph_format.space_after = Pt(12)
    para.paragraph_format.line_spacing = 1.0
    para.paragraph_format.keep_with_next = False
    run = para.add_run(f"Figure {label}. ")
    set_run_font(run, BODY_FONT, 9.5, bold=True, color=DARK)
    run = para.add_run(text)
    set_run_font(run, BODY_FONT, 9.5, italic=True, color=GRAY)
    return para


def add_figure(doc, filename, label, caption, width=6.2):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_before = Pt(6)
    para.paragraph_format.space_after = Pt(2)
    para.paragraph_format.keep_with_next = True
    run = para.add_run()
    run.add_picture(str(IMAGES / filename), width=Inches(width))
    figure_caption(doc, label, caption)


def add_side_by_side_figures(doc, filename_a, filename_b, label, caption, width=2.55):
    table = doc.add_table(rows=1, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    remove_table_borders(table)
    for index, filename in enumerate((filename_a, filename_b)):
        cell = table.cell(0, index)
        cell.width = Inches(2.9)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_margins(cell, 0, 40, 0, 40)
        para = cell.paragraphs[0]
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.space_after = Pt(2)
        run = para.add_run()
        run.add_picture(str(IMAGES / filename), width=Inches(width))
    figure_caption(doc, label, caption)


def table_caption(doc, label, text):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.LEFT
    para.paragraph_format.space_before = Pt(8)
    para.paragraph_format.space_after = Pt(3)
    para.paragraph_format.line_spacing = 1.0
    para.paragraph_format.keep_with_next = True
    run = para.add_run(f"Table {label}. ")
    set_run_font(run, BODY_FONT, 10, bold=True, color=DARK)
    run = para.add_run(text)
    set_run_font(run, BODY_FONT, 10, italic=True, color=GRAY)
    return para


def add_table(doc, label, caption, headers, rows, widths, font_size=9, header_size=9):
    table_caption(doc, label, caption)
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)

    tblpr = table._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblpr.append(layout)

    for index, width in enumerate(widths):
        table.columns[index].width = Inches(width)

    header = table.rows[0]
    repeat_header(header)
    keep_row_together(header)
    for index, text in enumerate(headers):
        cell = header.cells[index]
        cell.width = Inches(widths[index])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        shade_cell(cell, MAROON_HEX)
        set_cell_margins(cell)
        para = cell.paragraphs[0]
        para.paragraph_format.space_after = Pt(0)
        para.paragraph_format.line_spacing = 1.0
        run = para.add_run(text)
        set_run_font(run, BODY_FONT, header_size, bold=True, color=WHITE)

    for row_index, row_data in enumerate(rows):
        row = table.add_row()
        keep_row_together(row)
        for col_index, text in enumerate(row_data):
            cell = row.cells[col_index]
            cell.width = Inches(widths[col_index])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            set_cell_margins(cell)
            if row_index % 2 == 1:
                shade_cell(cell, ROSE_HEX)
            para = cell.paragraphs[0]
            para.paragraph_format.space_after = Pt(0)
            para.paragraph_format.line_spacing = 1.0
            run = para.add_run(str(text))
            set_run_font(run, BODY_FONT, font_size)

    spacer(doc, 8)
    return table


def add_code(doc, label, caption, lines, font_size=8.0):
    para = doc.add_paragraph()
    para.paragraph_format.space_before = Pt(8)
    para.paragraph_format.space_after = Pt(3)
    para.paragraph_format.line_spacing = 1.0
    para.paragraph_format.keep_with_next = True
    run = para.add_run(f"Listing {label}. ")
    set_run_font(run, BODY_FONT, 9.5, bold=True, color=DARK)
    run = para.add_run(caption)
    set_run_font(run, BODY_FONT, 9.5, italic=True, color=GRAY)

    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table, "E2E2E6", 4)
    keep_row_together(table.rows[0])
    cell = table.cell(0, 0)
    cell.width = Inches(6.5)
    table.columns[0].width = Inches(6.5)
    shade_cell(cell, CODE_HEX)
    set_cell_margins(cell, 90, 120, 90, 120)

    para = cell.paragraphs[0]
    para.alignment = WD_ALIGN_PARAGRAPH.LEFT
    para.paragraph_format.space_after = Pt(0)
    para.paragraph_format.space_before = Pt(0)
    para.paragraph_format.line_spacing = 1.0
    for index, line in enumerate(lines):
        if index:
            para.add_run().add_break()
        run = para.add_run(line.replace("\t", "    "))
        set_run_font(run, CODE_FONT, font_size, color=RGBColor(0x1A, 0x1A, 0x1A))

    spacer(doc, 8)
    return table


# ---------------------------------------------------------------------------
# Front matter
# ---------------------------------------------------------------------------

def title_page(doc):
    spacer(doc, 6)
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_after = Pt(10)
    run = para.add_run()
    run.add_picture(str(ROOT / "static/img/hcdc-seal.png"), width=Inches(1.0))

    lines = [
        ("HOLY CROSS OF DAVAO COLLEGE, INC.", 13, True, False),
        ("Davao City", 12, False, False),
        ("College of [College/Department]", 12, False, True),
    ]
    for text, size, bold, italic in lines:
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.space_after = Pt(2)
        para.paragraph_format.line_spacing = 1.0
        run = para.add_run(text)
        set_run_font(run, BODY_FONT, size, bold=bold, italic=italic)

    spacer(doc, 30)

    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_after = Pt(4)
    run = para.add_run("HOLYCROSSIANSCRAVE")
    set_run_font(run, BODY_FONT, 28, bold=True, color=MAROON)

    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_after = Pt(4)
    para.paragraph_format.line_spacing = 1.15
    run = para.add_run("A Multi-Vendor Campus Canteen\nPre-Ordering and Pickup System")
    set_run_font(run, BODY_FONT, 16, bold=True, color=DARK)

    spacer(doc, 24)

    intro = [
        "A Project Paper",
        "Presented to the Faculty of the [College/Department]",
        "Holy Cross of Davao College, Inc.",
        "",
        "In Partial Fulfillment of the Requirements for the Course",
        "Data Structures and Algorithms",
    ]
    for text in intro:
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.space_after = Pt(2)
        para.paragraph_format.line_spacing = 1.0
        run = para.add_run(text)
        set_run_font(run, BODY_FONT, 12, bold=(text == "Data Structures and Algorithms"))

    spacer(doc, 26)

    for label, value in (
        ("Submitted by:", "Karla Fe Davin"),
        ("Submitted to:", "[Instructor Name]"),
    ):
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.space_after = Pt(0)
        para.paragraph_format.line_spacing = 1.0
        run = para.add_run(label)
        set_run_font(run, BODY_FONT, 12)
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.space_after = Pt(8)
        para.paragraph_format.line_spacing = 1.0
        run = para.add_run(value)
        set_run_font(run, BODY_FONT, 12)

    spacer(doc, 18)
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = para.add_run("December 2026")
    set_run_font(run, BODY_FONT, 12)


def toc_page(doc, pages):
    para = doc.add_paragraph()
    para.paragraph_format.page_break_before = True
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_before = Pt(0)
    para.paragraph_format.space_after = Pt(18)
    run = para.add_run("TABLE OF CONTENTS")
    set_run_font(run, BODY_FONT, 14, bold=True, color=DARK)
    bottom_border(para, MAROON_HEX, 6, 4)

    for level, title in TOC_ENTRIES:
        para = doc.add_paragraph()
        para.paragraph_format.line_spacing = 1.0
        para.paragraph_format.space_after = Pt(0.5)
        para.paragraph_format.space_before = Pt(3 if level == 1 else 0)
        para.paragraph_format.left_indent = Inches(0 if level == 1 else 0.35)
        para.paragraph_format.tab_stops.add_tab_stop(
            Inches(6.5), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS
        )
        run = para.add_run(title)
        set_run_font(run, BODY_FONT, 10.5, bold=(level == 1), color=DARK)
        run = para.add_run("\t" + str(pages.get(title, "00")))
        set_run_font(run, BODY_FONT, 10.5, bold=(level == 1), color=DARK)


# ---------------------------------------------------------------------------
# I. Introduction
# ---------------------------------------------------------------------------

def section_introduction(doc):
    h1(doc, "I. INTRODUCTION")

    h2(doc, "1.1 Background of the Study")
    body(doc, "Campus life moves quickly, and the short breaks between classes are often the only chance students have to eat. At Holy Cross of Davao College, several food stalls serve the same crowded break periods. Students walk from one stall to another, fall in line, and only at the counter learn that a favorite item is already sold out. Vendors, meanwhile, depend on memory, paper notes, or separate spreadsheets to track sales, and the administration has no single view of who is selling on campus or how orders are progressing.")
    body(doc, "Digital pre-ordering has become common in restaurants and campus canteens because it separates the decision to order from the moment of pickup. A student can browse a menu, compare prices, choose a quantity, and pay at the counter without occupying the line for several minutes. A vendor can see incoming orders, prepare food in a controlled sequence, and keep a record of what was sold. An administrator can review vendor applications and monitor the operation without walking from stall to stall.")
    body(doc, "HolyCrossiansCrave was built around that idea. It is a multi-vendor campus canteen system that lets students pre-order from approved food stalls, lets vendors manage their own menu and orders, and gives administrators oversight of applications, stalls, users, and order activity. The application is written in Python with the Flask web framework and stores its data in a SQLite relational database.")
    body(doc, "The project is also a study in data structures and algorithms. A working canteen system cannot be built from user interface screens alone: it needs a cart that can be updated quickly, a menu that can be searched and sorted, an undo history that behaves predictably, a stock check that is correct under concurrent use, and an order workflow that rejects impossible status changes. Each of these requirements maps to a course topic, and each implementation decision is explained in this paper rather than treated as a detail hidden behind the interface.")

    h2(doc, "1.2 Statement of the Problem")
    body(doc, "The existing canteen process is manual and fragmented. Students waste break time falling in line and still risk choosing an item that is no longer available. Vendors cannot estimate demand in advance, cannot easily review how much they sold across a period, and have no direct channel for administrative coordination. Administrators do not have a consolidated record of approved stalls, pending applications, registered users, and order status.")
    body(doc, "These problems share a common cause: there is no role-aware system that holds catalog, cart, order, stock, and sales data in one place. A simple order form is not enough because students, vendors, and administrators need different permissions and different views of the same data. The system must also protect the integrity of stock and order status when several users act at the same time.")
    body(doc, "This project therefore addresses the question: how can a web-based, multi-vendor canteen system support student pre-ordering, vendor stall management, and administrator oversight while applying appropriate data structures and algorithms for efficient and correct operation?")

    h2(doc, "1.3 Objectives of the Study")
    body(doc, "The general objective of the project is to design, implement, test, and document HolyCrossiansCrave, a role-based campus canteen pre-ordering and pickup system with a working relational database. The specific objectives are:")
    numbered(doc, 1, "To design a normalized SQLite database with primary keys, foreign keys, constraints, indexes, and sample data for users, stalls, products, orders, order items, notifications, messages, and sales records.")
    numbered(doc, 2, "To implement a student interface for browsing stalls, searching and sorting menus, managing a cart with undo, checking out with cash on pickup, viewing receipts, and tracking order status.")
    numbered(doc, 3, "To implement a vendor workspace for submitting a stall application, managing an approved stall and its products, processing orders, confirming cash payment, and recording sales periods.")
    numbered(doc, 4, "To implement an administrator interface for reviewing vendor applications, monitoring stalls and users, filtering accounts, messaging vendors, and supervising orders.")
    numbered(doc, 5, "To apply at least three data structures and at least two major algorithms in meaningful parts of the system, and to explain their purpose and time complexity.")
    numbered(doc, 6, "To validate user input, enforce role-based access and data ownership, handle errors gracefully, and verify the main flows with automated and manual tests.")

    h2(doc, "1.4 Significance of the Study")
    body(doc, "Students benefit from a shorter and more predictable break routine. They can see the available menu, compare prices, add items to a cart, and know the total before reaching the counter. Because stock is checked at checkout, they are less likely to wait for an item that cannot be served.")
    body(doc, "Vendors benefit from a single workspace that shows incoming orders in priority order, keeps product and stock information current, and records paid sales in a tracking period. The sales record replaces loose notes and makes it easier to review performance and coordinate with the administration.")
    body(doc, "Administrators benefit from an overview of the whole operation. Vendor applications can be approved or rejected with a clear record, stalls and users can be reviewed from one place, and order activity can be monitored without collecting reports from each stall.")
    body(doc, "The institution benefits from a demonstration of how a course project can address a real campus process. The system is small enough to run on a laptop, but its design shows how relational data, role-based access, and algorithmic thinking combine in a practical application. Future researchers and student developers can reuse the schema, the order state machine, the cart design, and the testing approach as a starting point for a larger deployment.")

    h2(doc, "1.5 Scope and Limitations")
    body(doc, "The system covers student registration and login, vendor application and administrator approval, a multi-stall catalog, menu search and sorting, a session cart with quantity updates and a bounded undo history, one-stall-per-checkout validation, cash-on-pickup orders, live order status, receipts, in-app notifications, vendor product and stock management, vendor sales periods, and administrator oversight of applicants, stalls, users, and orders. Photo uploads for stall logos and food items are supported for PNG, JPG, JPEG, WEBP, and GIF files up to 5 MB.")
    body(doc, "The system does not process online payments, delivery, rider tracking, SMS or e-mail notifications, or multi-campus tenancy. It uses SQLite rather than a client-server database, and it runs on the Flask development server for demonstration. Search is limited to one stall at a time and uses a linear scan; very large catalogs and order histories would need pagination. Sales periods are closed manually by the vendor, and there is no password-reset or e-mail-verification flow. These limitations are acceptable for a course project and are discussed again in the conclusion.")


# ---------------------------------------------------------------------------
# II. The System
# ---------------------------------------------------------------------------

def section_system(doc):
    h1(doc, "II. THE SYSTEM")

    h2(doc, "2.1 System Overview")
    body(doc, "HolyCrossiansCrave is a server-rendered web application. A user opens the site in a browser, logs in, and is routed to the workspace that matches the account role. Students see the food catalog; vendors see their stall, products, orders, and sales; administrators see the operational dashboard. All three roles use the same visual shell and the same database, but the navigation, actions, and permissions differ.")
    body(doc, "The core transaction begins when a student adds food to a cart and checks out. The system validates that every item belongs to one stall, that each product is active, and that the requested quantity is still in stock. It then creates the order header and line items, deducts stock with guarded updates, and writes notifications for the student and the stall vendor in one database transaction. The vendor accepts the order, marks it ready, confirms cash payment at pickup, and completes it. Each transition is checked against an allowed-transition table, and the student sees the status change in the order timeline.")
    body(doc, "A vendor cannot begin selling until an administrator approves the application. Registration stores the requested stall name and description with a pending status. Approval either claims an existing stall with the same name or creates a new stall, then links the vendor account to it. This rule keeps unapproved accounts out of the catalog while allowing a vendor to prepare a stall identity before going live.")
    add_table(
        doc,
        "2.1",
        "Role capabilities and access limits",
        ["Role", "Account creation", "Main capabilities", "Access limits"],
        [
            [
                "Student",
                "Self-registration; approved immediately",
                "Browse stalls; search and sort menus; manage a cart with undo; check out; view receipts, orders, and notifications; cancel a pending order",
                "Cannot open vendor or administrator pages; one stall per checkout; only own orders and cart",
            ],
            [
                "Vendor",
                "Application with stall name and description; administrator approval required",
                "Manage stall profile, logo, products, stock, and photos; process orders; confirm cash payment; track sales periods; read admin messages",
                "Pending vendors see a waiting page; only own stall data; cannot edit another stall or another vendor's order",
            ],
            [
                "Administrator",
                "Seeded account for evaluation",
                "View operational dashboard; approve or reject applicants; review stalls read-only; filter users; monitor orders; message vendors",
                "Stall information is read-only; no product CRUD; cannot add users from the admin pages",
            ],
        ],
        [0.85, 1.45, 2.55, 1.65],
        font_size=8.5,
    )

    h2(doc, "2.2 System Architecture")
    body(doc, "The application follows a three-tier architecture. The presentation tier is the browser, which receives HTML rendered by Jinja templates and styled by a single responsive stylesheet. The application tier is Flask, organized into blueprints for authentication, student, vendor, and administrator features, with shared business logic in a services module. The data tier is SQLite, with a schema file that defines tables, constraints, and indexes, plus a static uploads folder for images.")
    add_figure(doc, "architecture.jpg", "2.1", "Three-tier architecture of HolyCrossiansCrave.", width=5.0)
    body(doc, "The application factory in app.py creates the Flask instance, loads configuration from environment variables with safe defaults, registers the blueprints, installs template filters and error handlers, and initializes the database on first run. A before-request hook loads the logged-in user from the session into Flask's request-local g object, so every route and template can check the current role without repeating a query.")
    body(doc, "Routes are intentionally thin. They read request parameters, call a shared service or query, and render a template or redirect. Checkout, order transitions, payment, and sales aggregation live in services.py because they must behave the same way whether they are triggered by a student, a vendor, or an administrator. This separation also makes the business rules easier to test directly and prevents one blueprint from silently diverging from another.")
    body(doc, "The request flow for a typical page is straightforward: the browser sends an HTTP request; the before-request hook resolves the session user; the route checks role and ownership; the route queries SQLite or calls a service; the template renders the result with the shared header, flash messages, and footer; and the response returns to the browser. A form submission follows the same path, then redirects after a successful write so that refreshing the page does not repeat the action.")

    h2(doc, "2.3 Users and Roles")
    body(doc, "Students are the primary customers. A student account is created through the public registration form and is approved immediately. Students can browse the catalog, search within a stall, sort by name or price, add products to a cart, change quantities, undo the last cart action, and check out. They can see the status of their orders, open a receipt, read notifications, and cancel an order while it is still pending.")
    body(doc, "Vendors are business users attached to one stall. A vendor registers by choosing the vendor role and supplying a stall name and a short description of at most 200 characters. The account starts in the pending state and is redirected to a waiting page until an administrator approves it. After approval, the vendor can edit the stall profile and logo, create and update products, adjust stock, upload food photos, accept and process orders, confirm cash payment, and close a sales period into history.")
    body(doc, "Administrators supervise the platform. They see counts of students, vendors, active products, pending applicants, and orders by status, plus low-stock alerts. They approve or reject vendor applications, review a read-only stall directory, filter users by role, send messages to vendors, and monitor or override orders. Administrator pages deliberately do not expose product editing; the vendor remains responsible for the stall's menu.")

    h2(doc, "2.4 Core Features")
    h3(doc, "2.4.1 Student ordering workflow")
    body(doc, "The student experience starts at a landing page that highlights open stalls and the cash-on-pickup policy. The stall directory lists approved and available stalls with logos, descriptions, and product counts. Inside a stall, the menu can be filtered by a substring or an exact product name and sorted by name, price ascending, or price descending. Each product card shows the price, remaining stock, and an add-to-cart form.")
    body(doc, "The cart is stored in the server-side session and keyed by product ID. A student can change a quantity, remove a line, clear the cart, or undo the most recent change. The cart is limited to one stall per checkout so that the kitchen can prepare the food together. Checkout re-validates every line against the current database, not the catalog page the student saw earlier, and rejects the order if a product became inactive or the requested quantity exceeds stock.")
    body(doc, "After checkout, the student receives an order number in the form CE-YYYYMMDD-NNNN, a receipt, and a status timeline. The order begins as PENDING and UNPAID. As the vendor processes it, the student sees PREPARING and READY, then COMPLETED after cash is confirmed. Notifications are written at each step, and a pending order can still be cancelled by the student, which restores the deducted stock.")
    h3(doc, "2.4.2 Vendor workspace")
    body(doc, "The vendor dashboard summarizes the current sales period, order counts, low stock, and recent activity. The products page supports creating, editing, deactivating, and deleting products, with optional photo uploads. The orders page shows the stall's orders with pending work first and then oldest-first within each status group. The order detail page presents the items, student details, payment state, and only the actions allowed by the state machine.")
    body(doc, "Cash is confirmed at pickup. Confirming payment marks the order PAID, adds the order's items to the open sales period, groups repeated product names, and updates the period totals. The vendor can then complete the order. The sales page shows the open period and its product breakdown; New Record closes the period, freezes its totals, and opens a new zeroed period. Closed records remain available in Sales History.")
    h3(doc, "2.4.3 Administrator oversight")
    body(doc, "The administrator dashboard is an operational summary rather than a selling interface. It shows registered students and vendors, active products, pending applicants, order counts by status, low-stock items, and the latest orders. The Applicants page lists only pending vendor applications with the requested stall name, description, and application date. Approving an application creates or claims the stall and links the vendor; rejecting it leaves the applicant unapproved.")
    body(doc, "The Stalls page is a read-only directory with vendor contact details and product counts. The Users page supports All users, Student users, and Vendor users filters. The order monitor lets an administrator see any order and perform the same valid transitions as a vendor when intervention is needed. Administrators can also send a message to the approved vendor of a stall, which appears in the vendor's Messages page.")
    h3(doc, "2.4.4 Cross-cutting features")
    body(doc, "All roles share consistent validation, flash messages, status badges, empty states, and error pages. Uploads are restricted to safe image extensions and a 5 MB request limit. Destructive actions use POST forms, not links. Passwords are hashed, sessions are HTTP-only with SameSite=Lax, and role checks return HTTP 403 rather than exposing another role's page. The layout adapts from a wide desktop down to a phone-width viewport without horizontal scrolling.")

    h2(doc, "2.5 Data Structures")
    body(doc, "The system uses four course data structures in places where they change the behavior or cost of an operation. The goal is not to use every structure in the syllabus, but to choose a structure that fits the access pattern and to be able to explain why.")
    add_table(
        doc,
        "2.2",
        "Data structures used in the system",
        ["Structure", "Implementation", "Where it is used", "Expected cost"],
        [
            [
                "Hash table / dictionary",
                "Python dict with string or integer keys",
                "Session cart {product_id: quantity}; checkout product map {id: row}; cart line lookup map",
                "Average O(1) lookup, insert, and update; O(k) to build a map of k lines",
            ],
            [
                "List / dynamic array",
                "Python list and SQLite row lists",
                "Catalog products; cart lines; order items; notifications; undo snapshots",
                "O(n) traversal; O(1) amortized append; O(n) extra space for a sorted copy",
            ],
            [
                "Stack (LIFO)",
                "Python list used with append and pop; capped at 25 snapshots",
                "Cart undo history in cart_utils.py",
                "O(1) push and pop; O(25) bounded memory per session",
            ],
            [
                "Set",
                "Python set and SQL CHECK constraints",
                "Allowed order transitions; allowed upload extensions; allowed sort keys",
                "Average O(1) membership tests; duplicates are impossible",
            ],
        ],
        [1.15, 1.55, 2.2, 1.6],
        font_size=8.5,
    )
    h3(doc, "2.5.1 Hash table for the cart and lookup maps")
    body(doc, "The cart is a dictionary whose keys are product IDs and whose values are quantities. Reading a line, changing a quantity, or removing an item is a direct key lookup rather than a scan through a list. The same idea appears during checkout, where the selected product rows are converted into a dictionary keyed by product ID, and in cart rendering, where one SQL IN query returns all products and a lookup map resolves each cart entry. This turns a possible k separate queries into one query plus O(k) dictionary work.")
    h3(doc, "2.5.2 List for ordered collections")
    body(doc, "Lists preserve the order of catalog rows, cart lines, order items, notifications, and undo snapshots. They are the natural result of a SQL query and the natural input to sorting and template iteration. A list is also the right choice for the undo history because the operations are append and pop at the end, which are O(1) amortized.")
    h3(doc, "2.5.3 Stack for undo")
    body(doc, "Every successful cart change pushes a snapshot of the previous stall ID and item map onto an undo stack. Undo pops the most recent snapshot and restores it. This is last-in-first-out behavior by definition: the most recent change is the first one that should be reversed. The stack is capped at 25 snapshots so that a long browsing session cannot grow memory without limit.")
    h3(doc, "2.5.4 Set for membership rules")
    body(doc, "The allowed order transitions are stored as a dictionary of sets, and upload extensions and sort keys are also sets. A membership test such as “is PREPARING reachable from PENDING?” or “is this file extension allowed?” is average O(1) and reads clearly in code. A set also makes duplicate entries impossible, which is useful for rules that should have exactly one canonical list.")
    body(doc, "More elaborate structures were considered and rejected for this scale. A heap could implement the vendor priority queue in memory, but it would have to be synchronized with SQLite; the database already sorts the filtered rows efficiently. A balanced tree could index product names, but each stall has only tens of products and SQLite already supports indexed filters. The chosen structures keep the code small while still demonstrating the right complexity trade-offs.")

    h2(doc, "2.6 Algorithms")
    body(doc, "Four major algorithms and three supporting procedures carry most of the system's logic. Each is described with its input, process, output, and complexity.")
    add_table(
        doc,
        "2.3",
        "Algorithm summary",
        ["Algorithm", "Where", "Time", "Space", "Purpose"],
        [
            ["Linear search", "student.stall_detail", "O(n)", "O(1) extra", "Filter a stall menu by substring or exact name"],
            ["Comparison sort (Timsort)", "student.stall_detail", "O(n log n) worst; O(n) best", "O(n)", "Sort by name, price ascending, or price descending"],
            ["Priority ordering", "vendor.orders (SQL)", "O(n log n)", "O(n)", "Pending orders first, then FIFO within each group"],
            ["State machine", "services.change_order_status", "O(1) transition; O(i) cancellation", "O(1)", "Reject impossible status changes and enforce payment rules"],
            ["Atomic checkout", "services.place_order", "O(k) for k cart lines", "O(k)", "Validate, create order, deduct stock, notify in one transaction"],
            ["Sales aggregation", "services.record_paid_sale", "O(m) for m product names", "O(m)", "Group paid items and update period totals"],
        ],
        [1.35, 1.5, 1.25, 0.75, 1.65],
        font_size=8.5,
    )

    h3(doc, "2.6.1 Menu search")
    body(doc, "Search is a linear scan over the active products of one stall. In substring mode, the query and each product name are case-folded and the system tests whether the query appears anywhere in the name. In exact mode, it compares the full case-folded names. The output is the filtered list plus a label that tells the user which mode was used.")
    add_code(
        doc,
        "2.1",
        "Linear search pseudocode",
        [
            "INPUT    products[1..n], query, exact",
            "OUTPUT   matches[1..m]",
            "",
            "matches <- empty list",
            "needle  <- lowercase(query)",
            "FOR each product IN products DO",
            "    name <- lowercase(product.name)",
            "    IF exact AND name = needle THEN append product TO matches",
            "    ELSE IF NOT exact AND needle is a substring of name THEN",
            "        append product TO matches",
            "    END IF",
            "END FOR",
            "RETURN matches",
        ],
    )
    body(doc, "The loop inspects every product once, so the time complexity is O(n) for n products in the stall, with an additional factor for the length of each name during case folding. The space complexity is O(m) for the result list. Linear search is appropriate because the catalog is already narrowed to one stall by SQL, so n is small and a separate search index would add complexity without a practical gain.")

    h3(doc, "2.6.2 Menu sorting")
    body(doc, "After filtering, the list is sorted with Python's sorted() function and a key function. Name sorting uses the case-folded name. Price sorting uses the tuple (price, case-folded name) so that products with the same price are ordered alphabetically, and descending price uses reverse=True. The result is a new list, leaving the original order untouched.")
    add_code(
        doc,
        "2.2",
        "Comparison sort with composite keys",
        [
            "INPUT    products[1..n], sort_key",
            "OUTPUT   ordered[1..n]",
            "",
            "IF sort_key = 'price_asc' THEN",
            "    ordered <- sorted(products, key = (price, lowercase(name)))",
            "ELSE IF sort_key = 'price_desc' THEN",
            "    ordered <- sorted(products, key = (price, lowercase(name)), reverse = true)",
            "ELSE",
            "    ordered <- sorted(products, key = lowercase(name))",
            "END IF",
            "RETURN ordered",
        ],
    )
    body(doc, "Python's Timsort has an O(n log n) worst case, O(n) best case on already-sorted input, and O(n) auxiliary space for the sorted copy. The sort is stable, so equal keys keep their relative order. The system uses a comparison sort because the menu is small, the order must be predictable, and multiple keys can be supported without another database round trip.")

    h3(doc, "2.6.3 Priority order queue")
    body(doc, "Vendors need to see new pending orders before older work that is already in progress, while orders inside the same status group should be handled first-in-first-out. The vendor orders query expresses this directly in SQL: a CASE expression maps PENDING to 0 and every other status to 1, then the query orders by that rank, created_at ascending, and id ascending.")
    add_code(
        doc,
        "2.3",
        "Priority ordering in the vendor order query",
        [
            "SELECT o.*, u.name AS student_name,",
            "       (SELECT COALESCE(SUM(quantity), 0)",
            "        FROM order_items WHERE order_id = o.id) AS item_count",
            "FROM orders o",
            "JOIN users u ON u.id = o.student_id",
            "WHERE o.stall_id = ?",
            "ORDER BY CASE WHEN o.status = 'PENDING' THEN 0 ELSE 1 END,",
            "         o.created_at ASC, o.id ASC;",
        ],
    )
    body(doc, "The database sorts the filtered rows, so the cost is dominated by an O(n log n) sort for n matching orders. Indexes on (stall_id, status) and created_at reduce the rows that must be read. The CASE expression can prevent a pure index-order scan, but the result set per stall is small. This is a practical priority queue: pending work first, then FIFO, with no separate in-memory heap to keep synchronized.")

    h3(doc, "2.6.4 Order status state machine")
    body(doc, "Order status is a finite state machine. PENDING can move to PREPARING or CANCELLED; PREPARING can move to READY or CANCELLED; READY can move to COMPLETED; COMPLETED and CANCELLED are terminal. A transition is accepted only if the requested status is in the set attached to the current status, the actor is authorized, and, for completion, the order is already PAID.")
    add_code(
        doc,
        "2.4",
        "Allowed transitions and the core check",
        [
            "VALID_TRANSITIONS = {",
            "    'PENDING':    {'PREPARING', 'CANCELLED'},",
            "    'PREPARING':  {'READY', 'CANCELLED'},",
            "    'READY':      {'COMPLETED'},",
            "    'COMPLETED':  set(),",
            "    'CANCELLED':  set(),",
            "}",
            "",
            "_authorize_order(order, actor_role, stall_id, student_id)",
            "",
            "IF new_status NOT IN VALID_TRANSITIONS.get(order.status, set()) THEN",
            "    RAISE OrderError('Order cannot move from ...')",
            "END IF",
            "IF new_status = 'COMPLETED' AND order.payment_status <> 'PAID' THEN",
            "    RAISE OrderError('Confirm cash payment before completing the order.')",
            "END IF",
        ],
    )
    body(doc, "The transition check is a set membership test, so it is O(1). Cancellation also restores stock for every order item, which is O(i) for i items. The state machine prevents impossible states such as COMPLETED to PENDING, keeps student, vendor, and administrator behavior consistent, and gives the interface a reliable source for which buttons to show.")

    h3(doc, "2.6.5 Supporting algorithms")
    body(doc, "Checkout is an O(k) procedure for k cart lines: it validates the stall, builds a product map, checks each line, inserts the order and snapshots, deducts stock with guarded updates, and writes notifications. Sales aggregation groups an order's items by product name and upserts each group into the open period, which is O(m) for m distinct names. Cart rendering uses one IN query and a dictionary lookup, also O(k). Each of these is linear in the size of the input that actually matters, and each is wrapped in a transaction when it writes.")

    h2(doc, "2.7 Database Design")
    body(doc, "The database is SQLite and is created from schema.sql by the init-db command. It has nine tables: users, stalls, products, orders, order_items, notifications, messages, sales_periods, and sales_period_items. The simplified entity-relationship diagram below shows the relationships; the full diagram with every column is in docs/architecture.md.")
    add_figure(doc, "erd-simple.jpg", "2.2", "Entity-relationship diagram of the nine tables (simplified).", width=6.4)
    add_table(
        doc,
        "2.4",
        "Database tables and their roles",
        ["Table", "Purpose", "Key fields and relationships"],
        [
            ["users", "Students, vendors, and administrators", "id PK; email UNIQUE; password_hash; role; stall_id FK; approval_status"],
            ["stalls", "Food stalls", "id PK; name UNIQUE; description; image; is_available"],
            ["products", "Menu items per stall", "id PK; stall_id FK; name; price; stock; is_active"],
            ["orders", "Order header per student and stall", "id PK; order_number UNIQUE; student_id FK; stall_id FK; total; status; payment_status"],
            ["order_items", "Line snapshots with name and unit price", "id PK; order_id FK; product_id FK (nullable); product_name; quantity; subtotal"],
            ["notifications", "In-app messages", "id PK; user_id FK; order_id FK; message; is_read"],
            ["messages", "Administrator-to-vendor messages", "id PK; vendor_id FK; admin_id FK; body; is_read"],
            ["sales_periods", "Open and closed sales records per stall", "id PK; stall_id FK; status; total_collected; total_items"],
            ["sales_period_items", "Per-product totals inside a period", "id PK; period_id FK; product_name; sale_count; quantity; total"],
        ],
        [1.05, 1.65, 3.8],
        font_size=8.5,
    )
    body(doc, "Every table has a primary key, and foreign keys use explicit delete behavior. Users, stalls, products, orders, and notifications use RESTRICT or CASCADE where history must be protected or dependent rows must be removed. Order items store a snapshot of the product name and unit price, so editing or deactivating a product later does not change an old receipt. Stalls with order history cannot be deleted, which protects past transactions.")
    body(doc, "CHECK constraints restrict roles, statuses, payment states, booleans, prices, and quantities. Unique constraints protect e-mails, stall names, order numbers, and the pair (period_id, product_name). A partial unique index guarantees at most one OPEN sales period per stall. Indexes support the common access paths: products by stall, orders by student, orders by stall and status, unread notifications, and unread messages.")
    body(doc, "Checkout uses BEGIN IMMEDIATE and a guarded UPDATE that deducts stock only when the current stock is at least the requested quantity. If any line fails, the transaction rolls back, so a partial order cannot be created. The same discipline is used for status changes, payment, and sales aggregation: related writes happen together or not at all.")

    h2(doc, "2.8 Order Lifecycle and Sales Tracking")
    body(doc, "The order lifecycle is deliberately small and explicit. Table 2.5 lists each status, its meaning, the allowed next statuses, and who may perform the move. Figure 2.3 shows the same rules as a state diagram.")
    add_figure(doc, "order-state-simple.jpg", "2.3", "Order status state machine.", width=4.2)
    add_table(
        doc,
        "2.5",
        "Order statuses and transition permissions",
        ["Status", "Meaning", "Allowed next", "Who can move it"],
        [
            ["PENDING", "Order placed; stock already reserved", "PREPARING, CANCELLED", "Vendor or admin accepts; student, vendor, or admin cancels"],
            ["PREPARING", "Vendor accepted and is preparing food", "READY, CANCELLED", "Vendor or admin"],
            ["READY", "Packed and waiting for pickup and cash", "COMPLETED (only when PAID)", "Vendor or admin"],
            ["COMPLETED", "Picked up and paid; terminal", "None", "Vendor or admin"],
            ["CANCELLED", "Cancelled; stock restored; terminal", "None", "Student while PENDING; vendor or admin"],
        ],
        [1.0, 2.15, 1.5, 1.85],
        font_size=8.5,
    )
    body(doc, "Payment is a separate state: UNPAID becomes PAID when the vendor confirms cash at pickup. READY is the earliest point at which payment can be recorded, and COMPLETED requires PAID. A cancelled order cannot be paid. These rules prevent a completed order from existing without a recorded payment and prevent cash from being collected for food that was never handed over.")
    body(doc, "Sales tracking uses a second small lifecycle. Each stall has one OPEN period. Paid orders add their item totals to that period, with repeated product names merged by an upsert. New Record closes the open period, sets ended_at, and inserts a fresh zeroed period. Closed periods are immutable in the interface and appear under Sales History, so the vendor can review earlier records without changing them.")
    body(doc, "The partial unique index on sales_periods(stall_id) WHERE status = 'OPEN' is the database-level guarantee that a stall cannot accidentally have two open periods. The aggregation and the order payment update happen in the same transaction, so the dashboard total and the item breakdown cannot disagree.")

    h2(doc, "2.9 System Flowchart")
    add_figure(doc, "system-flowchart.jpg", "2.4", "System flowchart: login, role routing, student, vendor, and administrator paths. The runnable Flowgorithm version is in docs/flowcharts.", width=5.0)

    h2(doc, "2.10 Validation, Security, and Error Handling")
    body(doc, "Validation happens on both the client and the server. Required fields, e-mail format, password length and confirmation, stall name, and the 200-character stall description are checked in the registration route. Product prices and stock must be non-negative, quantities must be at least one, and checkout rejects a quantity above the current stock. Client-side attributes improve the experience, but the server never trusts them.")
    body(doc, "Authorization is enforced with a role_required decorator and ownership checks. A student who requests an administrator URL receives HTTP 403. A vendor who requests another stall's order receives HTTP 404, which avoids confirming that the order exists. Vendors can only modify their own stall, products, photos, orders, and sales periods. Students can only view their own orders and receipts. Destructive actions are submitted with POST forms.")
    body(doc, "Passwords are hashed with Werkzeug's generate_password_hash and verified with check_password_hash. Plain-text passwords are never stored. Login returns a generic “Incorrect email or password” message so that the response does not reveal whether an e-mail is registered. Sessions are HTTP-only with SameSite=Lax, and the session is cleared on login and logout to prevent fixation.")
    body(doc, "Database integrity is part of validation. CHECK constraints reject invalid roles, statuses, payment states, prices, and quantities. Unique constraints protect e-mails, stall names, and order numbers. Foreign keys protect relationships. Checkout uses a guarded stock update inside a transaction, and cancellation restores stock in the same transaction as the status change. Uploads are restricted to PNG, JPG, JPEG, WEBP, and GIF, with a 5 MB request limit; SVG is rejected.")
    body(doc, "User-facing errors are written as short, actionable messages. A failed login says what to check; a stock failure names the product and the remaining quantity; an invalid transition explains the current and requested status. The application also provides branded 403, 404, and 500 pages instead of raw stack traces. These details matter because a canteen system is used under time pressure, and an unclear error costs another minute of the break.")

    h2(doc, "2.11 Testing Results")
    body(doc, "The automated suite is tests/test_app.py and is run with the unittest discovery command. Each integration test receives a fresh temporary SQLite database seeded with the catalog, the administrator, five approved vendors, and one open sales period per stall. The suite contains 28 test methods that exercise 57 matrix cases marked as normal (N), boundary (B), or invalid/unauthorized (I). At the time of writing, all 28 tests pass.")
    add_table(
        doc,
        "2.6",
        "Automated test coverage by area",
        ["Area", "What is verified", "Matrix cases"],
        [
            ["Authentication and approval", "Login for all roles, invalid password, student and vendor registration, duplicate e-mail, description boundaries, pending gating, approval, role enforcement, vendor isolation", "13"],
            ["Catalog and cart", "Stall catalog, exact search, empty search, add/update/undo/remove, one-stall rule, stock limit", "6"],
            ["Checkout and inventory", "Empty cart, successful checkout, stock deduction, stale stock, cancellation and restoration, receipt ownership", "7"],
            ["Vendor workflow and sales", "Order visibility, payment-before-completion, status transitions, payment, dashboard totals, product CRUD, negative values, cross-stall edits, period accumulation and New Record", "14"],
            ["Administrator", "Applicants, read-only stalls, removed routes, dashboard, user filters, messaging, stall deletion guards, removed categories", "12"],
            ["Photos", "Stall logo, product photo, photo removal, cross-stall upload, unsupported file type", "5"],
        ],
        [1.5, 4.15, 0.85],
        font_size=8.5,
    )
    body(doc, "Manual browser verification covered desktop, laptop, tablet, and phone widths. The checks included layout overflow, image loading, the mobile navigation toggle, flash messages, password visibility, the vendor-only registration fields, the pending-vendor waiting page, the administrator badge, and the sales period reset. No console errors were observed in the final pass. Appendix A lists the full test matrix.")
    body(doc, "The tests are valuable beyond their pass count because they encode the business rules that are easy to break during a redesign. Examples include “cannot complete before payment,” “cannot add from a second stall,” “cannot view another stall's order,” “cannot delete a stall with history,” and “one open sales period per stall.” When a future change touches one of these rules, the test suite fails quickly instead of relying on a manual demo.")

    h2(doc, "2.12 Running the System")
    body(doc, "The project requires Python 3.10 or newer. The repository includes requirements.txt and a virtual environment during development. The following commands create the environment, install dependencies, initialize the database with sample data, and start the development server:")
    add_code(
        doc,
        "2.5",
        "Local setup and run commands",
        [
            "python3 -m venv .venv",
            "source .venv/bin/activate",
            "pip install -r requirements.txt",
            "",
            "flask --app app init-db",
            "flask --app app run --debug --port 5055",
        ],
    )
    body(doc, "After the server starts, open http://127.0.0.1:5055. A student account can be created through the registration page. The seeded administrator and vendor accounts are listed in Table 2.7 for evaluation. The database can be reset at any time with the init-db command; this recreates the schema and sample data.")
    add_table(
        doc,
        "2.7",
        "Seeded accounts for evaluation",
        ["Role", "Name", "Email", "Password", "Stall"],
        [
            ["Administrator", "HolyCrossiansCrave Admin", "admin@holycrossianscrave.test", "Admin123!", "—"],
            ["Vendor", "Mara Lim", "siomai@holycrossianscrave.test", "Siomai123!", "Siomai Stall"],
            ["Vendor", "Liza Reyes", "freshsips@holycrossianscrave.test", "FreshSips123!", "Fresh Sips"],
            ["Vendor", "Ben Tan", "waffle@holycrossianscrave.test", "Waffle123!", "Waffle"],
            ["Vendor", "Paolo Cruz", "potato@holycrossianscrave.test", "Potato123!", "Potato Corner"],
            ["Vendor", "Ana Gomez", "chicken@holycrossianscrave.test", "Chicken123!", "Chicken"],
        ],
        [0.8, 1.5, 2.15, 1.1, 0.9],
        font_size=8,
    )
    body(doc, "The automated tests run with the following command. The suite takes about 16 seconds on the development machine.")
    add_code(
        doc,
        "2.6",
        "Running the automated tests",
        [
            ".venv/bin/python -m unittest discover -s tests -v",
        ],
    )


# ---------------------------------------------------------------------------
# III. GUI
# ---------------------------------------------------------------------------

def section_gui(doc):
    h1(doc, "III. GRAPHICAL USER INTERFACE")

    h2(doc, "3.1 Design Direction")
    body(doc, "The interface uses a maroon and deep-red palette drawn from the Holy Cross of Davao College identity, with blue, cream, and white as secondary colors. Headings use a serif display face, while body text and controls use a clean sans-serif. Cards, soft shadows, rounded corners, and generous spacing keep dense data readable without making the application look like a generic dashboard.")
    body(doc, "The login page was redesigned around a centered split card placed on a food-table photograph. The left side carries the HolyCrossiansCrave identity, a short value statement, and the main benefits; the right side carries the form. The HCDC seal and the product logo are visible, the password field has a show/hide control, and no demo credentials are printed on the page. The same maroon food-table background is reused behind every signed-in page, which gives the student, vendor, and administrator workspaces a consistent sense of place.")
    body(doc, "The layout is responsive. The navigation collapses into a toggle on narrow screens, grids reduce their column count, tables become horizontally scrollable where necessary, and form controls keep a comfortable touch target. Focus states are visible, labels are associated with inputs, and status is never communicated by color alone: badges also carry text such as Pending, Ready, or Paid.")

    h2(doc, "3.2 Authentication Screens")
    body(doc, "The login screen is the first point of contact. It presents the campus brand, a short explanation of the service, and a single form with e-mail and password. The form supports a safe next destination after login, shows a flash message for invalid credentials, and routes the user to the correct dashboard based on role. A pending vendor is sent to the waiting page instead of the vendor workspace.")
    add_figure(doc, "01-login.jpg", "3.1", "Login page with the centered split card on the food-table background.", width=6.2)
    body(doc, "The registration screen separates student and vendor sign-up with a role selector. Choosing Student shows the basic account fields; choosing Vendor reveals the stall name and stall description fields and explains that an administrator must approve the application. Validation messages appear in context, and the form preserves what the user typed so that a single mistake does not require re-entering everything.")
    add_figure(doc, "02-register.jpg", "3.2", "Registration page with role selection and vendor-only stall fields.", width=6.2)

    h2(doc, "3.3 Student Interface")
    body(doc, "The student landing page summarizes the service and surfaces the two primary actions: browse stalls and view orders. It also shows the number of open stalls, menu items, and the cash-on-pickup policy. The same page reinforces the one-stall-per-checkout rule before the student starts shopping.")
    add_figure(doc, "03-student-home.jpg", "3.3", "Student landing page with the primary actions and catalog summary.", width=6.2)
    body(doc, "The stall directory lists approved, available stalls with a logo, description, product count, and availability badge. Selecting a stall opens its menu. The directory is the student's map of the canteen: it shows what is open now and what each stall offers without requiring a walk through the building.")
    add_figure(doc, "04-stalls.jpg", "3.4", "Stall directory with open/closed badges and product counts.", width=6.2)
    body(doc, "The stall menu shows the stall header, search field, exact-name toggle, sort selector, and product cards. Each card displays the product name, description, price, remaining stock, quantity input, and Add button. The search mode label (“substring match,” “exact name match,” or “all products”) tells the student what the current result set represents.")
    add_figure(doc, "05-stall-menu.jpg", "3.5", "Stall menu with search, sorting, stock, and add-to-cart controls.", width=6.2)
    body(doc, "The cart page groups lines by stall, shows the unit price and subtotal for each line, and provides quantity update, remove, clear, and undo actions. The undo history is a stack: the most recent change is reversed first. The page also warns when the cart is empty or when an item is no longer available.")
    add_figure(doc, "06-cart.jpg", "3.6", "Cart with quantity controls, subtotal, and undo.", width=6.2)
    body(doc, "Checkout presents the item summary, the cash-on-pickup payment method, a stock verification indicator, and the amount due. The Place order button is the only write action on the page. If stock changed since the cart was built, the page sends the student back to the cart with a clear message instead of creating a partial order.")
    add_figure(doc, "07-checkout.jpg", "3.7", "Checkout with cash on pickup and stock verification.", width=6.2)
    body(doc, "The order detail page is the student's receipt and tracker. It shows the order number, timestamp, status, payment state, items, total, and a four-step timeline: Pending, Preparing, Ready, and Completed. A pending order can be cancelled from this page; cancellation restores stock and notifies the vendor.")
    add_figure(doc, "08-order-detail.jpg", "3.8", "Order detail with status timeline, receipt, and cancel action.", width=6.2)
    body(doc, "The orders page lists the student's order history with status and total, and links each row to its detail page. It is the place to return to after a break, especially when an order was placed earlier and the student wants to confirm whether it is ready.")
    add_figure(doc, "09-orders.jpg", "3.9", "Student order history.", width=6.2)

    h2(doc, "3.4 Vendor Interface")
    body(doc, "A newly registered vendor sees a waiting page that explains the approval requirement and shows the requested stall details. The page does not expose the vendor workspace until an administrator approves the application. This prevents an unapproved account from creating products or receiving orders.")
    add_figure(doc, "10-vendor-pending.jpg", "3.10", "Pending vendor waiting page.", width=6.2)
    body(doc, "The vendor dashboard summarizes the open sales period, money collected, items sold, order counts, low stock, and recent orders. It is designed as a morning check: the vendor can see what needs attention before opening the stall and what has already been sold during the current period.")
    add_figure(doc, "15-vendor-dashboard.jpg", "3.11", "Vendor dashboard with current-period sales and recent orders.", width=6.2)
    body(doc, "The vendor order detail page shows the items to prepare, the student's details, the workflow progress, and only the actions allowed by the state machine. A pending order offers Accept and start preparing or Cancel. A ready order offers Confirm cash payment and, after payment, Complete order. The payment amount is displayed prominently so the vendor can collect the exact cash.")
    add_figure(doc, "16-vendor-order.jpg", "3.12", "Vendor order detail with workflow progress and role-appropriate actions.", width=6.2)
    body(doc, "The sales page shows the open period, total collected, total items, and a product-by-product breakdown with the number of sales, quantity sold, and total value. New Record closes the period and starts a new one. Sales History keeps the closed records, which gives the vendor a simple but durable sales log without a separate spreadsheet.")
    add_figure(doc, "17-vendor-sales.jpg", "3.13", "Sales tracking with the open period and product breakdown.", width=6.2)

    h2(doc, "3.5 Administrator Interface")
    body(doc, "The administrator dashboard is the operational overview. It shows counts of students and vendors, active products, pending applicants, orders by status, low-stock items, and the latest orders. The Review applicants and Monitor orders buttons lead to the two most common administrative tasks.")
    add_figure(doc, "11-admin-dashboard.jpg", "3.14", "Administrator dashboard with counts, workflow, and stock watch.", width=6.2)
    body(doc, "The Applicants page lists only pending vendor applications. Each card shows the applicant, e-mail, requested stall name, requested description, application date, and Approve/Reject buttons. Approval creates or claims the stall and links the vendor; rejection leaves the account unapproved. The pending count is also shown as a badge in the navigation bar.")
    add_figure(doc, "12-admin-applicants.jpg", "3.15", "Vendor applicants page with requested stall details and decisions.", width=6.2)
    body(doc, "The Stalls page is a read-only directory. It lists each stall, its approved vendor, contact details, product count, and availability. The detail page shows the vendor's products and a message form but no product editing controls, because menu ownership belongs to the vendor.")
    add_figure(doc, "13-admin-stalls.jpg", "3.16", "Administrator stall directory.", width=6.2)
    body(doc, "The Users page supports All users, Student users, and Vendor users filters. It shows each account's role, approval state, stall assignment, and registration date. The page is intentionally read-only: administrator accounts are not created from this screen, and vendor details are managed by the vendor.")
    add_figure(doc, "14-admin-users.jpg", "3.17", "User list with role filters.", width=6.2)

    h2(doc, "3.6 Responsive Layout and Feedback")
    body(doc, "At phone width, the header collapses to the logo and a menu button, the hero and form stack vertically, cards become single-column, and tables scroll inside their containers. The login card remains usable without zooming, and the student home keeps the primary actions above the fold. Figure 3.18 shows the login and student home at a 390-pixel viewport.")
    add_side_by_side_figures(
        doc,
        "18-mobile-login.jpg",
        "19-mobile-stalls.jpg",
        "3.18",
        "Responsive layout at 390 px: login (left) and student home (right).",
    )
    body(doc, "Feedback is consistent across roles. Successful actions produce a dismissible blue flash message, warnings and errors use distinct colors and icons, and status badges combine color with text. Empty states explain the next step instead of showing a blank table. Validation messages sit near the field or at the top of the form, and destructive actions are visually secondary but clearly labeled. The 403, 404, and 500 pages use the same shell and offer a way back to a safe page.")


# ---------------------------------------------------------------------------
# IV. Code
# ---------------------------------------------------------------------------

def section_code(doc):
    h1(doc, "IV. CODE")
    body(doc, "The complete source code is submitted with the project. This section presents the files and excerpts that best explain the architecture and the data structures and algorithms discussed earlier. Comments and blank lines are sometimes removed to keep a listing focused; the repository contains the full versions.")

    h2(doc, "4.1 Project Structure")
    add_code(
        doc,
        "4.1",
        "Top-level project structure",
        [
            "Default Project/",
            "├── app.py                 # Application factory, configuration, filters, error pages",
            "├── auth.py                # Register, login, logout, session user loading",
            "├── student.py             # Catalog, search/sort, cart, checkout, orders, receipts",
            "├── vendor.py              # Stall profile, products, orders, sales, messages",
            "├── admin.py               # Applicants, stalls, users, order monitor, messages",
            "├── services.py            # Checkout, status transitions, payment, sales aggregation",
            "├── cart_utils.py          # Session cart, snapshots, undo stack, line loading",
            "├── db.py                  # SQLite connection, schema init, seed data",
            "├── helpers.py             # Role guard, formatting, uploads, counts",
            "├── schema.sql             # Tables, constraints, indexes, sample-data schema",
            "├── templates/             # 31 Jinja templates grouped by role",
            "├── static/css/style.css   # Responsive design system",
            "├── static/uploads/        # Stall logos and product photos",
            "├── tests/test_app.py      # 28 integration tests",
            "└── docs/                  # Report, diagrams, flowchart, build guide, this paper",
        ],
    )
    body(doc, "The application is intentionally modular. Routes are grouped by role, shared business rules live in services.py, and cart-specific logic lives in cart_utils.py. Templates inherit from a single base layout, so the header, footer, flash messages, and responsive navigation are defined once. The schema and seed data are separate from the Python code, which makes a database reset reproducible.")

    h2(doc, "4.2 Application Factory")
    body(doc, "The application factory creates a configured Flask instance, registers the four blueprints, installs template filters and error handlers, and initializes the database on first run. Configuration values can be overridden with environment variables, which is what allows the test suite to use a temporary database and upload directory.")
    add_code(
        doc,
        "4.2",
        "Application factory (condensed)",
        [
            "def create_app(test_config=None):",
            "    app = Flask(__name__, instance_relative_config=True)",
            "    app.config.from_mapping(",
            "        SECRET_KEY=os.environ.get('SECRET_KEY', 'campus-eats-dev-secret-change-me'),",
            "        DATABASE=os.environ.get('HOLYCROSSIANSCRAVE_DATABASE', ...),",
            "        LOW_STOCK_THRESHOLD=5,",
            "        AUTO_INIT=True,",
            "        UPLOAD_FOLDER=os.environ.get('HOLYCROSSIANSCRAVE_UPLOADS', ...),",
            "        MAX_CONTENT_LENGTH=5 * 1024 * 1024,",
            "        SESSION_COOKIE_HTTPONLY=True,",
            "        SESSION_COOKIE_SAMESITE='Lax',",
            "    )",
            "    if test_config is not None:",
            "        app.config.update(test_config)",
            "",
            "    from db import database_is_initialized, init_app as init_db_app, init_db, seed_database",
            "    init_db_app(app)",
            "",
            "    from auth import bp as auth_bp",
            "    from student import bp as student_bp",
            "    from vendor import bp as vendor_bp",
            "    from admin import bp as admin_bp",
            "    app.register_blueprint(auth_bp)",
            "    app.register_blueprint(student_bp)",
            "    app.register_blueprint(vendor_bp)",
            "    app.register_blueprint(admin_bp)",
            "",
            "    @app.errorhandler(403)",
            "    def forbidden(_error):",
            "        return render_template('errors/403.html'), 403",
            "",
            "    return app",
        ],
    )

    h2(doc, "4.3 Authentication and Role-Based Access")
    body(doc, "Login normalizes the e-mail, looks up the user, and verifies the password hash. A failed attempt receives the same generic message whether the e-mail or the password was wrong. A successful attempt clears the old session, stores the user ID, and redirects to the role's dashboard or to a safe next URL.")
    add_code(
        doc,
        "4.3",
        "Login route",
        [
            "@bp.route('/login', methods=('GET', 'POST'))",
            "def login():",
            "    if g.user is not None:",
            "        return redirect(dashboard_url())",
            "",
            "    if request.method == 'POST':",
            "        email = request.form.get('email', '').strip().lower()",
            "        password = request.form.get('password', '')",
            "",
            "        user = get_db().execute(",
            "            'SELECT * FROM users WHERE email = ?', (email,)",
            "        ).fetchone()",
            "",
            "        if user is None or not check_password_hash(user['password_hash'], password):",
            "            flash('Incorrect email or password.', 'error')",
            "        else:",
            "            session.clear()",
            "            session['user_id'] = user['id']",
            "            flash(f\"Welcome back, {user['name'].split()[0]}!\", 'success')",
            "            destination = _safe_next_url(request.args.get('next'))",
            "            return redirect(destination or dashboard_url(user['role']))",
            "",
            "    return render_template('auth/login.html')",
        ],
    )
    body(doc, "Role enforcement is centralized in a decorator. Unauthenticated users are redirected to login with a next parameter; authenticated users with the wrong role receive HTTP 403. Ownership is checked separately inside services and route helpers, because two vendors may share the same role but must not share the same data.")
    add_code(
        doc,
        "4.4",
        "Role guard",
        [
            "def role_required(*roles):",
            "    def decorator(view):",
            "        @wraps(view)",
            "        def wrapped_view(**kwargs):",
            "            if g.user is None:",
            "                flash('Please log in to continue.', 'warning')",
            "                return redirect(url_for('auth.login', next=request.path))",
            "            if g.user['role'] not in roles:",
            "                abort(403)",
            "            return view(**kwargs)",
            "        return wrapped_view",
            "    return decorator",
        ],
    )

    h2(doc, "4.4 Cart Hash Map and Undo Stack")
    body(doc, "The cart is a dictionary keyed by product ID. The session stores the stall ID, the item map, and the undo stack. get_cart repairs malformed session data, drops zero or negative quantities, and truncates the undo history to the 25 most recent snapshots. This makes the cart resilient to old sessions and prevents unbounded memory growth.")
    add_code(
        doc,
        "4.5",
        "Cart normalization, undo, and line loading",
        [
            "MAX_UNDO_SNAPSHOTS = 25",
            "",
            "def get_cart():",
            "    raw = session.get('cart')",
            "    if not isinstance(raw, dict):",
            "        return blank_cart()",
            "    items = {}",
            "    for product_id, quantity in (raw.get('items') or {}).items():",
            "        try:",
            "            product_id = str(int(product_id))",
            "            quantity = int(quantity)",
            "        except (TypeError, ValueError):",
            "            continue",
            "        if quantity > 0:",
            "            items[product_id] = quantity",
            "    return {",
            "        'stall_id': int(raw['stall_id']) if raw.get('stall_id') else None,",
            "        'items': items,",
            "        'undo': (raw.get('undo') or [])[-MAX_UNDO_SNAPSHOTS:],",
            "    }",
            "",
            "def push_undo(cart):",
            "    undo = list(cart.get('undo', []))",
            "    undo.append(snapshot(cart))",
            "    cart['undo'] = undo[-MAX_UNDO_SNAPSHOTS:]",
            "",
            "def load_cart_lines(cart):",
            "    items = cart.get('items', {})",
            "    if not items:",
            "        return []",
            "    ids = [int(product_id) for product_id in items]",
            "    placeholders = ','.join('?' for _ in ids)",
            "    rows = get_db().execute(",
            "        f'SELECT p.*, s.name AS stall_name, s.is_available AS stall_available'",
            "        f' FROM products p JOIN stalls s ON s.id = p.stall_id'",
            "        f' WHERE p.id IN ({placeholders})', ids",
            "    ).fetchall()",
            "    lookup = {str(row['id']): dict(row) for row in rows}",
            "    # Each cart entry is resolved with lookup.get(...) in O(1).",
        ],
    )
    body(doc, "The push and pop operations are O(1), and the history is bounded at 25 snapshots. Loading cart lines performs one SQL query for all product IDs and then a dictionary lookup per line, so rendering k lines is O(k) rather than O(k) round trips. The stack semantics are visible in the interface: Undo always reverses the most recent change, then the one before it, and so on.")

    h2(doc, "4.5 Menu Search and Sorting")
    body(doc, "The stall detail route fetches only the active products for one stall, then applies the optional search and the selected sort in Python. This keeps the query simple and lets the interface support substring search, exact search, and three sort modes without a separate search service.")
    add_code(
        doc,
        "4.6",
        "Menu search and sorting",
        [
            "query = request.args.get('q', '').strip()",
            "exact = request.args.get('exact') == '1'",
            "sort_key = request.args.get('sort', 'name')",
            "if sort_key not in {'name', 'price_asc', 'price_desc'}:",
            "    sort_key = 'name'",
            "",
            "products = db.execute(",
            "    'SELECT p.* FROM products p WHERE p.stall_id = ? AND p.is_active = 1',",
            "    (stall_id,),",
            ").fetchall()",
            "",
            "if query:",
            "    if exact:",
            "        wanted = query.casefold()",
            "        products = [p for p in products if p['name'].casefold() == wanted]",
            "    else:",
            "        needle = query.casefold()",
            "        products = [p for p in products if needle in p['name'].casefold()]",
            "",
            "if sort_key == 'price_asc':",
            "    products = sorted(products, key=lambda p: (p['price'], p['name'].casefold()))",
            "elif sort_key == 'price_desc':",
            "    products = sorted(",
            "        products, key=lambda p: (p['price'], p['name'].casefold()), reverse=True",
            "    )",
            "else:",
            "    products = sorted(products, key=lambda p: p['name'].casefold())",
        ],
    )
    body(doc, "The search is O(n) and the sort is O(n log n) in the worst case. The composite key (price, name) makes price ties deterministic, and case folding makes the result independent of capitalization. Because n is the number of products in one stall, the approach is fast enough without an index or a more complex data structure.")

    h2(doc, "4.6 Checkout Transaction")
    body(doc, "Checkout is the most important write path in the system. It validates the cart against current data, creates the order and line snapshots, deducts stock with a guarded UPDATE, and writes notifications for both sides. All of this happens inside a BEGIN IMMEDIATE transaction, and any failure rolls the whole operation back.")
    add_code(
        doc,
        "4.7",
        "Checkout transaction (condensed)",
        [
            "requested = {int(pid): int(qty) for pid, qty in items.items()}",
            "if any(quantity <= 0 for quantity in requested.values()):",
            "    raise OrderError('Quantities must be at least 1.')",
            "",
            "db = get_db()",
            "try:",
            "    db.execute('BEGIN IMMEDIATE')",
            "",
            "    stall = db.execute('SELECT * FROM stalls WHERE id = ?', (stall_id,)).fetchone()",
            "    if stall is None or not stall['is_available']:",
            "        raise OrderError('This stall is currently unavailable.')",
            "",
            "    rows = db.execute(",
            "        f'SELECT * FROM products WHERE id IN ({placeholders})', list(requested)",
            "    ).fetchall()",
            "    products = {row['id']: row for row in rows}",
            "",
            "    for product_id, quantity in requested.items():",
            "        product = products[product_id]",
            "        if product['stall_id'] != stall_id:",
            "            raise OrderError('A single checkout may only contain products from one stall.')",
            "        if not product['is_active']:",
            "            raise OrderError(f\"{product['name']} is no longer available.\")",
            "        if quantity > product['stock']:",
            "            raise OrderError(f'Only {product[\"stock\"]} unit(s) remain in stock.')",
            "        total += round(float(product['price']) * quantity, 2)",
            "",
            "    cursor = db.execute(",
            "        '''INSERT INTO orders (order_number, student_id, stall_id, total,",
            "                              payment_method, payment_status, status)",
            "           VALUES (?, ?, ?, ?, 'CASH ON PICKUP', 'UNPAID', 'PENDING')''',",
            "        (temp_number, student_id, stall_id, total),",
            "    )",
            "    order_id = cursor.lastrowid",
            "",
            "    for product, quantity, unit_price, subtotal in order_lines:",
            "        db.execute('INSERT INTO order_items (...) VALUES (?, ?, ?, ?, ?, ?)', ...)",
            "        updated = db.execute(",
            "            'UPDATE products SET stock = stock - ?'",
            "            ' WHERE id = ? AND stock >= ? AND is_active = 1',",
            "            (quantity, product['id'], quantity),",
            "        )",
            "        if updated.rowcount != 1:",
            "            raise OrderError(f\"{product['name']} just went out of stock.\")",
            "",
            "    db.commit()",
            "except Exception:",
            "    db.rollback()",
            "    raise",
        ],
    )
    body(doc, "The guarded UPDATE is the critical line. Even if two students check out the same last item at the same time, the second update matches zero rows and the transaction rolls back. The order header and its line snapshots are never left half-written. The procedure is O(k) for k cart lines, plus index-assisted database work.")

    h2(doc, "4.7 Order State Machine")
    body(doc, "The transition table is the single source of truth for order status. The service authorizes the actor, applies student-specific cancellation rules, checks the transition set, requires payment before completion, and then performs the status update, stock restoration, and notifications in one transaction.")
    add_code(
        doc,
        "4.8",
        "Status transition rules (condensed)",
        [
            "VALID_TRANSITIONS = {",
            "    'PENDING':   {'PREPARING', 'CANCELLED'},",
            "    'PREPARING': {'READY', 'CANCELLED'},",
            "    'READY':     {'COMPLETED'},",
            "    'COMPLETED': set(),",
            "    'CANCELLED': set(),",
            "}",
            "",
            "def change_order_status(order_id, new_status, actor_role, stall_id=None, student_id=None):",
            "    order = load_order(order_id)",
            "    _authorize_order(order, actor_role, stall_id, student_id)",
            "",
            "    if actor_role == 'student' and new_status != 'CANCELLED':",
            "        raise OrderError('Students may only cancel a pending order.')",
            "    if new_status not in VALID_TRANSITIONS.get(order['status'], set()):",
            "        raise OrderError(f\"Order cannot move from {order['status']} to {new_status}.\")",
            "    if new_status == 'COMPLETED' and order['payment_status'] != 'PAID':",
            "        raise OrderError('Confirm cash payment before completing the order.')",
            "",
            "    db.execute('BEGIN IMMEDIATE')",
            "    if new_status == 'CANCELLED':",
            "        for item in items_for(order_id):",
            "            db.execute('UPDATE products SET stock = stock + ? WHERE id = ?', ...)",
            "    db.execute('UPDATE orders SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?', ...)",
            "    notify_the_other_side(order, new_status, actor_role)",
            "    db.commit()",
        ],
    )
    body(doc, "The transition check is O(1). Cancellation is O(i) for i order items because each item restores stock. The table prevents impossible transitions and keeps the interface honest: the vendor order page asks the same table which buttons to show, so the user is rarely offered an action that the service will reject.")

    h2(doc, "4.8 Vendor Priority Queue")
    body(doc, "The vendor order list is ordered in SQL rather than in Python. Pending work comes first, then orders are oldest-first within each status group. This is the vendor's work queue, and it matches the way a kitchen actually prioritizes new tickets over food already in progress.")
    add_code(
        doc,
        "4.9",
        "Vendor order query",
        [
            "sql = '''",
            "    SELECT o.*, u.name AS student_name,",
            "           (SELECT COALESCE(SUM(quantity), 0)",
            "            FROM order_items WHERE order_id = o.id) AS item_count",
            "    FROM orders o JOIN users u ON u.id = o.student_id",
            "    WHERE o.stall_id = ?",
            "'''",
            "params = [stall_id]",
            "if status:",
            "    sql += ' AND o.status = ?'",
            "    params.append(status)",
            "sql += '''",
            "    ORDER BY CASE WHEN o.status = 'PENDING' THEN 0 ELSE 1 END,",
            "             o.created_at ASC, o.id ASC",
            "'''",
            "orders = get_db().execute(sql, params).fetchall()",
        ],
    )
    body(doc, "The database performs the sort, so the cost is O(n log n) for n matching orders. The index on (stall_id, status) narrows the rows, and the item count subquery is inexpensive for the small number of lines per order. A separate in-memory heap would duplicate state and complicate pagination, so the SQL ordering is the better engineering choice here.")

    h2(doc, "4.9 Vendor Approval")
    body(doc, "Approval is the bridge between a pending application and a working stall. The route checks that the applicant is still pending, normalizes the requested name and description, claims an existing stall with the same name if it is free, or creates a new one. It then links the vendor and commits.")
    add_code(
        doc,
        "4.10",
        "Vendor approval (condensed)",
        [
            "@bp.route('/applicants/<int:user_id>/approve', methods=('POST',))",
            "@role_required('admin')",
            "def approve_applicant(user_id):",
            "    applicant = db.execute(",
            "        '''SELECT * FROM users WHERE id = ? AND role = 'vendor'",
            "           AND approval_status = 'pending' ''',",
            "        (user_id,),",
            "    ).fetchone()",
            "    if applicant is None:",
            "        abort(404)",
            "",
            "    requested_name = (applicant['requested_stall_name'] or '').strip()",
            "    if len(requested_name) < 2:",
            "        requested_name = f\"{applicant['name']} Stall\"",
            "    requested_description = (applicant['requested_stall_description'] or '').strip()[:200]",
            "",
            "    existing = db.execute(",
            "        'SELECT * FROM stalls WHERE lower(name) = lower(?)', (requested_name,)",
            "    ).fetchone()",
            "",
            "    if existing is not None:",
            "        occupied = db.execute(",
            "            '''SELECT id FROM users WHERE stall_id = ? AND role = 'vendor'",
            "               AND approval_status = 'approved' AND id <> ?''',",
            "            (existing['id'], user_id),",
            "        ).fetchone()",
            "        if occupied is not None:",
            "            flash('That stall is already managed by another vendor.', 'error')",
            "            return redirect(url_for('admin.applicants'))",
            "        stall_id = existing['id']",
            "    else:",
            "        stall_id = db.execute(",
            "            'INSERT INTO stalls (name, description) VALUES (?, ?)',",
            "            (requested_name, requested_description),",
            "        ).lastrowid",
            "",
            "    db.execute(",
            "        'UPDATE users SET approval_status = ?, stall_id = ? WHERE id = ?',",
            "        ('approved', stall_id, user_id),",
            "    )",
            "    db.commit()",
        ],
    )
    body(doc, "The conflict check prevents two approved vendors from claiming the same stall name. The route uses POST and the administrator role guard, so an applicant cannot approve themselves by guessing a URL. After approval, the vendor's next login is routed to the dashboard instead of the waiting page.")

    h2(doc, "4.10 Database Schema")
    body(doc, "The schema is the contract behind the application. The orders table constrains the status and payment values; order_items stores a snapshot of the product name and price; sales_period_items enforces one row per product per period; and a partial unique index guarantees one open period per stall.")
    add_code(
        doc,
        "4.11",
        "Schema excerpt: orders, order items, and sales periods",
        [
            "CREATE TABLE orders (",
            "    id             INTEGER PRIMARY KEY AUTOINCREMENT,",
            "    order_number   TEXT    NOT NULL UNIQUE,",
            "    student_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,",
            "    stall_id       INTEGER NOT NULL REFERENCES stalls(id) ON DELETE RESTRICT,",
            "    total          REAL    NOT NULL CHECK (total >= 0),",
            "    payment_method TEXT    NOT NULL DEFAULT 'CASH ON PICKUP',",
            "    payment_status TEXT    NOT NULL DEFAULT 'UNPAID'",
            "                           CHECK (payment_status IN ('UNPAID', 'PAID')),",
            "    status         TEXT    NOT NULL DEFAULT 'PENDING'",
            "                           CHECK (status IN ('PENDING', 'PREPARING', 'READY',",
            "                                             'COMPLETED', 'CANCELLED')),",
            "    created_at     TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,",
            "    updated_at     TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP",
            ");",
            "",
            "CREATE TABLE order_items (",
            "    id           INTEGER PRIMARY KEY AUTOINCREMENT,",
            "    order_id     INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,",
            "    product_id   INTEGER REFERENCES products(id) ON DELETE SET NULL,",
            "    product_name TEXT    NOT NULL,",
            "    quantity     INTEGER NOT NULL CHECK (quantity > 0),",
            "    unit_price   REAL    NOT NULL CHECK (unit_price >= 0),",
            "    subtotal     REAL    NOT NULL CHECK (subtotal >= 0)",
            ");",
            "",
            "-- A tracking period accumulates paid sales until the vendor starts a new one.",
            "CREATE TABLE sales_periods (",
            "    id              INTEGER PRIMARY KEY AUTOINCREMENT,",
            "    stall_id        INTEGER NOT NULL REFERENCES stalls(id) ON DELETE CASCADE,",
            "    started_at      TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,",
            "    ended_at        TEXT,",
            "    status          TEXT    NOT NULL DEFAULT 'OPEN'",
            "                            CHECK (status IN ('OPEN', 'CLOSED')),",
            "    total_collected REAL    NOT NULL DEFAULT 0 CHECK (total_collected >= 0),",
            "    total_items     INTEGER NOT NULL DEFAULT 0 CHECK (total_items >= 0)",
            ");",
            "",
            "CREATE UNIQUE INDEX idx_sales_period_one_open",
            "    ON sales_periods(stall_id) WHERE status = 'OPEN';",
        ],
    )
    body(doc, "The snapshot columns are a deliberate denormalization. A receipt should show the product name and price that the student actually paid, even if the vendor later renames the product or changes its price. The nullable product_id with ON DELETE SET NULL preserves the line item if a product is removed, while the snapshot keeps the receipt readable.")
    body(doc, "The indexes are chosen for actual access paths, not for appearance. Products are read by stall, orders by student and by stall/status, notifications by user and read state, messages by vendor and read state, and sales items by period. Foreign keys and CHECK constraints catch invalid data at the database layer even if a route misses a validation.")

    h2(doc, "4.11 Automated Tests")
    body(doc, "The test suite uses Flask's test client and a temporary database. A representative test walks a complete order from checkout to completion, checking the generated order number, initial status, total, stock deduction, notifications, vendor visibility, the payment-before-completion rule, and the final sales total. The test is long because it verifies the rules that span several screens.")
    add_code(
        doc,
        "4.12",
        "End-to-end order test (excerpt)",
        [
            "def test_complete_order_workflow(self):",
            "    before = self.db_one('SELECT stock FROM products WHERE id = 1')['stock']",
            "",
            "    self.login(self.student_email, self.student_password)",
            "    self.add_to_cart(1, 2)",
            "    response = self.client.post('/checkout', follow_redirects=True)",
            "    self.assertIn(b'placed successfully', response.data)",
            "",
            "    order = self.db_one('SELECT * FROM orders LIMIT 1')",
            "    self.assertRegex(order['order_number'], r'^CE-\\d{8}-\\d{4}$')",
            "    self.assertEqual(order['status'], 'PENDING')",
            "    self.assertEqual(order['payment_status'], 'UNPAID')",
            "    self.assertAlmostEqual(order['total'], 170.00, places=2)",
            "    self.assertEqual(stock_of(1), before - 2)",
            "",
            "    self.logout()",
            "    self.login(self.siomai_email, self.siomai_password)",
            "    # Cannot complete before payment.",
            "    response = self.client.post(f'/vendor/orders/{order[\"id\"]}/status',",
            "                                data={'status': 'COMPLETED'}, follow_redirects=True)",
            "    self.assertIn(b'cannot move', response.data.lower())",
            "",
            "    self.client.post(f'/vendor/orders/{order[\"id\"]}/status',",
            "                     data={'status': 'PREPARING'}, follow_redirects=True)",
            "    self.client.post(f'/vendor/orders/{order[\"id\"]}/status',",
            "                     data={'status': 'READY'}, follow_redirects=True)",
            "    self.client.post(f'/vendor/orders/{order[\"id\"]}/payment', follow_redirects=True)",
            "    self.client.post(f'/vendor/orders/{order[\"id\"]}/status',",
            "                     data={'status': 'COMPLETED'}, follow_redirects=True)",
            "    self.assertEqual(status_of(order['id']), 'COMPLETED')",
        ],
    )
    body(doc, "The tests are organized by area: authentication and approval, catalog and cart, checkout and inventory, vendor workflow and sales, administrator pages, and photo uploads. Each case is labeled N, B, or I in the test matrix. This structure makes it obvious where a new test belongs and which rules are already protected.")

    h2(doc, "4.12 Code Quality and Maintainability")
    body(doc, "Several practices keep the codebase readable. Route modules are separated by role, so a reader can open student.py and see the entire student surface without scanning vendor or admin code. Shared write logic lives in services.py, which prevents divergence between roles. Database access uses parameterized queries, and templates receive plain rows rather than constructing SQL. Configuration is centralized in the app factory and can be overridden for tests.")
    body(doc, "The code uses type hints where they clarify intent, docstrings on service functions and helpers, and small functions with descriptive names. The schema is a single readable SQL file, and seed data is separate from the application logic. Error handling is explicit: OrderError carries a user-facing message, database errors are rolled back, and HTTP error handlers render branded pages. These choices make the project easier to demonstrate, grade, and extend.")
    body(doc, "There is still room for improvement. Some route functions are long, the test suite is integration-heavy rather than unit-heavy, and a few templates repeat layout fragments. A production version would add a service layer for more entities, typed data classes for rows, a migration tool, and browser-level tests. These are normal next steps for a course project that has reached a stable, working state.")


# ---------------------------------------------------------------------------
# V. Conclusion, references, appendices
# ---------------------------------------------------------------------------

def section_conclusion(doc):
    h1(doc, "V. CONCLUSION AND RECOMMENDATIONS")
    body(doc, "HolyCrossiansCrave meets its main objective: it is a working Python web application with a relational database, complete create, read, update, and delete operations, role-based access, and a coherent student, vendor, and administrator experience. Students can browse a multi-stall catalog, search and sort a menu, build a cart with undo, check out with cash on pickup, and follow an order from pending to completed. Vendors can apply for a stall, manage products and stock after approval, process orders, confirm payment, and keep a sales record. Administrators can review applications, monitor stalls and users, filter accounts, and message vendors.")
    body(doc, "The project also meets its data structures and algorithms objectives in a way that is visible in the code rather than decorative. The cart and lookup maps use hash tables for average O(1) access. Lists preserve order for catalogs, cart lines, and notifications. A bounded stack implements undo with O(1) push and pop. Sets implement transition and upload rules with average O(1) membership. Linear search, comparison sorting, SQL priority ordering, a status state machine, atomic checkout, and sales aggregation each solve a real problem in the application, and each is documented with its cost.")
    body(doc, "The most important lesson is that correctness comes from the interaction between layers. An attractive menu page is not enough if checkout trusts stale stock. A status button is not enough if the service accepts an impossible transition. A sales total is not enough if it can drift from the orders that produced it. The combination of database constraints, guarded updates, transactions, a transition table, and tests is what makes the system trustworthy.")
    body(doc, "For future work, the clearest improvements are online payment and digital receipts, e-mail or push notifications, pagination and global search, date-range sales reports with charts and CSV export, per-stall operating hours, password reset and e-mail verification, an audit log, and a move to PostgreSQL with a production WSGI server. Browser-level automated tests and accessibility checks would strengthen the interface quality. These additions would move the project from a course prototype toward a deployable campus service.")
    body(doc, "HolyCrossiansCrave shows that a campus problem can be a useful lens for data structures and algorithms. The structures are not chosen because they are on a syllabus; they are chosen because the cart needs fast lookup, the undo history needs last-in-first-out behavior, the menu needs ordering, the order workflow needs a finite state machine, and the database needs constraints that survive concurrent users. That connection between a real workflow and a course concept is the central contribution of the project.")


def section_references(doc):
    h1(doc, "REFERENCES")
    entries = [
        "Cormen, T. H., Leiserson, C. E., Rivest, R. L., & Stein, C. (2022). Introduction to algorithms (4th ed.). MIT Press.",
        "Flask Development Team. (2025). Flask documentation. Pallets Projects. https://flask.palletsprojects.com/",
        "Flowgorithm. (2025). Flowgorithm flowchart interpreter: Documentation and examples. http://www.flowgorithm.org/",
        "Holy Cross of Davao College, Inc. (n.d.). Official seal and institutional identity. Used for the project's campus branding.",
        "MDN Web Docs. (2025). HTML, CSS, and JavaScript reference. Mozilla. https://developer.mozilla.org/",
        "Python Software Foundation. (2025). Python 3 documentation: Data structures, sorting, and collections. https://docs.python.org/3/",
        "SQLite Consortium. (2025). SQLite documentation: Transactions, foreign keys, and partial indexes. https://www.sqlite.org/docs.html",
        "Werkzeug Development Team. (2025). Werkzeug security utilities: Password hashing. Pallets Projects. https://werkzeug.palletsprojects.com/",
    ]
    for entry in entries:
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.LEFT
        para.paragraph_format.line_spacing = 1.15
        para.paragraph_format.space_after = Pt(8)
        para.paragraph_format.left_indent = Inches(0.5)
        para.paragraph_format.first_line_indent = Inches(-0.5)
        run = para.add_run(entry)
        set_run_font(run, BODY_FONT, 11)


TEST_MATRIX = [
    ("Authentication, registration, and approval", [
        ("AUTH-01", "N", "Log in as each of the five seeded vendors", "Vendor dashboard shows Money collected"),
        ("AUTH-02", "N", "Log in as a student, vendor, and admin", "Correct dashboard for each role"),
        ("AUTH-03", "I", "Wrong password", "Generic error; no login"),
        ("AUTH-04", "N", "Register a new student", "Account approved immediately; logged in"),
        ("AUTH-05", "I", "Register a duplicate e-mail", "Friendly already-exists error"),
        ("AUTH-06", "B", "Vendor registration with blank description", "Validation error; no account"),
        ("AUTH-07", "B", "Vendor registration with 201-character description", "Validation error; no account"),
        ("AUTH-08", "N", "Register a vendor application", "Pending status; waiting page; description stored"),
        ("AUTH-09", "I", "Pending vendor opens vendor workspace", "Redirected to waiting page"),
        ("AUTH-10", "N", "Admin approves an applicant", "Stall created; vendor linked"),
        ("AUTH-11", "I", "Student opens admin or vendor page", "HTTP 403"),
        ("AUTH-12", "I", "Vendor opens admin or student page", "HTTP 403"),
        ("AUTH-13", "I", "Vendor opens another stall's order", "HTTP 404"),
    ]),
    ("Catalog, search, and cart", [
        ("CAT-01", "N", "Open Siomai Stall", "Stall info and products shown; no category tabs"),
        ("CAT-02", "N", "Exact-name search", "One match; exact-name mode indicated"),
        ("CAT-03", "I", "Exact-name search for a missing product", "Empty state shown"),
        ("CART-01", "N", "Add, update, undo, and remove cart items", "Quantities and undo history consistent"),
        ("CART-02", "I", "Add a product from another stall", "One-stall warning; original cart unchanged"),
        ("CART-03", "I", "Quantity above stock", "Stock message; no cart line created"),
    ]),
    ("Checkout, receipt, and inventory", [
        ("CHK-01", "I", "Checkout an empty cart", "Redirect with cart-is-empty message"),
        ("CHK-02", "N", "Successful checkout", "Order, number, total, items, receipt generated"),
        ("CHK-03", "N", "Stock deduction", "Stock decreases by purchased quantity"),
        ("CHK-04", "I", "Stock changes after cart is built", "Stock error; no order created"),
        ("CHK-05", "N", "Student cancels a pending order", "Status CANCELLED; stock restored"),
        ("CHK-06", "N", "Receipt access by owner", "Receipt contains the order number"),
        ("CHK-07", "I", "Another student opens the order", "HTTP 404"),
    ]),
    ("Vendor workflow and sales periods", [
        ("VEN-01", "N", "New order appears for the correct stall", "Order shown in vendor orders"),
        ("VEN-02", "I", "Complete an unpaid order", "Blocked with payment error"),
        ("VEN-03", "N", "PENDING to PREPARING to READY", "Status changes; student notifications created"),
        ("VEN-04", "N", "Confirm cash at READY", "Payment status becomes PAID"),
        ("VEN-05", "N", "READY and PAID to COMPLETED", "Order completed; notification sent"),
        ("VEN-06", "N", "Paid order total", "Dashboard shows current-period money collected"),
        ("VEN-07", "N", "Add, edit, and delete own product", "Product belongs to the vendor's stall"),
        ("VEN-08", "I", "Negative price and stock", "Validation errors; no product created"),
        ("VEN-09", "I", "Vendor edits another stall's stock", "HTTP 404; stock unchanged"),
        ("SALES-01", "N", "First paid order", "Product name, sales count, quantity, total appear"),
        ("SALES-02", "N", "Second paid order in the same period", "Totals accumulate; no automatic reset"),
        ("SALES-03", "B", "Period start changed to a previous day", "Period stays open with the same totals"),
        ("SALES-04", "N", "Click New Record", "Open period closes; history kept; new period zeroed"),
        ("SALES-05", "N", "Pay after starting a new record", "Sale lands only in the new period"),
    ]),
    ("Administrator", [
        ("ADM-01", "N", "Open Applicants", "Pending applicants only; no stall directory"),
        ("ADM-02", "N", "Open Stalls", "Separate stall directory with vendors and counts"),
        ("ADM-03", "N", "Open stall detail", "Read-only products and vendor contact"),
        ("ADM-04", "I", "Admin attempts old stall edit route", "HTTP 404; editing is vendor-only"),
        ("ADM-05", "I", "Old Categories or Products admin pages", "HTTP 404; sections removed"),
        ("ADM-06", "N", "Admin dashboard", "No cash-collected card"),
        ("ADM-07", "N", "Users page", "Role filters; no Add user"),
        ("ADM-08", "I", "Old add-user route", "HTTP 404"),
        ("ADM-09", "N", "Admin messages a vendor", "Message stored and visible to vendor"),
        ("ADM-10", "N", "Delete an unused stall", "Stall and products removed"),
        ("ADM-11", "I", "Delete a stall with order history", "Blocked; stall kept for receipts"),
        ("ADM-12", "I", "Categories table removed", "Table and category_id do not exist"),
    ]),
    ("Photos", [
        ("PHO-01", "N", "Vendor uploads own stall logo", "File saved under uploads/stalls"),
        ("PHO-02", "N", "Vendor creates a product with a photo", "File saved under uploads/products"),
        ("PHO-03", "N", "Vendor removes a product photo", "Database cleared; old file deleted"),
        ("PHO-04", "I", "Vendor uploads for another stall's product", "HTTP 404; photo unchanged"),
        ("PHO-05", "I", "Upload SVG or unsupported file", "Rejected with a format message"),
    ]),
]


def section_appendix_a(doc):
    h1(doc, "APPENDIX A — TEST CASE SUMMARY")
    body(doc, "The table below summarizes the 57 cases exercised by the 28 automated test methods. The type column uses N for a normal case, B for a boundary case, and I for an invalid or unauthorized case. The full test code is in tests/test_app.py, and the detailed matrix with method names is in docs/testing.md.", indent=False)
    for index, (group_name, rows) in enumerate(TEST_MATRIX, start=1):
        h3(doc, group_name)
        add_table(
            doc,
            f"A.{index}",
            f"Test cases: {group_name.lower()}",
            ["ID", "Type", "Scenario", "Expected result"],
            rows,
            [0.75, 0.45, 2.35, 2.95],
            font_size=8,
            header_size=8.5,
        )


def section_appendix_b(doc):
    h1(doc, "APPENDIX B — SOURCE FILE INDEX")
    body(doc, "The table lists the main source files, their size at the time of writing, and their responsibility. Templates and static assets are grouped because they are many small files rather than one large module.", indent=False)
    add_table(
        doc,
        "B.1",
        "Source file index",
        ["File", "Lines", "Responsibility"],
        [
            ["app.py", "119", "Application factory, configuration, blueprint registration, filters, error handlers"],
            ["auth.py", "160", "Registration, login, logout, session user loading"],
            ["student.py", "422", "Catalog, search and sort, cart, checkout, orders, receipts, notifications"],
            ["vendor.py", "638", "Vendor dashboard, stall profile, products, orders, payment, sales, messages"],
            ["admin.py", "576", "Dashboard, applicants, stalls, users, messages, order monitoring"],
            ["services.py", "409", "Checkout, status transitions, payment, sales aggregation"],
            ["cart_utils.py", "144", "Session cart, snapshots, undo stack, cart line loading"],
            ["db.py", "177", "SQLite connection, schema initialization, seed data"],
            ["helpers.py", "206", "Role guard, formatting, uploads, unread counts"],
            ["schema.sql", "136", "Tables, constraints, indexes, and seeds"],
            ["tests/test_app.py", "899", "28 integration tests covering 57 matrix cases"],
            ["templates/", "31 files", "Jinja templates for auth, student, vendor, admin, orders, errors"],
            ["static/css/style.css", "2,191", "Responsive design system for all pages"],
        ],
        [1.45, 0.85, 4.2],
        font_size=8.5,
    )
    body(doc, "Documentation and diagram sources are in docs/: project-report.md, architecture.md, testing.md, presentation-outline.md, and the flowcharts folder with the system flowchart, build sheet, step-by-step guide, and Flowgorithm programs. The paper itself is generated by docs/make_paper.py, which reads the screenshots in docs/paper-images/print and the diagrams in the same folder.", indent=False)


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def build(out_path: Path, pages: dict[str, str]):
    doc = Document()
    setup_section(doc.sections[0])
    configure_styles(doc)
    add_header_footer(doc)

    title_page(doc)
    toc_page(doc, pages)
    section_introduction(doc)
    section_system(doc)
    section_gui(doc)
    section_code(doc)
    section_conclusion(doc)
    section_references(doc)
    section_appendix_a(doc)
    section_appendix_b(doc)

    doc.save(out_path)
    print("wrote", out_path)


if __name__ == "__main__":
    out = DOCS / "HolyCrossiansCrave-Paper.docx"
    pages = {}
    if "--pages" in sys.argv:
        pages_path = Path(sys.argv[sys.argv.index("--pages") + 1])
        pages = json.loads(pages_path.read_text(encoding="utf-8"))
        print("loaded", len(pages), "page numbers")
    build(out, pages)
