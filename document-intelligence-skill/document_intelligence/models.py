from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


EXTRACTION_SCHEMA_VERSION = "2.0.0"
SUPPORTED_FORMATS = {"pdf", "docx", "txt", "md"}


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass
class DiscoveredDocument:
    document_id: str
    filename: str
    source_path: str
    format: str
    size_bytes: int
    modified_at: str
    sha256: str
    duplicate_of: str | None = None
    duplicate_group: str | None = None
    status: str = "supported"
    error: str | None = None

    def to_dict(self):
        return asdict(self)


@dataclass
class DiscoveryReport:
    input_root: str
    started_at: str
    completed_at: str
    supported_formats: list[str] = field(default_factory=lambda: ["pdf", "docx", "txt", "md"])
    documents: list[DiscoveredDocument] = field(default_factory=list)
    unsupported_files: list[dict[str, Any]] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)
    duplicate_count: int = 0

    def to_dict(self):
        return {
            "input_root": self.input_root,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "supported_formats": self.supported_formats,
            "summary": {
                "discovered": len(self.documents) + len(self.unsupported_files),
                "supported": len(self.documents),
                "unsupported": len(self.unsupported_files),
                "inaccessible": sum(
                    1 for error in self.errors if error.get("code") == "inaccessible"
                ),
                "duplicates": self.duplicate_count,
            },
            "documents": [document.to_dict() for document in self.documents],
            "unsupported_files": self.unsupported_files,
            "errors": self.errors,
        }


@dataclass
class ExtractionBlock:
    block_id: str
    block_index: int
    kind: str
    text: str
    location: dict[str, Any]
    section_path: list[str] = field(default_factory=list)
    heading_level: int | None = None
    order: int = 0

    def to_dict(self):
        return asdict(self)


@dataclass
class ExtractionDocument:
    schema_version: str
    document_id: str
    filename: str
    source_path: str
    format: str
    file_metadata: dict[str, Any]
    status: str
    warnings: list[dict[str, Any]] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)
    blocks: list[ExtractionBlock] = field(default_factory=list)
    extraction_metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self):
        return {
            "schema_version": self.schema_version,
            "document_id": self.document_id,
            "filename": self.filename,
            "source_path": self.source_path,
            "format": self.format,
            "file_metadata": self.file_metadata,
            "status": self.status,
            "warnings": self.warnings,
            "errors": self.errors,
            "blocks": [block.to_dict() for block in self.blocks],
            "extraction_metadata": self.extraction_metadata,
        }


@dataclass
class ExtractionResult:
    schema_version: str
    input_root: str
    started_at: str
    completed_at: str
    discovery: DiscoveryReport
    documents: list[ExtractionDocument] = field(default_factory=list)

    def to_dict(self):
        return {
            "schema_version": self.schema_version,
            "input_root": self.input_root,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "discovery": self.discovery.to_dict(),
            "summary": {
                "documents": len(self.documents),
                "completed": sum(
                    1 for document in self.documents if document.status == "completed"
                ),
                "partial": sum(
                    1 for document in self.documents if document.status == "partial"
                ),
                "failed": sum(
                    1 for document in self.documents if document.status == "failed"
                ),
            },
            "documents": [document.to_dict() for document in self.documents],
        }


@dataclass
class RawExtraction:
    blocks: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[dict[str, Any]] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
