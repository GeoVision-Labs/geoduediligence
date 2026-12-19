"""Build GeoDueDiligence_Full_Product_Documentation.docx from structured content modules."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

# Ensure docs_build is importable regardless of working directory
DOCS_BUILD_DIR = Path(__file__).resolve().parent
REPO_ROOT = DOCS_BUILD_DIR.parent
if str(DOCS_BUILD_DIR) not in sys.path:
    sys.path.insert(0, str(DOCS_BUILD_DIR))

from part1_overview_data_arch import get_part1_sections  # noqa: E402
from part2_tech_libs_results import get_part2_sections  # noqa: E402

OUTPUT_PATH = REPO_ROOT / "GeoDueDiligence_Full_Product_Documentation.docx"

# Palette
NAVY_HEX = "0F172A"
BLUE_HEX = "1E3A8A"
ACCENT_HEX = "0284C7"
SLATE_TEXT_HEX = "1E293B"
MUTED_HEX = "64748B"
CALLOUT_BG_HEX = "F1F5F9"
ALT_ROW_HEX = "F8FAFC"
BORDER_HEX = "CBD5E1"
WHITE_HEX = "FFFFFF"

NAVY_RGB = RGBColor(0x0F, 0x17, 0x2A)
BLUE_RGB = RGBColor(0x1E, 0x3A, 0x8A)
ACCENT_RGB = RGBColor(0x02, 0x84, 0xC7)
SLATE_TEXT_RGB = RGBColor(0x1E, 0x29, 0x3B)
MUTED_RGB = RGBColor(0x64, 0x74, 0x8B)
WHITE_RGB = RGBColor(0xFF, 0xFF, 0xFF)

FONT_NAME = "Calibri"
CONTENT_WIDTH_INCHES = 6.9  # 8.5 in page - 2 * 0.8 in margins


def _set_cell_shading(cell: Any, fill_hex: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tc_pr.append(shd)


def _set_cell_margins(
    cell: Any, top: int = 80, bottom: int = 80, left: int = 120, right: int = 120
) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tc_pr.append(tc_mar)


def _set_cell_borders(
    cell: Any,
    top: tuple[str, int] | None = None,
    bottom: tuple[str, int] | None = None,
    left: tuple[str, int] | None = None,
    right: tuple[str, int] | None = None,
) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_borders = OxmlElement("w:tcBorders")
    for side, spec in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        edge = OxmlElement(f"w:{side}")
        if spec is None:
            edge.set(qn("w:val"), "none")
        else:
            color_hex, sz = spec
            edge.set(qn("w:val"), "single")
            edge.set(qn("w:sz"), str(sz))
            edge.set(qn("w:space"), "0")
            edge.set(qn("w:color"), color_hex)
        tc_borders.append(edge)
    tc_pr.append(tc_borders)


def _set_row_cant_split(row: Any) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:cantSplit"))


def _set_row_header(row: Any) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:tblHeader"))


def _set_paragraph_bottom_border(paragraph: Any, color_hex: str = BLUE_HEX, sz: int = 12) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(sz))
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), color_hex)
    p_bdr.append(bottom)
    p_pr.append(p_bdr)


def _add_field(run: Any, field_name: str) -> None:
    fld_char_begin = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
    instr_text = parse_xml(
        r'<w:instrText %s xml:space="preserve"> %s </w:instrText>' % (nsdecls("w"), field_name)
    )
    fld_char_separate = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
    fld_char_end = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
    run._r.append(fld_char_begin)
    run._r.append(instr_text)
    run._r.append(fld_char_separate)
    run._r.append(fld_char_end)


def _configure_styles(doc: Document) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = FONT_NAME
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = SLATE_TEXT_RGB
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_after = Pt(6)

    if "List Bullet" in doc.styles:
        bullet_style = doc.styles["List Bullet"]
        bullet_style.font.name = FONT_NAME
        bullet_style.font.size = Pt(10.5)
        bullet_style.font.color.rgb = SLATE_TEXT_RGB
        bullet_style.paragraph_format.line_spacing = 1.15
        bullet_style.paragraph_format.space_after = Pt(3)


def _configure_page_layout(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11.0)
    section.top_margin = Inches(0.8)
    section.bottom_margin = Inches(0.8)
    section.left_margin = Inches(0.8)
    section.right_margin = Inches(0.8)
    section.different_first_page_header_footer = True

    # Running header (pages 2+)
    header = section.header
    hp = header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hp.paragraph_format.space_after = Pt(4)
    hrun = hp.add_run("GeoDueDiligence  |  Full Product, Architecture & Technology Documentation")
    hrun.font.name = FONT_NAME
    hrun.font.size = Pt(8.5)
    hrun.font.color.rgb = MUTED_RGB
    _set_paragraph_bottom_border(hp, color_hex=BORDER_HEX, sz=4)

    # Running footer (pages 2+) using a borderless 2-column table for crisp left/right alignment
    footer = section.footer
    fp_empty = footer.paragraphs[0]
    fp_empty.paragraph_format.space_before = Pt(0)
    fp_empty.paragraph_format.space_after = Pt(0)

    ftable = footer.add_table(rows=1, cols=2, width=Inches(CONTENT_WIDTH_INCHES))
    ftable.alignment = WD_TABLE_ALIGNMENT.CENTER
    left_cell, right_cell = ftable.rows[0].cells
    left_cell.width = Inches(CONTENT_WIDTH_INCHES * 0.65)
    right_cell.width = Inches(CONTENT_WIDTH_INCHES * 0.35)
    _set_cell_borders(left_cell, top=(BORDER_HEX, 4))
    _set_cell_borders(right_cell, top=(BORDER_HEX, 4))
    _set_cell_margins(left_cell, top=60, bottom=0, left=0, right=0)
    _set_cell_margins(right_cell, top=60, bottom=0, left=0, right=0)

    lp = left_cell.paragraphs[0]
    lp.paragraph_format.space_after = Pt(0)
    lrun = lp.add_run("VMRDA Master Plan 2041 — 7,328 km² (Sheets P1–P6)")
    lrun.font.name = FONT_NAME
    lrun.font.size = Pt(8.5)
    lrun.font.color.rgb = MUTED_RGB

    rp = right_cell.paragraphs[0]
    rp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    rp.paragraph_format.space_after = Pt(0)
    for text_part in ("Page ",):
        r = rp.add_run(text_part)
        r.font.name = FONT_NAME
        r.font.size = Pt(8.5)
        r.font.color.rgb = MUTED_RGB
    r_page = rp.add_run()
    r_page.font.name = FONT_NAME
    r_page.font.size = Pt(8.5)
    r_page.font.color.rgb = MUTED_RGB
    _add_field(r_page, "PAGE")

    r_of = rp.add_run(" of ")
    r_of.font.name = FONT_NAME
    r_of.font.size = Pt(8.5)
    r_of.font.color.rgb = MUTED_RGB

    r_numpages = rp.add_run()
    r_numpages.font.name = FONT_NAME
    r_numpages.font.size = Pt(8.5)
    r_numpages.font.color.rgb = MUTED_RGB
    _add_field(r_numpages, "NUMPAGES")


def _add_cover_page(doc: Document, sections: list[dict[str, Any]]) -> None:
    # Top accent banner
    banner = doc.add_table(rows=1, cols=1)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    b_cell = banner.rows[0].cells[0]
    b_cell.width = Inches(CONTENT_WIDTH_INCHES)
    _set_cell_shading(b_cell, NAVY_HEX)
    _set_cell_margins(b_cell, top=140, bottom=140, left=180, right=180)
    _set_cell_borders(b_cell)
    bp = b_cell.paragraphs[0]
    bp.paragraph_format.space_after = Pt(0)
    brun = bp.add_run("GEOSPATIAL DUE DILIGENCE & LAND INTELLIGENCE WORKSTATION")
    brun.font.name = FONT_NAME
    brun.font.size = Pt(9.5)
    brun.font.bold = True
    brun.font.color.rgb = WHITE_RGB

    # Title
    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_before = Pt(28)
    p_title.paragraph_format.space_after = Pt(6)
    r_title = p_title.add_run("GeoDueDiligence")
    r_title.font.name = FONT_NAME
    r_title.font.size = Pt(34)
    r_title.font.bold = True
    r_title.font.color.rgb = NAVY_RGB

    # Subtitle
    p_sub = doc.add_paragraph()
    p_sub.paragraph_format.space_before = Pt(0)
    p_sub.paragraph_format.space_after = Pt(18)
    r_sub = p_sub.add_run(
        "Full Product, Geospatial Data, Architecture & Technology Documentation"
    )
    r_sub.font.name = FONT_NAME
    r_sub.font.size = Pt(15)
    r_sub.font.color.rgb = BLUE_RGB
    _set_paragraph_bottom_border(p_sub, color_hex=ACCENT_HEX, sz=12)

    # Metadata block
    meta_table = doc.add_table(rows=3, cols=2)
    meta_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    meta_rows = [
        ("Jurisdiction", "VMRDA Master Plan 2041 — 7,328 km² (Sheets P1–P6)"),
        ("Version / Date", "2026-12-19"),
        ("Document Scope", "Product Workflows, Geospatial Datasets, Architecture, Tech Stack & Benchmarks"),
    ]
    for idx, (label, val) in enumerate(meta_rows):
        row = meta_table.rows[idx]
        _set_row_cant_split(row)
        c0, c1 = row.cells
        c0.width = Inches(1.8)
        c1.width = Inches(CONTENT_WIDTH_INCHES - 1.8)
        _set_cell_shading(c0, CALLOUT_BG_HEX)
        _set_cell_shading(c1, CALLOUT_BG_HEX)
        _set_cell_margins(c0, top=80, bottom=80, left=140, right=100)
        _set_cell_margins(c1, top=80, bottom=80, left=100, right=140)
        _set_cell_borders(
            c0,
            top=(BORDER_HEX, 4) if idx == 0 else None,
            bottom=(BORDER_HEX, 4),
            left=(ACCENT_HEX, 24),
        )
        _set_cell_borders(
            c1,
            top=(BORDER_HEX, 4) if idx == 0 else None,
            bottom=(BORDER_HEX, 4),
            right=(BORDER_HEX, 4),
        )
        p0 = c0.paragraphs[0]
        p0.paragraph_format.space_after = Pt(0)
        r0 = p0.add_run(label)
        r0.font.name = FONT_NAME
        r0.font.size = Pt(10)
        r0.font.bold = True
        r0.font.color.rgb = NAVY_RGB

        p1 = c1.paragraphs[0]
        p1.paragraph_format.space_after = Pt(0)
        r1 = p1.add_run(val)
        r1.font.name = FONT_NAME
        r1.font.size = Pt(10)
        r1.font.color.rgb = SLATE_TEXT_RGB

    # Quick-Reference Table of Contents / Overview
    p_toc_hdr = doc.add_paragraph()
    p_toc_hdr.paragraph_format.space_before = Pt(24)
    p_toc_hdr.paragraph_format.space_after = Pt(8)
    r_toc = p_toc_hdr.add_run("Quick-Reference Table of Contents")
    r_toc.font.name = FONT_NAME
    r_toc.font.size = Pt(13)
    r_toc.font.bold = True
    r_toc.font.color.rgb = NAVY_RGB

    toc_summaries = [
        "Executive context, VMRDA bottlenecks, and 4-pillar spatial due diligence solution.",
        "Interactive map inspection, EC/Sale Deed OCR audit, PDF dossiers, and B2B batch underwriting.",
        "VMRDA 2041 Sheets P1–P6, geometry deduplication, 30 m water buffers, and UTM Zone 44N math.",
        "Decoupled React + FastAPI + Shapely STRtree + SQLite architecture and REST API reference.",
        "Plain-English reference for every frontend, backend, geospatial, OCR, and PDF library.",
        "Verified benchmark timings, test coverage, product evaluation, and roadmap.",
    ]

    toc_table = doc.add_table(rows=len(sections) + 1, cols=2)
    toc_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr_row = toc_table.rows[0]
    _set_row_cant_split(hdr_row)
    _set_row_header(hdr_row)
    for col_idx, (hdr_text, width) in enumerate(
        (("Section", 2.9), ("Overview", CONTENT_WIDTH_INCHES - 2.9))
    ):
        cell = hdr_row.cells[col_idx]
        cell.width = Inches(width)
        _set_cell_shading(cell, NAVY_HEX)
        _set_cell_margins(cell, top=80, bottom=80, left=100, right=100)
        _set_cell_borders(
            cell,
            top=(NAVY_HEX, 4),
            bottom=(NAVY_HEX, 4),
            left=(NAVY_HEX, 4),
            right=(NAVY_HEX, 4),
        )
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(hdr_text)
        r.font.name = FONT_NAME
        r.font.size = Pt(9.5)
        r.font.bold = True
        r.font.color.rgb = WHITE_RGB

    for i, sec in enumerate(sections):
        row = toc_table.rows[i + 1]
        _set_row_cant_split(row)
        bg = ALT_ROW_HEX if i % 2 == 1 else WHITE_HEX
        summary = toc_summaries[i] if i < len(toc_summaries) else ""
        for col_idx, (text, width, is_bold) in enumerate(
            ((sec["title"], 2.9, True), (summary, CONTENT_WIDTH_INCHES - 2.9, False))
        ):
            cell = row.cells[col_idx]
            cell.width = Inches(width)
            _set_cell_shading(cell, bg)
            _set_cell_margins(cell, top=75, bottom=75, left=100, right=100)
            _set_cell_borders(
                cell,
                top=(BORDER_HEX, 4),
                bottom=(BORDER_HEX, 4),
                left=(BORDER_HEX, 4),
                right=(BORDER_HEX, 4),
            )
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(text)
            r.font.name = FONT_NAME
            r.font.size = Pt(9.5)
            r.font.bold = is_bold
            r.font.color.rgb = NAVY_RGB if is_bold else SLATE_TEXT_RGB

    doc.add_page_break()


def _render_heading1(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = FONT_NAME
    r.font.size = Pt(18)
    r.font.bold = True
    r.font.color.rgb = NAVY_RGB
    _set_paragraph_bottom_border(p, color_hex=BLUE_HEX, sz=12)


def _render_heading2(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = FONT_NAME
    r.font.size = Pt(13)
    r.font.bold = True
    r.font.color.rgb = BLUE_RGB


def _render_paragraph(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.15
    r = p.add_run(text)
    r.font.name = FONT_NAME
    r.font.size = Pt(10.5)
    r.font.color.rgb = SLATE_TEXT_RGB


def _render_bullets(doc: Document, items: list[str]) -> None:
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(3.5)
        p.paragraph_format.line_spacing = 1.15
        colon_idx = item.find(": ")
        if 0 < colon_idx <= 70 and not item[:colon_idx].startswith("http"):
            lead = item[: colon_idx + 1]
            rest = item[colon_idx + 1 :]
            r_lead = p.add_run(lead)
            r_lead.font.name = FONT_NAME
            r_lead.font.size = Pt(10.5)
            r_lead.font.bold = True
            r_lead.font.color.rgb = NAVY_RGB

            r_rest = p.add_run(rest)
            r_rest.font.name = FONT_NAME
            r_rest.font.size = Pt(10.5)
            r_rest.font.color.rgb = SLATE_TEXT_RGB
        else:
            r = p.add_run(item)
            r.font.name = FONT_NAME
            r.font.size = Pt(10.5)
            r.font.color.rgb = SLATE_TEXT_RGB


def _render_callout(doc: Document, title: str, text: str) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    row = tbl.rows[0]
    _set_row_cant_split(row)
    cell = row.cells[0]
    cell.width = Inches(CONTENT_WIDTH_INCHES)
    _set_cell_shading(cell, CALLOUT_BG_HEX)
    _set_cell_margins(cell, top=110, bottom=110, left=160, right=140)
    _set_cell_borders(
        cell,
        top=(BORDER_HEX, 4),
        bottom=(BORDER_HEX, 4),
        left=(ACCENT_HEX, 24),
        right=(BORDER_HEX, 4),
    )

    p_title = cell.paragraphs[0]
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(3)
    rt = p_title.add_run(title)
    rt.font.name = FONT_NAME
    rt.font.size = Pt(10.5)
    rt.font.bold = True
    rt.font.color.rgb = NAVY_RGB

    p_body = cell.add_paragraph()
    p_body.paragraph_format.space_before = Pt(0)
    p_body.paragraph_format.space_after = Pt(0)
    p_body.paragraph_format.line_spacing = 1.15
    rb = p_body.add_run(text)
    rb.font.name = FONT_NAME
    rb.font.size = Pt(10)
    rb.font.color.rgb = SLATE_TEXT_RGB

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(4)


def _compute_col_widths(headers: list[str], rows: list[list[str]]) -> list[float]:
    n_cols = len(headers)
    if n_cols == 0:
        return []
    weights = []
    for col_idx in range(n_cols):
        max_len = len(str(headers[col_idx]))
        for row in rows:
            if col_idx < len(row):
                max_len = max(max_len, min(len(str(row[col_idx])), 60))
        weights.append(max(max_len, 8))
    total = sum(weights)
    raw = [CONTENT_WIDTH_INCHES * (w / total) for w in weights]
    min_w = 0.85 if n_cols <= 5 else 0.7
    clamped = [max(w, min_w) for w in raw]
    scale = CONTENT_WIDTH_INCHES / sum(clamped)
    return [w * scale for w in clamped]


def _render_table(doc: Document, headers: list[str], rows: list[list[str]]) -> None:
    if not headers:
        return
    n_cols = len(headers)
    col_widths = _compute_col_widths(headers, rows)

    tbl = doc.add_table(rows=len(rows) + 1, cols=n_cols)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER

    # Header row
    hdr_row = tbl.rows[0]
    _set_row_cant_split(hdr_row)
    _set_row_header(hdr_row)
    for col_idx, hdr_text in enumerate(headers):
        cell = hdr_row.cells[col_idx]
        cell.width = Inches(col_widths[col_idx])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        _set_cell_shading(cell, NAVY_HEX)
        _set_cell_margins(cell, top=80, bottom=80, left=100, right=100)
        _set_cell_borders(
            cell,
            top=(NAVY_HEX, 4),
            bottom=(NAVY_HEX, 4),
            left=(NAVY_HEX, 4),
            right=(NAVY_HEX, 4),
        )
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(str(hdr_text))
        r.font.name = FONT_NAME
        r.font.size = Pt(9.5)
        r.font.bold = True
        r.font.color.rgb = WHITE_RGB

    # Data rows
    for row_idx, row_data in enumerate(rows):
        row = tbl.rows[row_idx + 1]
        _set_row_cant_split(row)
        bg = ALT_ROW_HEX if row_idx % 2 == 1 else WHITE_HEX
        for col_idx in range(n_cols):
            val = str(row_data[col_idx]) if col_idx < len(row_data) else ""
            cell = row.cells[col_idx]
            cell.width = Inches(col_widths[col_idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            _set_cell_shading(cell, bg)
            _set_cell_margins(cell, top=70, bottom=70, left=100, right=100)
            _set_cell_borders(
                cell,
                top=(BORDER_HEX, 4),
                bottom=(BORDER_HEX, 4),
                left=(BORDER_HEX, 4),
                right=(BORDER_HEX, 4),
            )
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.1
            r = p.add_run(val)
            r.font.name = FONT_NAME
            r.font.size = Pt(9.5)
            if col_idx == 0:
                r.font.bold = True
                r.font.color.rgb = NAVY_RGB
            else:
                r.font.color.rgb = SLATE_TEXT_RGB

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(4)


def build_document(output_path: Path = OUTPUT_PATH) -> Path:
    """Assemble and save the complete GeoDueDiligence Word document."""
    doc = Document()
    _configure_styles(doc)
    _configure_page_layout(doc)

    sections = get_part1_sections() + get_part2_sections()
    _add_cover_page(doc, sections)

    for sec_idx, section in enumerate(sections):
        if sec_idx > 0:
            doc.add_page_break()
        _render_heading1(doc, section["title"])
        for block in section["blocks"]:
            btype = block["type"]
            if btype == "heading2":
                _render_heading2(doc, block["text"])
            elif btype == "paragraph":
                _render_paragraph(doc, block["text"])
            elif btype == "bullets":
                _render_bullets(doc, block["items"])
            elif btype == "callout":
                _render_callout(doc, block["title"], block["text"])
            elif btype == "table":
                _render_table(doc, block["headers"], block["rows"])
            else:
                raise ValueError(f"Unsupported block type: {btype}")

    doc.save(str(output_path))
    return output_path


def verify_document(path: Path = OUTPUT_PATH) -> tuple[int, int, float]:
    """Re-open the generated .docx and return (paragraph_count, table_count, size_kb)."""
    reopened = Document(str(path))
    para_count = len(reopened.paragraphs)
    table_count = len(reopened.tables)
    size_kb = os.path.getsize(path) / 1024.0
    print(f"Generated: {path}")
    print(f"Paragraphs: {para_count}")
    print(f"Tables: {table_count}")
    print(f"File size: {size_kb:.2f} KB")
    return para_count, table_count, size_kb


if __name__ == "__main__":
    out = build_document()
    verify_document(out)
