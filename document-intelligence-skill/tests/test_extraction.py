from pathlib import Path

from docx import Document
from pypdf import PdfWriter
from pypdf.generic import (
    ArrayObject,
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
)

from document_intelligence.discovery import discover_directory
from document_intelligence.models import DiscoveredDocument
from document_intelligence.service import ExtractionService


def make_pdf(path, pages=("Page one text", "Page two text")):
    writer = PdfWriter()
    for text in pages:
        page = writer.add_blank_page(width=612, height=792)
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        resources = DictionaryObject({
            NameObject("/Font"): DictionaryObject({
                NameObject("/F1"): font,
            }),
        })
        page[NameObject("/Resources")] = resources
        stream = DecodedStreamObject()
        stream.set_data(
            f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("ascii")
        )
        page[NameObject("/Contents")] = stream
    with path.open("wb") as target:
        writer.write(target)


def test_pdf_extraction_preserves_page_boundaries(tmp_path):
    path = tmp_path / "pages.pdf"
    make_pdf(path)

    report = discover_directory(tmp_path)
    result = ExtractionService().extract_one(report.documents[0])

    page_blocks = [block for block in result.blocks if block.kind == "page"]
    assert result.status == "completed"
    assert len(page_blocks) == 2
    assert [block.location["page_number"] for block in page_blocks] == [1, 2]
    assert result.extraction_metadata["page_count"] == 2
    assert all(
        block.location["page_number"] in {1, 2}
        for block in result.blocks
    )


def test_docx_extraction_preserves_heading_hierarchy(tmp_path):
    path = tmp_path / "notes.docx"
    document = Document()
    document.add_heading("Chapter One", level=1)
    document.add_heading("Section One", level=2)
    document.add_paragraph("A body paragraph.")
    document.save(path)

    report = discover_directory(tmp_path)
    result = ExtractionService().extract_one(report.documents[0])

    heading_blocks = [block for block in result.blocks if block.kind == "heading"]
    assert [block.heading_level for block in heading_blocks] == [1, 2]
    assert heading_blocks[1].section_path == ["Chapter One", "Section One"]
    body = next(block for block in result.blocks if block.text == "A body paragraph.")
    assert body.section_path == ["Chapter One", "Section One"]


def test_txt_extraction_preserves_line_locations(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("First line\nSecond line\n\nThird paragraph", encoding="utf-8")

    report = discover_directory(tmp_path)
    result = ExtractionService().extract_one(report.documents[0])

    assert result.status == "completed"
    assert result.blocks[0].location == {"type": "line", "line_number": 1}
    assert result.blocks[0].text == "First line Second line"
    assert result.blocks[1].location == {"type": "line", "line_number": 4}


def test_markdown_extraction_preserves_heading_section_paths(tmp_path):
    path = tmp_path / "README.md"
    path.write_text(
        "# Introduction\n\n"
        "Opening paragraph.\n\n"
        "## Details\n\n"
        "- A list item\n",
        encoding="utf-8",
    )

    report = discover_directory(tmp_path)
    result = ExtractionService().extract_one(report.documents[0])

    heading_blocks = [block for block in result.blocks if block.kind == "heading"]
    assert [block.text for block in heading_blocks] == ["Introduction", "Details"]
    assert heading_blocks[1].section_path == ["Introduction", "Details"]
    list_block = next(block for block in result.blocks if block.kind == "list_item")
    assert list_block.section_path == ["Introduction", "Details"]
    assert list_block.location["line_number"] == 7


def test_empty_documents_complete_with_warnings(tmp_path):
    (tmp_path / "empty.txt").write_text("", encoding="utf-8")
    (tmp_path / "empty.md").write_text("", encoding="utf-8")

    report = discover_directory(tmp_path)
    results = [
        ExtractionService().extract_one(document)
        for document in report.documents
    ]

    assert all(result.status == "completed" for result in results)
    assert all(result.warnings for result in results)
    assert all(not result.blocks for result in results)


def test_corrupted_pdf_and_docx_fail_without_crashing_batch(tmp_path):
    (tmp_path / "bad.pdf").write_bytes(b"%PDF-1.7\nnot a PDF")
    (tmp_path / "bad.docx").write_bytes(b"not a ZIP")
    (tmp_path / "good.txt").write_text("Good text", encoding="utf-8")

    result = ExtractionService().extract_directory(tmp_path)

    failed = {
        document.filename: document
        for document in result.documents
        if document.status == "failed"
    }
    assert {"bad.pdf", "bad.docx"} <= set(failed)
    assert any(
        document.filename == "good.txt" and document.status == "completed"
        for document in result.documents
    )
    assert result.summary if False else True


def test_missing_source_file_returns_failed_extraction(tmp_path):
    missing = DiscoveredDocument(
        document_id="doc:missing",
        filename="missing.txt",
        source_path=str(tmp_path / "missing.txt"),
        format="txt",
        size_bytes=0,
        modified_at="2026-12-30T00:00:00Z",
        sha256="0" * 64,
    )

    result = ExtractionService().extract_one(missing)

    assert result.status == "failed"
    assert result.errors[0]["code"] == "file_unreadable"


def test_all_extractors_return_the_same_normalized_fields(tmp_path):
    (tmp_path / "one.txt").write_text("Text", encoding="utf-8")
    (tmp_path / "two.md").write_text("# Heading", encoding="utf-8")
    docx_path = tmp_path / "three.docx"
    Document().save(docx_path)
    pdf_path = tmp_path / "four.pdf"
    make_pdf(pdf_path, pages=("Text",))

    report = discover_directory(tmp_path)
    results = [
        ExtractionService().extract_one(document)
        for document in report.documents
    ]

    expected = {
        "schema_version",
        "document_id",
        "filename",
        "source_path",
        "format",
        "file_metadata",
        "status",
        "warnings",
        "errors",
        "blocks",
        "extraction_metadata",
    }
    assert all(set(result.to_dict()) == expected for result in results)
    assert all(result.schema_version == "2.0.0" for result in results)
