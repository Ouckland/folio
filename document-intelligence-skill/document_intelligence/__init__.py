"""Standalone document discovery and extraction package."""

from .models import (
    DiscoveryReport,
    DiscoveredDocument,
    ExtractionDocument,
    ExtractionResult,
)
from .chunking import (
    CHUNKING_SCHEMA_VERSION,
    CharacterTokenEstimator,
    ChunkingConfig,
    ChunkingError,
    TokenEstimator,
    chunk_extraction_output,
)
from .service import ExtractionService, extract_directory
from .providers import LLMProvider, MockProvider, OpenAICompatibleProvider, ProviderError
from .semantic import analyze_chunks
from .graph_builder import build_graph
from .graph_integrity import validate_graph_integrity
from .retrieval import GraphRetriever, RetrievalContext
from .reasoning import answer_compare, answer_question
from .evaluation import evaluate_graph, load_dataset
from .hardening import (
    HardeningError,
    host_environment_report,
    validate_authorized_root,
    validate_host_environment,
    validate_output_target,
)
from .release import create_release_package
from .visualization import (
    VISUALIZATION_SCHEMA_VERSION,
    VisualizationError,
    render_html,
    render_mermaid,
    render_outputs,
    render_text,
    validate_graph,
)

__all__ = [
    "DiscoveryReport",
    "DiscoveredDocument",
    "ExtractionDocument",
    "ExtractionResult",
    "CHUNKING_SCHEMA_VERSION",
    "CharacterTokenEstimator",
    "ChunkingConfig",
    "ChunkingError",
    "TokenEstimator",
    "chunk_extraction_output",
    "ExtractionService",
    "extract_directory",
    "LLMProvider",
    "MockProvider",
    "OpenAICompatibleProvider",
    "ProviderError",
    "analyze_chunks",
    "build_graph",
    "validate_graph_integrity",
    "GraphRetriever",
    "RetrievalContext",
    "answer_compare",
    "answer_question",
    "evaluate_graph",
    "load_dataset",
    "HardeningError",
    "host_environment_report",
    "validate_authorized_root",
    "validate_host_environment",
    "validate_output_target",
    "create_release_package",
    "VISUALIZATION_SCHEMA_VERSION",
    "VisualizationError",
    "render_html",
    "render_mermaid",
    "render_outputs",
    "render_text",
    "validate_graph",
]
