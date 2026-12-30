import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path

from jsonschema import Draft202012Validator


SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schemas" / "knowledge-graph.schema.json"


def _slug(value):
    slug = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return slug or "node"


def _graph_id():
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"graph:{stamp}-{hashlib.sha256(stamp.encode()).hexdigest()[:8]}"


def _source_ref(evidence):
    ref = {
        "document_id": evidence["document_id"],
        "location": evidence.get("location", {"type": "unknown"}),
    }
    if evidence.get("excerpt"):
        ref["excerpt"] = evidence["excerpt"]
    if evidence.get("section_path"):
        ref["section_path"] = list(evidence["section_path"])
        ref["heading"] = evidence["section_path"][-1]
    for key in ("filename", "chunk_id", "chunk_ids", "block_id"):
        if evidence.get(key):
            ref[key] = evidence[key]
    if evidence.get("original_location"):
        ref["original_location"] = evidence["original_location"]
    return ref


def _evidence(evidence, classification):
    item = {
        "document_id": evidence["document_id"],
        "location": evidence.get("location", {"type": "unknown"}),
        "excerpt": evidence.get("excerpt", ""),
        "supports": classification,
    }
    for key in ("filename", "chunk_id", "chunk_ids", "block_id"):
        if evidence.get(key):
            item[key] = evidence[key]
    if evidence.get("original_location"):
        item["original_location"] = evidence["original_location"]
    if evidence.get("section_path"):
        item["section_path"] = list(evidence["section_path"])
    return item


def build_graph(chunk_output, analysis, provider_name="mock", title="Document knowledge graph"):
    documents = chunk_output["documents"]
    document_metadata = {
        document["document_metadata"]["document_id"]: document["document_metadata"]
        for document in documents
    }
    nodes = []
    relationships = []
    graph_documents = []

    for document_id, metadata in document_metadata.items():
        file_metadata = metadata["file_metadata"]
        graph_documents.append({
            "document_id": document_id,
            "title": metadata["filename"],
            "filename": metadata["filename"],
            "format": metadata["format"],
            "sha256": file_metadata["sha256"],
            "metadata": {
                "source_path": metadata["source_path"],
                "size_bytes": file_metadata.get("size_bytes"),
                "modified_at": file_metadata.get("modified_at"),
            },
        })
        nodes.append({
            "id": f"document:{_slug(document_id)}",
            "type": "document",
            "label": metadata["filename"],
            "properties": {"document_id": document_id},
            "source_references": [{
                "document_id": document_id,
                "location": {"type": "unknown"},
                "excerpt": metadata["filename"],
            }],
        })

    section_ids = {}
    for document in documents:
        metadata = document["document_metadata"]
        for chunk in document["chunks"]:
            for source in chunk["source_blocks"]:
                section_path = source.get("section_path", [])
                if not section_path:
                    continue
                key = (metadata["document_id"], tuple(section_path))
                if key in section_ids:
                    continue
                section_identity = "|".join([
                    metadata["document_id"],
                    *section_path,
                ])
                section_digest = hashlib.sha256(
                    section_identity.encode("utf-8")
                ).hexdigest()[:16]
                section_id = (
                    f"section:{_slug(metadata['document_id'])}-"
                    f"{_slug(section_path[-1])}-{section_digest}"
                )
                section_ids[key] = section_id
                nodes.append({
                    "id": section_id,
                    "type": "section",
                    "label": section_path[-1],
                    "properties": {
                        "document_id": metadata["document_id"],
                        "section_path": list(section_path),
                    },
                    "source_references": [{
                        "document_id": metadata["document_id"],
                        "location": source.get("location", {"type": "section"}),
                        "excerpt": source.get("text", ""),
                        "heading": section_path[-1],
                    }],
                })

    concept_ids = {}
    used_concept_ids = set()
    for concept in analysis["concepts"]:
        base_id = f"concept:{_slug(concept['canonical_name'])}"
        concept_id = base_id
        if concept_id in used_concept_ids:
            digest = hashlib.sha256(concept["canonical_name"].encode()).hexdigest()[:8]
            concept_id = f"{base_id}-{digest}"
        used_concept_ids.add(concept_id)
        concept_ids[concept["canonical_name"].casefold()] = concept_id
        nodes.append({
            "id": concept_id,
            "type": "concept",
            "label": concept["canonical_name"],
            "properties": {
                "description": concept.get("description", ""),
                "definition": concept.get("definition", ""),
                "aliases": concept.get("aliases", []),
                "category": concept.get("category", "concept"),
                "confidence": concept.get("confidence", 0.5),
            },
            "source_references": [
                _source_ref(evidence)
                for evidence in concept["evidence"]
            ],
        })
        document_evidence = {}
        for evidence in concept["evidence"]:
            document_evidence.setdefault(evidence["document_id"], []).append(evidence)
        for document_id, evidence_items in document_evidence.items():
            document_node = f"document:{_slug(document_id)}"
            relationships.append({
                "id": f"relationship:{hashlib.sha256((document_node + concept_id).encode()).hexdigest()[:24]}",
                "source": document_node,
                "target": concept_id,
                "type": "related_to",
                "classification": "explicit",
                "explanation": "The document contains evidence discussing this concept.",
                "evidence": [
                    _evidence(evidence, "explicit")
                    for evidence in evidence_items
                ],
                "confidence": {
                    "value": concept.get("confidence", 0.5),
                    "basis": "direct_text_evidence",
                },
            })

    for relationship in analysis["relationships"]:
        source_id = concept_ids.get(relationship["source"].casefold())
        target_id = concept_ids.get(relationship["target"].casefold())
        if not source_id or not target_id:
            continue
        classification = relationship.get("classification", "inferred")
        relationships.append({
            "id": f"relationship:{hashlib.sha256((source_id + target_id + relationship['type']).encode()).hexdigest()[:24]}",
            "source": source_id,
            "target": target_id,
            "type": relationship["type"],
            "classification": classification,
            "explanation": relationship.get("explanation", ""),
            "evidence": [
                _evidence(evidence, classification)
                for evidence in relationship["evidence"]
            ],
            "confidence": {
                "value": relationship.get("confidence", 0.5),
                "basis": "semantic_inference" if classification == "inferred" else "direct_text_evidence",
            },
        })

    graph = {
        "schema_version": "1.0.0",
        "graph_metadata": {
            "graph_id": _graph_id(),
            "title": title,
            "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "generator": "document-intelligence-skill",
            "generator_version": "3.0.0",
            "language": "en",
            "tags": ["document-intelligence", provider_name],
        },
        "processing_metadata": {
            "status": "partial" if analysis["errors"] or analysis.get("limited") else "completed",
            "started_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "completed_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "input_root": "chunk-output",
            "warnings": [
                f"Possible duplicate concept: {item['concept']} with {item['possible_matches']}"
                for item in analysis["possible_matches"]
            ] + (
                [
                    f"Processing limited to chunks from index {analysis['start_index']}; "
                    f"max_chunks={analysis['max_chunks']}."
                ]
                if analysis.get("limited")
                else []
            ),
            "errors": analysis["errors"],
        },
        "documents": graph_documents,
        "nodes": nodes,
        "relationships": relationships,
    }
    schema = __import__("json").loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    errors = list(Draft202012Validator(schema).iter_errors(graph))
    if errors:
        raise ValueError(
            "Generated graph failed schema validation: "
            + "; ".join(error.message for error in errors[:10])
        )
    return graph
