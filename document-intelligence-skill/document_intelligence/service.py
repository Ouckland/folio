from pathlib import Path

from .discovery import DiscoveryError, discover_directory
from .extractors import (
    DOCXExtractor,
    MarkdownExtractor,
    PDFExtractor,
    TXTExtractor,
)
from .models import (
    EXTRACTION_SCHEMA_VERSION,
    ExtractionDocument,
    ExtractionResult,
    utc_now,
)
from .normalization import normalize_extraction


EXTRACTORS = {
    "pdf": PDFExtractor(),
    "docx": DOCXExtractor(),
    "txt": TXTExtractor(),
    "md": MarkdownExtractor(),
}


class ExtractionService:
    def __init__(self, extractors=None):
        self.extractors = extractors or EXTRACTORS

    def extract_one(self, discovered):
        extractor = self.extractors.get(discovered.format)
        if extractor is None:
            return ExtractionDocument(
                schema_version=EXTRACTION_SCHEMA_VERSION,
                document_id=discovered.document_id,
                filename=discovered.filename,
                source_path=discovered.source_path,
                format=discovered.format,
                file_metadata={
                    "size_bytes": discovered.size_bytes,
                    "modified_at": discovered.modified_at,
                    "sha256": discovered.sha256,
                },
                status="failed",
                errors=[{
                    "code": "unsupported_format",
                    "message": f"No extractor is available for {discovered.format}.",
                }],
            )
        try:
            raw = extractor.extract(Path(discovered.source_path), discovered.document_id)
        except Exception as error:
            return ExtractionDocument(
                schema_version=EXTRACTION_SCHEMA_VERSION,
                document_id=discovered.document_id,
                filename=discovered.filename,
                source_path=discovered.source_path,
                format=discovered.format,
                file_metadata={
                    "size_bytes": discovered.size_bytes,
                    "modified_at": discovered.modified_at,
                    "sha256": discovered.sha256,
                },
                status="failed",
                errors=[{
                    "code": "extractor_exception",
                    "message": str(error),
                }],
            )
        return normalize_extraction(discovered, raw)

    def extract_directory(self, input_root):
        started_at = utc_now()
        discovery = discover_directory(input_root)
        documents = [
            self.extract_one(discovered)
            for discovered in discovery.documents
        ]
        return ExtractionResult(
            schema_version=EXTRACTION_SCHEMA_VERSION,
            input_root=discovery.input_root,
            started_at=started_at,
            completed_at=utc_now(),
            discovery=discovery,
            documents=documents,
        )


def extract_directory(input_root):
    return ExtractionService().extract_directory(input_root)
