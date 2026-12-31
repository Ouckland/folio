from document_intelligence.hardening_cli import main


def test_hardening_cli_reports_host_environment():
    exit_code = main(["--pretty"])
    assert exit_code == 0
