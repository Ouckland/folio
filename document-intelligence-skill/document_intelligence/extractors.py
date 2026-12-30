import re
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from docx import Document as DocxDocument
from docx.oxml.text.paragraph import CT_P
from docx.oxml.table import CT_Tbl
from docx.table import Table
from docx.text.paragraph import Paragraph

from .models import RawExtraction


def _warning(code, message, location=None):
    warning = {"code": code, "message": message}
    if location:
        warning["location"] = location
    return warning


def _error(code, message, location=None):
    error = {"code": code, "message": message}
    if location:
        error["location"] = location
    return error


def _block(kind, text, location, section_path=None, heading_level=None, order=0):
    return {
        "kind": kind,
        "text": text,
        "location": location,
        "section_path": section_path or [],
        "heading_level": heading_level,
        "order": order,
    }


class BaseExtractor:
    format = ""

    def extract(self, path, document_id):
        raise NotImplementedError


class PDFExtractor(BaseExtractor):
    format = "pdf"

    def extract(self, path, document_id):
        raw = RawExtraction(metadata={"extractor": "pypdf"})
        try:
            reader = PdfReader(str(path), strict=False)
            if reader.is_encrypted:
                raw.errors.append(_error(
                    "password_protected",
                    "Password-protected PDFs are not supported.",
                ))
                return raw
            raw.metadata["page_count"] = len(reader.pages)
            order = 0
            for page_number, page in enumerate(reader.pages, start=1):
                location = {"type": "page", "page_number": page_number}
                raw.blocks.append(_block(
                    "page",
                    "",
                    location,
                    order=order,
                ))
                order += 1
                try:
                    text = page.extract_text() or ""
                except Exception as error:
                    raw.errors.append(_error(
                        "page_extraction_failed",
                        str(error),
                        location,
                    ))
                    continue
                paragraphs = [
                    paragraph.strip()
                    for paragraph in re.split(r"\n\s*\n+", text.strip())
                    if paragraph.strip()
                ]
                if not paragraphs:
                    raw.warnings.append(_warning(
                        "empty_page",
                        "No extractable text was found on this page.",
                        location,
                    ))
                    continue
                for paragraph in paragraphs:
                    raw.blocks.append(_block(
                        "paragraph",
                        paragraph,
                        location,
                        order=order,
                    ))
                    order += 1
            if not any(block["kind"] == "paragraph" for block in raw.blocks):
                raw.warnings.append(_warning(
                    "no_text",
                    "No text was extracted. The PDF may be scanned; OCR is not supported in Phase 2.",
                ))
        except (PdfReadError, OSError, ValueError, EOFError) as error:
            raw.errors.append(_error("corrupted_pdf", str(error)))
        return raw


class DOCXExtractor(BaseExtractor):
    format = "docx"

    def extract(self, path, document_id):
        raw = RawExtraction(metadata={"extractor": "python-docx"})
        try:
            document = DocxDocument(str(path))
            section_path = []
            order = 0
            for child in document.element.body.iterchildren():
                if isinstance(child, CT_P):
                    paragraph = Paragraph(child, document)
                    text = paragraph.text.strip()
                    if not text:
                        continue
                    style_name = paragraph.style.name if paragraph.style else ""
                    heading_match = re.match(r"Heading\s+([1-6])", style_name, re.I)
                    heading_level = int(heading_match.group(1)) if heading_match else None
                    if heading_level:
                        section_path = section_path[:heading_level - 1] + [text]
                        location = {
                            "type": "section",
                            "section_title": text,
                            "section_path": section_path.copy(),
                        }
                        raw.blocks.append(_block(
                            "heading",
                            text,
                            location,
                            section_path.copy(),
                            heading_level,
                            order,
                        ))
                    else:
                        location = {
                            "type": "section",
                            "section_title": section_path[-1] if section_path else "",
                            "section_path": section_path.copy(),
                        }
                        raw.blocks.append(_block(
                            "paragraph",
                            text,
                            location,
                            section_path.copy(),
                            order=order,
                        ))
                    order += 1
                elif isinstance(child, CT_Tbl):
                    table = Table(child, document)
                    rows = []
                    for row in table.rows:
                        rows.append(" | ".join(cell.text.strip() for cell in row.cells))
                    text = "\n".join(rows).strip()
                    if text:
                        location = {
                            "type": "section",
                            "section_title": section_path[-1] if section_path else "",
                            "section_path": section_path.copy(),
                        }
                        raw.blocks.append(_block(
                            "table",
                            text,
                            location,
                            section_path.copy(),
                            order=order,
                        ))
                        order += 1
            if not raw.blocks:
                raw.warnings.append(_warning(
                    "empty_document",
                    "The DOCX document contains no extractable paragraphs or tables.",
                ))
        except (OSError, ValueError, KeyError) as error:
            raw.errors.append(_error("corrupted_docx", str(error)))
        return raw


class TXTExtractor(BaseExtractor):
    format = "txt"

    def extract(self, path, document_id):
        raw = RawExtraction(metadata={"extractor": "utf-8-text"})
        try:
            data = path.read_bytes()
        except OSError as error:
            raw.errors.append(_error("file_unreadable", str(error)))
            return raw
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                text = data.decode("cp1252")
                raw.metadata["encoding"] = "cp1252"
                raw.warnings.append(_warning(
                    "fallback_encoding",
                    "UTF-8 decoding failed; cp1252 fallback was used.",
                ))
            except UnicodeDecodeError as error:
                raw.errors.append(_error("decode_failed", str(error)))
                return raw
        else:
            raw.metadata["encoding"] = "utf-8-sig"
        if not text.strip():
            raw.warnings.append(_warning("empty_document", "The text document is empty."))
            return raw
        order = 0
        paragraph_lines = []
        start_line = 1
        for line_number, line in enumerate(text.splitlines(), start=1):
            if line.strip():
                if not paragraph_lines:
                    start_line = line_number
                paragraph_lines.append(line.strip())
            elif paragraph_lines:
                raw.blocks.append(_block(
                    "paragraph",
                    " ".join(paragraph_lines),
                    {"type": "line", "line_number": start_line},
                    order=order,
                ))
                order += 1
                paragraph_lines = []
        if paragraph_lines:
            raw.blocks.append(_block(
                "paragraph",
                " ".join(paragraph_lines),
                {"type": "line", "line_number": start_line},
                order=order,
            ))
        return raw


class MarkdownExtractor(BaseExtractor):
    format = "md"

    def extract(self, path, document_id):
        raw = RawExtraction(metadata={"extractor": "markdown-heading-parser"})
        try:
            text = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as error:
            raw.errors.append(_error("decode_failed", str(error)))
            return raw
        except OSError as error:
            raw.errors.append(_error("file_unreadable", str(error)))
            return raw
        if not text.strip():
            raw.warnings.append(_warning("empty_document", "The Markdown document is empty."))
            return raw

        section_path = []
        order = 0
        paragraph_lines = []
        paragraph_line = 1
        in_fence = False
        code_lines = []
        code_line = 1

        def flush_paragraph():
            nonlocal order, paragraph_lines
            if not paragraph_lines:
                return
            location = {
                "type": "section",
                "section_title": section_path[-1] if section_path else "",
                "section_path": section_path.copy(),
                "line_number": paragraph_line,
            }
            raw.blocks.append(_block(
                "paragraph",
                " ".join(paragraph_lines),
                location,
                section_path.copy(),
                order=order,
            ))
            order += 1
            paragraph_lines = []

        for line_number, line in enumerate(text.splitlines(), start=1):
            if line.strip().startswith("```") or line.strip().startswith("~~~"):
                if in_fence:
                    raw.blocks.append(_block(
                        "code",
                        "\n".join(code_lines),
                        {
                            "type": "line",
                            "line_number": code_line,
                            "section_path": section_path.copy(),
                        },
                        section_path.copy(),
                        order=order,
                    ))
                    order += 1
                    code_lines = []
                    in_fence = False
                else:
                    flush_paragraph()
                    in_fence = True
                    code_line = line_number + 1
                continue
            if in_fence:
                code_lines.append(line)
                continue
            heading = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)
            if heading:
                flush_paragraph()
                level = len(heading.group(1))
                title = heading.group(2).strip()
                section_path = section_path[:level - 1] + [title]
                location = {
                    "type": "section",
                    "section_title": title,
                    "section_path": section_path.copy(),
                    "line_number": line_number,
                }
                raw.blocks.append(_block(
                    "heading",
                    title,
                    location,
                    section_path.copy(),
                    level,
                    order,
                ))
                order += 1
                continue
            list_item = re.match(r"^\s*(?:[-*+]|\d+\.)\s+(.+)$", line)
            if list_item:
                flush_paragraph()
                location = {
                    "type": "section",
                    "section_title": section_path[-1] if section_path else "",
                    "section_path": section_path.copy(),
                    "line_number": line_number,
                }
                raw.blocks.append(_block(
                    "list_item",
                    list_item.group(1).strip(),
                    location,
                    section_path.copy(),
                    order=order,
                ))
                order += 1
                continue
            if not line.strip():
                flush_paragraph()
                continue
            if not paragraph_lines:
                paragraph_line = line_number
            paragraph_lines.append(line.strip())
        flush_paragraph()
        if in_fence:
            raw.warnings.append(_warning(
                "unclosed_code_fence",
                "The Markdown document has an unclosed code fence.",
            ))
        return raw
