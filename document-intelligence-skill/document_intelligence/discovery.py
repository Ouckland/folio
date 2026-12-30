import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path

from .models import (
    DiscoveredDocument,
    DiscoveryReport,
    SUPPORTED_FORMATS,
    utc_now,
)


FORMAT_BY_SUFFIX = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".txt": "txt",
    ".md": "md",
    ".markdown": "md",
}


class DiscoveryError(Exception):
    pass


def _hash_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _modified_at(stat_result):
    return datetime.fromtimestamp(stat_result.st_mtime, timezone.utc).isoformat().replace(
        "+00:00",
        "Z",
    )


def _outside_root(path, root):
    try:
        path.resolve(strict=False).relative_to(root)
        return False
    except (OSError, ValueError):
        return True


def discover_directory(input_root):
    started_at = utc_now()
    root = Path(input_root).expanduser()
    if not root.exists():
        raise DiscoveryError(f"Input directory does not exist: {root}")
    if not root.is_dir():
        raise DiscoveryError(f"Input path is not a directory: {root}")
    root = root.resolve()

    documents = []
    unsupported_files = []
    errors = []
    hashes = {}
    duplicate_count = 0

    for current_root, dirnames, filenames in os.walk(root, followlinks=False):
        current = Path(current_root)
        dirnames[:] = [
            dirname
            for dirname in dirnames
            if not (current / dirname).is_symlink()
        ]
        for filename in filenames:
            path = current / filename
            relative_path = path.relative_to(root).as_posix()
            try:
                if path.is_symlink() and _outside_root(path, root):
                    raise OSError("Symbolic link points outside the authorized root")
                if not path.is_file():
                    raise OSError("File is unavailable")
                stat_result = path.stat()
                sha256 = _hash_file(path)
            except OSError as error:
                errors.append({
                    "code": "inaccessible",
                    "message": str(error),
                    "path": relative_path,
                })
                continue

            suffix = path.suffix.lower()
            document_format = FORMAT_BY_SUFFIX.get(suffix)
            if document_format is None:
                unsupported_files.append({
                    "filename": path.name,
                    "path": relative_path,
                    "size_bytes": stat_result.st_size,
                    "modified_at": _modified_at(stat_result),
                    "reason": "unsupported_format",
                })
                continue

            document_id = f"doc:{sha256}"
            duplicate_of = hashes.get(sha256)
            if duplicate_of:
                duplicate_count += 1
            else:
                hashes[sha256] = relative_path
            documents.append(DiscoveredDocument(
                document_id=document_id,
                filename=path.name,
                source_path=str(path),
                format=document_format,
                size_bytes=stat_result.st_size,
                modified_at=_modified_at(stat_result),
                sha256=sha256,
                duplicate_of=duplicate_of,
                duplicate_group=sha256,
                status="supported",
            ))

    return DiscoveryReport(
        input_root=str(root),
        started_at=started_at,
        completed_at=utc_now(),
        supported_formats=sorted(SUPPORTED_FORMATS),
        documents=documents,
        unsupported_files=unsupported_files,
        errors=errors,
        duplicate_count=duplicate_count,
    )
