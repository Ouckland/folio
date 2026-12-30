import json

from document_intelligence.cli import main


def test_cli_discovers_extracts_and_writes_json(tmp_path):
    (tmp_path / "one.txt").write_text("One document.", encoding="utf-8")
    (tmp_path / "nested").mkdir()
    (tmp_path / "nested" / "two.md").write_text("# Two", encoding="utf-8")
    output = tmp_path / "output" / "extraction.json"

    exit_code = main([str(tmp_path), "--output", str(output), "--pretty"])

    assert exit_code == 0
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "2.0.0"
    assert payload["summary"]["documents"] == 2
    assert payload["discovery"]["summary"]["supported"] == 2
    assert len(payload["documents"]) == 2
