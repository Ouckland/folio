from pathlib import Path

import pytest

from document_intelligence.hardening import (
    HardeningError,
    host_environment_report,
    validate_authorized_root,
    validate_output_target,
)


def test_authorized_root_and_output_target_are_validated(tmp_path):
    root = tmp_path / "documents"
    root.mkdir()
    output = tmp_path / "output" / "graph.json"
    assert validate_authorized_root(root) == root.resolve()
    assert validate_output_target(output, root) == output.resolve()


def test_output_cannot_overwrite_supported_source(tmp_path):
    root = tmp_path / "documents"
    root.mkdir()
    source = root / "source.txt"
    source.write_text("source", encoding="utf-8")
    with pytest.raises(HardeningError):
        validate_output_target(source, root)


def test_host_environment_report_has_python_and_modules():
    report = host_environment_report()
    assert report["python_supported"]
    assert report["modules"]["jsonschema"] != "missing"
