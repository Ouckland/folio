import hashlib
import json
import zipfile
from pathlib import Path


EXCLUDED_PARTS = {
    ".venv",
    ".pytest_cache",
    "__pycache__",
    ".git",
}
EXCLUDED_SUFFIXES = {".pyc"}
EXCLUDED_NAMES = {
    ".env",
    "knowledge-graph.json",
    "test-chunks.json",
    "test-extraction.json",
    "test-knowledge-graph.json",
    "test-progress.json",
}
EXCLUDED_DIRECTORIES = {
    "test-documents",
    "personal-visualization",
    "phase4-example-output",
}


def _excluded(path):
    if any(part in EXCLUDED_PARTS for part in path.parts):
        return True
    if path.name in EXCLUDED_NAMES:
        return True
    if any(part in EXCLUDED_DIRECTORIES for part in path.parts):
        return True
    if path.name.startswith("llm-"):
        return True
    if path.name.startswith("personal-"):
        return True
    if path.name.startswith("phase5-"):
        return True
    if path.name.startswith("test-"):
        return True
    if path.name.startswith("knowledge-graph") and path.suffix.lower() == ".json":
        return True
    if path.suffix.lower() in EXCLUDED_SUFFIXES:
        return True
    return False


def create_release_package(skill_root, output_path):
    root = Path(skill_root).resolve()
    output = Path(output_path).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    files = sorted(
        path
        for path in root.rglob("*")
        if path.is_file()
        and not _excluded(path.relative_to(root))
        and path != output
    )
    manifest = {}
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            relative = path.relative_to(root)
            archive.write(path, relative.as_posix())
            manifest[relative.as_posix()] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
        manifest_bytes = json.dumps(
            manifest,
            indent=2,
            sort_keys=True,
        ).encode("utf-8")
        archive.writestr("RELEASE_MANIFEST.json", manifest_bytes)
    return {
        "output": str(output),
        "file_count": len(files),
        "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
    }
