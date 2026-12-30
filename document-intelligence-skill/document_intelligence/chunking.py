import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Any


CHUNKING_SCHEMA_VERSION = "2.1.0"
EXTRACTION_SCHEMA_VERSION = "2.0.0"


class TokenEstimator:
    """Replaceable token-counting interface."""

    def count(self, text):
        raise NotImplementedError


class CharacterTokenEstimator(TokenEstimator):
    """Character fallback. Approximation only; provider tokenizers differ."""

    name = "character"

    def __init__(self, chars_per_token=4):
        if chars_per_token < 1:
            raise ValueError("chars_per_token must be at least 1")
        self.chars_per_token = chars_per_token

    def count(self, text):
        return max(1, (len(text) + self.chars_per_token - 1) // self.chars_per_token)


@dataclass(frozen=True)
class ChunkingConfig:
    max_tokens: int = 1200
    overlap_tokens: int = 120
    chars_per_token: int = 4
    estimator_name: str = "character"

    def __post_init__(self):
        if self.max_tokens < 1:
            raise ValueError("max_tokens must be at least 1")
        if self.overlap_tokens < 0:
            raise ValueError("overlap_tokens cannot be negative")
        if self.chars_per_token < 1:
            raise ValueError("chars_per_token must be at least 1")


class ChunkingError(Exception):
    pass


def _json_key(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _stable_chunk_id(document_id, index, source_block_ids):
    identity = "|".join([
        document_id,
        str(index),
        ",".join(source_block_ids),
    ])
    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]
    return f"chunk:{digest}"


def _source_ref(block, segment_index=None, segment_count=None, segment_text=None):
    ref = {
        "block_id": block["block_id"],
        "block_index": block["block_index"],
        "kind": block["kind"],
        "location": block["location"],
        "section_path": block.get("section_path", []),
        "heading_level": block.get("heading_level"),
        "order": block.get("order", block["block_index"]),
        "text": segment_text if segment_text is not None else block.get("text", ""),
    }
    if segment_index is not None:
        ref["segment_index"] = segment_index
        ref["segment_count"] = segment_count
    return ref


def _location_key(location):
    return _json_key(location)


def _unique_locations(source_refs):
    locations = []
    seen = set()
    for ref in source_refs:
        key = _location_key(ref["location"])
        if key not in seen:
            seen.add(key)
            locations.append(ref["location"])
    return locations


def _boundary_changed(previous, current):
    previous_location = previous["location"]
    current_location = current["location"]
    if (
        previous_location.get("type") == "page"
        and current_location.get("type") == "page"
        and previous_location.get("page_number") != current_location.get("page_number")
    ):
        return True
    if previous.get("section_path", []) != current.get("section_path", []):
        return True
    return False


def _split_oversized_text(text, max_tokens, estimator):
    if not text:
        return [""]
    segments = []
    remaining = text
    while remaining:
        if estimator.count(remaining) <= max_tokens:
            segments.append(remaining)
            break
        low = 1
        high = len(remaining)
        largest = 1
        while low <= high:
            middle = (low + high) // 2
            if estimator.count(remaining[:middle]) <= max_tokens:
                largest = middle
                low = middle + 1
            else:
                high = middle - 1
        segment = remaining[:largest]
        if estimator.count(segment) > max_tokens:
            segment = remaining[0]
        segments.append(segment)
        remaining = remaining[len(segment):]
    return segments


def _build_base_chunks(document, config, estimator, warnings):
    blocks = sorted(
        document.get("blocks", []),
        key=lambda block: (
            block.get("order", block["block_index"]),
            block["block_index"],
        ),
    )
    if not blocks:
        warnings.append({
            "code": "empty_document",
            "message": "The document has no extraction blocks.",
        })
        return []

    chunks = []
    current_blocks = []
    current_text = []
    current_tokens = 0

    def flush():
        nonlocal current_blocks, current_text, current_tokens
        if not current_blocks:
            return
        source_refs = [_source_ref(block) for block in current_blocks]
        source_ids = list(dict.fromkeys(ref["block_id"] for ref in source_refs))
        chunks.append({
            "content": "\n\n".join(text for text in current_text if text),
            "source_refs": source_refs,
            "source_block_ids": source_ids,
            "source_locations": _unique_locations(source_refs),
            "source_block_count": len(source_refs),
            "estimated_tokens": current_tokens,
            "overlap_source_block_ids": [],
            "overlap_tokens": 0,
            "warning_codes": [],
        })
        current_blocks = []
        current_text = []
        current_tokens = 0

    for block in blocks:
        text = block.get("text", "")
        block_tokens = estimator.count(text)
        if block_tokens > config.max_tokens:
            flush()
            segments = _split_oversized_text(text, config.max_tokens, estimator)
            warnings.append({
                "code": "oversized_block_split",
                "message": (
                    f"Block {block['block_id']} exceeded the configured budget "
                    "and was split into traceable segments."
                ),
                "document_id": document["document_id"],
                "block_id": block["block_id"],
                "segment_count": len(segments),
            })
            for segment_index, segment in enumerate(segments):
                source_ref = _source_ref(
                    block,
                    segment_index=segment_index,
                    segment_count=len(segments),
                    segment_text=segment,
                )
                chunks.append({
                    "content": segment,
                    "source_refs": [source_ref],
                    "source_block_ids": [block["block_id"]],
                    "source_locations": [block["location"]],
                    "source_block_count": 1,
                    "estimated_tokens": estimator.count(segment),
                    "overlap_source_block_ids": [],
                    "overlap_tokens": 0,
                    "warning_codes": ["oversized_block_split"],
                })
            continue

        if current_blocks and _boundary_changed(current_blocks[-1], block):
            flush()
        separator_tokens = 1 if current_text else 0
        if current_blocks and current_tokens + separator_tokens + block_tokens > config.max_tokens:
            flush()
        current_blocks.append(block)
        current_text.append(text)
        current_tokens += (separator_tokens + block_tokens)

    flush()
    return chunks


def _apply_overlap(chunks, original_blocks, config, estimator, warnings):
    if config.overlap_tokens <= 0:
        return chunks
    block_by_id = {block["block_id"]: block for block in original_blocks}
    for index in range(1, len(chunks)):
        previous = chunks[index - 1]
        current = chunks[index]
        overlap_blocks = []
        overlap_tokens = 0
        for block_id in reversed(previous["source_block_ids"]):
            block = block_by_id.get(block_id)
            if block is None:
                continue
            block_tokens = estimator.count(block.get("text", ""))
            overlap_blocks.insert(0, block)
            overlap_tokens += block_tokens
            if overlap_tokens >= config.overlap_tokens:
                break
        if not overlap_blocks:
            continue
        overlap_text = "\n\n".join(
            block.get("text", "") for block in overlap_blocks if block.get("text", "")
        )
        overlap_refs = [_source_ref(block) for block in overlap_blocks]
        current["content"] = (
            f"{overlap_text}\n\n{current['content']}"
            if overlap_text and current["content"]
            else overlap_text or current["content"]
        )
        current["source_refs"] = overlap_refs + current["source_refs"]
        current["source_block_ids"] = list(dict.fromkeys(
            [ref["block_id"] for ref in current["source_refs"]]
        ))
        current["source_locations"] = _unique_locations(current["source_refs"])
        current["source_block_count"] = len(current["source_refs"])
        current["estimated_tokens"] = estimator.count(current["content"])
        current["overlap_source_block_ids"] = [
            block["block_id"] for block in overlap_blocks
        ]
        current["overlap_tokens"] = overlap_tokens
        if overlap_tokens > config.max_tokens:
            warnings.append({
                "code": "overlap_exceeds_chunk_budget",
                "message": (
                    "Overlap includes an indivisible block that exceeds the "
                    "configured maximum chunk budget."
                ),
                "chunk_index": index,
            })
    return chunks


def chunk_extraction_output(payload, config=None, estimator=None):
    config = config or ChunkingConfig()
    estimator = estimator or CharacterTokenEstimator(config.chars_per_token)
    if payload.get("schema_version") != EXTRACTION_SCHEMA_VERSION:
        raise ChunkingError(
            "Expected extraction schema_version 2.0.0, "
            f"received {payload.get('schema_version')!r}."
        )
    if not isinstance(payload.get("documents"), list):
        raise ChunkingError("Extraction output must contain a documents list.")

    warnings = []
    document_outputs = []
    for document in payload["documents"]:
        document_warnings = []
        original_blocks = document.get("blocks", [])
        base_chunks = _build_base_chunks(
            document,
            config,
            estimator,
            document_warnings,
        )
        base_chunks = _apply_overlap(
            base_chunks,
            original_blocks,
            config,
            estimator,
            document_warnings,
        )
        chunks = []
        for index, chunk in enumerate(base_chunks):
            source_ids = chunk["source_block_ids"]
            chunks.append({
                "chunk_id": _stable_chunk_id(
                    document["document_id"],
                    index,
                    source_ids,
                ),
                "chunk_index": index,
                "content": chunk["content"],
                "estimated_tokens": chunk["estimated_tokens"],
                "source_block_ids": source_ids,
                "source_blocks": chunk["source_refs"],
                "source_locations": chunk["source_locations"],
                "overlap_source_block_ids": chunk["overlap_source_block_ids"],
                "overlap_tokens": chunk["overlap_tokens"],
                "warning_codes": chunk["warning_codes"],
            })
        document_outputs.append({
            "document_metadata": {
                "document_id": document["document_id"],
                "filename": document["filename"],
                "source_path": document["source_path"],
                "format": document["format"],
                "file_metadata": document["file_metadata"],
            },
            "chunks": chunks,
            "warnings": document_warnings,
        })
        warnings.extend({
            "document_id": document["document_id"],
            **warning,
        } for warning in document_warnings)

    return {
        "schema_version": CHUNKING_SCHEMA_VERSION,
        "input_schema_version": EXTRACTION_SCHEMA_VERSION,
        "chunking_config": {
            "max_tokens": config.max_tokens,
            "overlap_tokens": config.overlap_tokens,
            "estimator": getattr(estimator, "name", config.estimator_name),
            "chars_per_token": config.chars_per_token,
        },
        "documents": document_outputs,
        "warnings": warnings,
    }
