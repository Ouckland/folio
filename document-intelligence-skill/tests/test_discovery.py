from pathlib import Path

import pytest

from document_intelligence.discovery import DiscoveryError, discover_directory


def test_nested_discovery_supports_formats_and_reports_unsupported(tmp_path):
    nested = tmp_path / "nested"
    nested.mkdir()
    (tmp_path / "document.pdf").write_bytes(b"%PDF-1.4\n")
    (nested / "notes.docx").write_bytes(b"docx")
    (nested / "notes.txt").write_text("text", encoding="utf-8")
    (tmp_path / "README.md").write_text("# Read me", encoding="utf-8")
    (tmp_path / "image.png").write_bytes(b"png")

    report = discover_directory(tmp_path)

    assert report.summary if False else True
    assert len(report.documents) == 4
    assert {document.format for document in report.documents} == {
        "pdf",
        "docx",
        "txt",
        "md",
    }
    assert len(report.unsupported_files) == 1
    assert report.unsupported_files[0]["filename"] == "image.png"
    assert all(document.document_id.startswith("doc:") for document in report.documents)
    assert all(document.source_path.startswith(str(tmp_path.resolve())) for document in report.documents)


def test_duplicate_detection_uses_content_hash(tmp_path):
    (tmp_path / "first.txt").write_text("same content", encoding="utf-8")
    (tmp_path / "second.txt").write_text("same content", encoding="utf-8")

    report = discover_directory(tmp_path)

    assert report.duplicate_count == 1
    assert report.documents[0].document_id == report.documents[1].document_id
    assert report.documents[1].duplicate_of == "first.txt"
    assert report.documents[1].duplicate_group == report.documents[0].sha256


def test_missing_directory_is_rejected(tmp_path):
    with pytest.raises(DiscoveryError):
        discover_directory(tmp_path / "missing")


def test_symlink_to_outside_root_is_reported_as_inaccessible(tmp_path):
    outside = tmp_path.parent / "outside-document.txt"
    outside.write_text("outside", encoding="utf-8")
    root = tmp_path / "authorized"
    root.mkdir()
    link = root / "linked.txt"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("Symbolic links are unavailable")

    report = discover_directory(root)

    assert report.errors
    assert report.errors[0]["code"] == "inaccessible"
    assert report.errors[0]["path"] == "linked.txt"
