#!/usr/bin/env python3
"""Прямое создание DOCX средствами python-docx по выданному заданию."""

from pathlib import Path
from copy import deepcopy
import re
from zipfile import ZipFile

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt, RGBColor
from lxml import etree


ROOT = Path(__file__).resolve().parents[1]
FONT = "Times New Roman"
TITLE = "Процедура смены паролей различных типов на технических средствах"
TITLE_SOURCE = ROOT / "task/examples/malyshev.docx"


def set_font(style, size=14):
    style.font.name = FONT
    style.font.size = Pt(size)
    style.font.color.rgb = RGBColor(0, 0, 0)
    fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for attr in list(fonts.attrib):
        if attr.rsplit("}", 1)[-1].lower().endswith("theme"):
            del fonts.attrib[attr]
    for key in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn(f"w:{key}"), FONT)
    for border in list(style.element.iter(qn("w:pBdr"))):
        border.getparent().remove(border)


def inline(paragraph, text):
    for token in re.split(r"(\*\*.*?\*\*)", text):
        if not token:
            continue
        if token.startswith("**"):
            paragraph.add_run(token[2:-2]).bold = True
        else:
            paragraph.add_run(token)


def add_dash_paragraph(doc, text):
    """Обычный абзац с тире и выступом, без нумерации Word."""
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    fmt = paragraph.paragraph_format
    fmt.left_indent = Cm(1.75)
    fmt.first_line_indent = Cm(-0.5)
    fmt.tab_stops.add_tab_stop(Cm(1.75))
    fmt.line_spacing = 1.5
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(0)
    fmt.keep_together = True
    fmt.keep_with_next = text.endswith(";")
    paragraph.add_run("–\t" + text)
    return paragraph


def add_table(doc, markdown):
    rows = [[cell.strip() for cell in line.strip().strip("|").split("|")]
            for line in markdown.splitlines()]
    rows = [rows[0], *rows[2:]]
    table = doc.add_table(rows=len(rows), cols=3)
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    widths = (40, 86, 44)
    for column, width in zip(table.columns, widths):
        column.width = Mm(width)
    props = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = OxmlElement(f"w:{edge}")
        for attr, value in (("val", "single"), ("sz", "4"), ("color", "000000")):
            border.set(qn(f"w:{attr}"), value)
        borders.append(border)
    props.append(borders)
    margins = OxmlElement("w:tblCellMar")
    for edge in ("top", "left", "bottom", "right"):
        margin = OxmlElement(f"w:{edge}")
        margin.set(qn("w:w"), "70" if edge in ("top", "bottom") else "90")
        margin.set(qn("w:type"), "dxa")
        margins.append(margin)
    props.append(margins)
    for index, (row, values) in enumerate(zip(table.rows, rows)):
        trpr = row._tr.get_or_add_trPr()
        trpr.append(OxmlElement("w:cantSplit"))
        if index == 0:
            trpr.append(OxmlElement("w:tblHeader"))
        for cell, value, width in zip(row.cells, values, widths):
            cell.width = Mm(width)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = 1.5
            p.paragraph_format.keep_with_next = index == 0
            p.paragraph_format.keep_together = True
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if index == 0 else WD_ALIGN_PARAGRAPH.LEFT
            run = p.add_run(value)
            run.bold = index == 0


def copy_title_from_example(output):
    """Перенести исходные абзацы титула, заменив только тему и автора."""
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    source = Document(TITLE_SOURCE)
    cover = []
    for element in source.element.body:
        text = "".join(element.xpath(".//w:t/text()"))
        if text.strip().upper() == "ВВЕДЕНИЕ":
            break
        cover.append(deepcopy(element))

    def replace_text(paragraph, value):
        nodes = paragraph.xpath(".//w:t")
        nodes[0].text = value
        for node in nodes[1:]:
            node.text = ""

    replace_text(cover[9], f"«{TITLE}»")
    replace_text(cover[13], "Шибаев Иван Дмитриевич, ")

    # Сохранить содержимое заполненных полей, не перенося списки старых групп.
    for paragraph in cover:
        for control in list(paragraph.xpath(".//w:sdt")):
            parent = control.getparent()
            index = parent.index(control)
            content = control.find(qn("w:sdtContent"))
            for child in list(content):
                parent.insert(index, child)
                index += 1
            parent.remove(control)
        ppr = paragraph.get_or_add_pPr()
        pstyle = OxmlElement("w:pStyle")
        pstyle.set(qn("w:val"), "SourceCoverNormal")
        ppr.insert(0, pstyle)

    cover_style = deepcopy(source.styles["Normal"].element)
    cover_style.attrib.pop(qn("w:default"), None)
    cover_style.set(qn("w:styleId"), "SourceCoverNormal")
    cover_style.find(qn("w:name")).set(qn("w:val"), "Титульный лист из работы Малышева")
    defaults = source.styles.element.find(qn("w:docDefaults"))
    for kind in ("pPr", "rPr"):
        inherited = defaults.find(f"w:{kind}Default/w:{kind}", ns)
        target = cover_style.find(qn(f"w:{kind}"))
        if target is None:
            target = OxmlElement(f"w:{kind}")
            cover_style.append(target)
        if inherited is not None:
            for item in inherited:
                if target.find(item.tag) is None:
                    target.append(deepcopy(item))

    with ZipFile(output) as archive:
        entries = [(info, archive.read(info.filename)) for info in archive.infolist()]
    parts = {info.filename: data for info, data in entries}
    document = etree.fromstring(parts["word/document.xml"])
    body = document.find("w:body", ns)
    introduction = next(e for e in body if "".join(e.xpath(".//w:t/text()", namespaces=ns)) == "Введение")
    for element in list(body)[:body.index(introduction)]:
        body.remove(element)
    page_break = OxmlElement("w:p")
    run = OxmlElement("w:r")
    br = OxmlElement("w:br")
    br.set(qn("w:type"), "page")
    run.append(br)
    page_break.append(run)
    for index, element in enumerate([*cover, page_break]):
        body.insert(index, element)
    styles = etree.fromstring(parts["word/styles.xml"])
    styles.append(cover_style)
    for name, element in (("word/document.xml", document), ("word/styles.xml", styles)):
        parts[name] = etree.tostring(element, xml_declaration=True, encoding="UTF-8", standalone=True)
    temporary = output.with_suffix(".tmp.docx")
    with ZipFile(temporary, "w") as archive:
        for info, _ in entries:
            archive.writestr(info, parts[info.filename])
    temporary.replace(output)


def main():
    doc = Document()
    doc.core_properties.title = TITLE
    doc.core_properties.subject = "Программно-аппаратные средства защиты информации"
    doc.core_properties.author = "Шибаев Иван Дмитриевич"
    doc.core_properties.language = "ru-RU"
    section = doc.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.left_margin, section.right_margin = Mm(30), Mm(10)
    section.top_margin, section.bottom_margin = Mm(15), Mm(15)
    section.footer_distance = Mm(7)
    section.different_first_page_header_footer = True

    for name in ("Normal", "Title", "Subtitle", "Heading 1", "Heading 2"):
        set_font(doc.styles[name])
    normal = doc.styles["Normal"]
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.first_line_indent = Cm(1.25)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.widow_control = True
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    lang = OxmlElement("w:lang")
    lang.set(qn("w:val"), "ru-RU")
    normal.element.get_or_add_rPr().append(lang)
    heading = doc.styles["Heading 1"]
    heading.font.bold = True
    heading.paragraph_format.first_line_indent = Cm(0)
    heading.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    heading.paragraph_format.space_before = Pt(6)
    heading.paragraph_format.space_after = Pt(0)
    heading.paragraph_format.line_spacing = 1.5
    heading.paragraph_format.keep_with_next = True
    heading.paragraph_format.keep_together = True
    doc.styles["Title"].font.bold = True
    doc.styles["Title"].font.size = Pt(16)

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.paragraph_format.first_line_indent = Cm(0)
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)

    doc.add_page_break()

    in_conclusion = False
    after_table = False
    for block in ROOT.joinpath("report.md").read_text(encoding="utf-8").strip().split("\n\n"):
        if block.startswith("# "):
            title = block[2:]
            p = doc.add_paragraph(title, style="Heading 1")
            if title == "Введение":
                p.paragraph_format.space_before = Pt(0)
            in_conclusion = title == "Заключение"
        elif block.startswith("|"):
            add_table(doc, block)
            after_table = True
        elif block.startswith("– "):
            add_dash_paragraph(doc, block[2:])
        else:
            p = doc.add_paragraph()
            if after_table:
                p.paragraph_format.space_before = Pt(6)
                after_table = False
            if block.startswith("Таблица 1"):
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                p.paragraph_format.first_line_indent = Cm(0)
                p.paragraph_format.keep_with_next = True
                p.paragraph_format.keep_together = True
            elif "приведены в таблице 1" in block:
                p.paragraph_format.keep_with_next = True
            elif block.endswith("Задачи работы:"):
                p.paragraph_format.keep_with_next = True
            if in_conclusion:
                p.paragraph_format.keep_together = True
            inline(p, block.replace("\n", " "))

    output = ROOT / "report.docx"
    doc.save(output)
    copy_title_from_example(output)
    print(output)


if __name__ == "__main__":
    main()
