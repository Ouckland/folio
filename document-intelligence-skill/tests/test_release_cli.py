from document_intelligence.release_cli import main


def test_release_cli_creates_zip(tmp_path):
    output = tmp_path / "release.zip"
    exit_code = main([
        "--skill-root",
        str(tmp_path),
        "--output",
        str(output),
    ])
    assert exit_code == 0
    assert output.is_file()
