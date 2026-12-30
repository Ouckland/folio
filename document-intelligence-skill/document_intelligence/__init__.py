"""Standalone document discovery and extraction package."""

from .models import (
    DiscoveryReport,
    DiscoveredDocument,
    ExtractionDocument,
    ExtractionResult,
)
from .service import ExtractionService, extract_directory

__all__ = [
    "DiscoveryReport",
    "DiscoveredDocument",
    "ExtractionDocument",
    "ExtractionResult",
    "ExtractionService",
    "extract_directory",
]
