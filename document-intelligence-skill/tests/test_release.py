from document_intelligence.release import create_release_package


def test_release_package_excludes_env_and_generated_artifacts(tmp_path):
    root = tmp_path / "skill"
    root.mkdir()
    (root / "README.md").write_text("readme", encoding="utf-8")
    (root / ".env").write_text("SECRET=value", encoding="utf-8")
    (root / "knowledge-graph.json").write_text("{}", encoding="utf-8")
    (root / "test-chunks.json").write_text("{}", encoding="utf-8")
    (root / ".venv").mkdir()
    (root / ".venv" / "python.exe").write_text("ignored", encoding="utf-8")
    output = tmp_path / "release.zip"
    result = create_release_package(root, output)
    assert result["file_count"] == 1
    assert output.is_file()
