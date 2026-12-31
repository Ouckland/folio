# Phase 6 Completion Report

## Objective

Prepare the standalone skill for independent use through deterministic evaluation, filesystem/security hardening, host environment checks, and release packaging.

## Implemented

- Representative evaluation dataset.
- Concept precision/recall.
- Relationship precision/recall.
- Source-evidence verification ratio.
- Evaluation CLI and report JSON.
- Authorized input-root validation.
- Output target validation.
- Source-overwrite protection.
- Symbolic-link output protection.
- Host Python/platform/module report.
- Required module validation.
- Standalone release zip.
- SHA-256 release manifest.
- Release exclusion for `.env`, `.venv`, caches, generated graphs, and test artifacts.
- Evaluation, hardening, and packaging CLI tests.
- Final installation, usage, limitation, and distribution documentation.

## CLI

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_graph.py knowledge-graph.json --dataset evaluation\dataset.json --output evaluation-report.json --pretty

.\.venv\Scripts\python.exe scripts\check_hardening.py --input-root C:\authorized\documents --output C:\authorized\output\knowledge-graph.json --pretty

.\.venv\Scripts\python.exe scripts\package_release.py --output document-intelligence-skill-release.zip
```

## Known limitations

- Evaluation metrics compare labels and relationship triplets; they do not measure factual correctness or semantic nuance.
- Real-provider quality is not evaluated without a configured real provider.
- The representative dataset is intentionally small.
- Host environment checks do not test every compatible Agent Skills host.
- Release packaging does not sign the zip or create a package registry release.
- No Celery/Redis infrastructure, vector database, or Folio adapter was introduced.
