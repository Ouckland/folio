import hashlib
import json
import re
from difflib import SequenceMatcher

from .providers import ProviderError


RELATIONSHIP_TYPES = {
    "related_to", "explains", "contradicts", "depends_on", "example_of",
    "extends", "causes", "includes", "prerequisite_for", "part_of",
    "similar_to", "implements", "requires",
}


def _slug(value):
    slug = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return slug or "concept"


def _concept_id(name):
    return f"concept:{_slug(name)}"


def _stable_relationship_id(source, target, relationship_type):
    identity = f"{source}|{target}|{relationship_type}"
    return f"relationship:{hashlib.sha256(identity.encode()).hexdigest()[:24]}"


def _source_ref(evidence):
    location = evidence.get("location", {"type": "unknown"})
    ref = {
        "document_id": evidence["document_id"],
        "location": location,
    }
    if evidence.get("excerpt"):
        ref["excerpt"] = evidence["excerpt"]
    if evidence.get("section_path"):
        ref["section_path"] = list(evidence["section_path"])
        ref["heading"] = evidence["section_path"][-1]
    return ref


def _evidence_graph(evidence, classification):
    return {
        "document_id": evidence["document_id"],
        "location": evidence.get("location", {"type": "unknown"}),
        "excerpt": evidence.get("excerpt", ""),
        "supports": classification,
    }


def _validate_evidence(evidence, chunk_index):
    if not isinstance(evidence, dict):
        return False
    chunk_id = evidence.get("chunk_id")
    block_id = evidence.get("block_id")
    document_id = evidence.get("document_id")
    filename = evidence.get("filename")
    chunk = chunk_index.get(chunk_id)
    if (
        not chunk
        or chunk["document_metadata"]["document_id"] != document_id
        or chunk["document_metadata"]["filename"] != filename
    ):
        return False
    source = next(
        (
            source
            for source in chunk.get("source_blocks", [])
            if source.get("block_id") == block_id
        ),
        None,
    )
    if not source:
        return False
    excerpt = evidence.get("excerpt", "")
    source_text = source.get("text", "")
    if excerpt and excerpt not in source_text and excerpt not in chunk.get("content", ""):
        return False
    location = evidence.get("location")
    if location != source.get("location"):
        return False
    section_path = evidence.get("section_path")
    if section_path is not None and section_path != source.get("section_path", []):
        return False
    return True


def _validate_concept_response(response):
    if not isinstance(response, dict) or not isinstance(response.get("concepts"), list):
        raise ProviderError("Concept response must contain a concepts list.")
    concepts = []
    for item in response["concepts"]:
        if not isinstance(item, dict):
            raise ProviderError("Concept item must be an object.")
        name = item.get("canonical_name")
        evidence = item.get("evidence")
        aliases = item.get("aliases", [])
        if not isinstance(name, str) or not name.strip():
            raise ProviderError("Concept canonical_name must be a non-empty string.")
        if not isinstance(evidence, list):
            raise ProviderError("Concept evidence must be a list.")
        if not isinstance(aliases, list) or any(not isinstance(alias, str) for alias in aliases):
            raise ProviderError("Concept aliases must be a list of strings.")
        confidence = item.get("confidence", 0.5)
        if not isinstance(confidence, (int, float)) or isinstance(confidence, bool):
            confidence = 0.5
        concepts.append({
            "canonical_name": name.strip(),
            "description": item.get("description", "") if isinstance(item.get("description"), str) else "",
            "definition": item.get("definition", "") if isinstance(item.get("definition"), str) else "",
            "aliases": aliases,
            "category": item.get("category", "concept") if isinstance(item.get("category"), str) else "concept",
            "confidence": max(0.0, min(1.0, float(confidence))),
            "evidence": evidence,
        })
    return concepts


def _validate_relationship_response(response):
    if not isinstance(response, dict) or not isinstance(response.get("relationships"), list):
        raise ProviderError("Relationship response must contain a relationships list.")
    relationships = []
    for item in response["relationships"]:
        if not isinstance(item, dict):
            raise ProviderError("Relationship item must be an object.")
        evidence = item.get("evidence")
        if not isinstance(evidence, list):
            raise ProviderError("Relationship evidence must be a list.")
        if not isinstance(item.get("source"), str) or not isinstance(item.get("target"), str):
            raise ProviderError("Relationship source and target must be strings.")
        confidence = item.get("confidence", 0.5)
        if not isinstance(confidence, (int, float)) or isinstance(confidence, bool):
            confidence = 0.5
        relationships.append({
            "source": item["source"],
            "target": item["target"],
            "type": item.get("type"),
            "classification": item.get("classification", "inferred"),
            "explanation": item.get("explanation", "") if isinstance(item.get("explanation"), str) else "",
            "confidence": max(0.0, min(1.0, float(confidence))),
            "evidence": evidence,
        })
    return relationships


def _deduplicate(concepts):
    merged = []
    possible_matches = []
    for concept in concepts:
        name_key = concept["canonical_name"].casefold().strip()
        aliases = {
            alias.casefold().strip()
            for alias in concept.get("aliases", [])
        }
        match = None
        for candidate in merged:
            candidate_keys = {
                candidate["canonical_name"].casefold().strip(),
                *(alias.casefold().strip() for alias in candidate.get("aliases", [])),
            }
            if name_key in candidate_keys or aliases & candidate_keys:
                match = candidate
                break
        if match:
            match["evidence"].extend(concept["evidence"])
            match["aliases"] = list(dict.fromkeys(
                match.get("aliases", []) + concept.get("aliases", [])
            ))
            match["confidence"] = max(
                match["confidence"],
                concept["confidence"],
            )
            continue
        ambiguous = []
        for candidate in merged:
            similarity = SequenceMatcher(
                None,
                name_key,
                candidate["canonical_name"].casefold().strip(),
            ).ratio()
            if 0.82 <= similarity < 1:
                ambiguous.append(candidate["canonical_name"])
        if ambiguous:
            possible_matches.append({
                "concept": concept["canonical_name"],
                "possible_matches": ambiguous,
            })
        merged.append(concept)
    return merged, possible_matches


def _deduplicate_evidence(evidence_items):
    deduplicated = []
    seen = {}
    for evidence in evidence_items:
        key = (
            evidence.get("document_id"),
            evidence.get("filename"),
            evidence.get("block_id"),
            json.dumps(evidence.get("location", {}), sort_keys=True),
            evidence.get("excerpt", ""),
        )
        if key in seen:
            existing = seen[key]
            chunk_ids = existing.setdefault("chunk_ids", [])
            if existing.get("chunk_id") and existing["chunk_id"] not in chunk_ids:
                chunk_ids.append(existing["chunk_id"])
            if evidence.get("chunk_id") and evidence["chunk_id"] not in chunk_ids:
                chunk_ids.append(evidence["chunk_id"])
            existing["chunk_id"] = chunk_ids[0] if chunk_ids else existing.get("chunk_id")
            continue
        copied = dict(evidence)
        seen[key] = copied
        deduplicated.append(copied)
    return deduplicated


def _provider_prompt(task, chunks, concepts=None):
    payload = {
        "task": task,
        "chunks": chunks,
    }
    if concepts is not None:
        payload["concepts"] = concepts
    return json.dumps(payload, ensure_ascii=False)


def analyze_chunks(
    chunk_output,
    provider,
    progress_path=None,
    resume=False,
    start_index=0,
    max_chunks=None,
):
    all_chunks = [
        {
            **chunk,
            "document_metadata": document["document_metadata"],
        }
        for document in chunk_output["documents"]
        for chunk in document["chunks"]
    ]
    if start_index < 0:
        raise ValueError("start_index cannot be negative")
    if max_chunks is not None and max_chunks < 1:
        raise ValueError("max_chunks must be at least 1")
    chunks = all_chunks[start_index:]
    if max_chunks is not None:
        chunks = chunks[:max_chunks]
    chunk_index = {
        chunk["chunk_id"]: {
            **chunk,
            "document_metadata": chunk["document_metadata"],
        }
        for chunk in chunks
    }
    progress = {"completed": {}, "failed": {}, "relationship_response": None}
    if resume and progress_path:
        try:
            progress = json.loads(progress_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            progress = {"completed": {}, "failed": {}, "relationship_response": None}

    concepts = []
    errors = []
    for chunk in chunks:
        chunk_id = chunk["chunk_id"]
        if chunk_id in progress["completed"]:
            response = progress["completed"][chunk_id]
        else:
            try:
                response = provider.generate(
                    _provider_prompt("concept_extraction", [chunk]),
                )
                concepts_response = _validate_concept_response(response)
                response = {"concepts": concepts_response}
                progress["completed"][chunk_id] = response
                if progress_path:
                    progress_path.parent.mkdir(parents=True, exist_ok=True)
                    progress_path.write_text(
                        json.dumps(progress, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
            except Exception as error:
                errors.append({"code": "chunk_analysis_failed", "message": str(error), "chunk_id": chunk_id})
                progress["failed"][chunk_id] = str(error)
                if progress_path:
                    progress_path.parent.mkdir(parents=True, exist_ok=True)
                    progress_path.write_text(
                        json.dumps(progress, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
                continue
        for concept in response.get("concepts", []):
            evidence = [
                item
                for item in concept.get("evidence", [])
                if _validate_evidence(item, chunk_index)
            ]
            if not evidence:
                continue
            concepts.append({
                "canonical_name": concept.get("canonical_name", "").strip(),
                "description": concept.get("description", ""),
                "definition": concept.get("definition", ""),
                "aliases": concept.get("aliases", []),
                "category": concept.get("category", "concept"),
                "confidence": float(concept.get("confidence", 0.5)),
                "evidence": _deduplicate_evidence(evidence),
            })

    concepts, possible_matches = _deduplicate(concepts)
    for concept in concepts:
        concept["evidence"] = _deduplicate_evidence(concept["evidence"])
    concept_by_name = {
        concept["canonical_name"].casefold(): concept
        for concept in concepts
    }
    relationship_response = progress.get("relationship_response")
    if relationship_response is None:
        try:
            relationship_response = provider.generate(
                _provider_prompt(
                    "relationship_discovery",
                    chunks,
                    [
                        {
                            "canonical_name": concept["canonical_name"],
                            "evidence": concept["evidence"],
                        }
                        for concept in concepts
                    ],
                ),
            )
            relationship_response = {
                "relationships": _validate_relationship_response(relationship_response)
            }
            progress["relationship_response"] = relationship_response
            if progress_path:
                progress_path.parent.mkdir(parents=True, exist_ok=True)
                progress_path.write_text(
                    json.dumps(progress, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
        except Exception as error:
            errors.append({"code": "relationship_analysis_failed", "message": str(error)})
            relationship_response = {"relationships": []}

    relationships = []
    seen_relationships = set()
    for relationship in relationship_response.get("relationships", []):
        source = concept_by_name.get(str(relationship.get("source", "")).casefold())
        target = concept_by_name.get(str(relationship.get("target", "")).casefold())
        relationship_type = relationship.get("type")
        evidence = [
            item
            for item in relationship.get("evidence", [])
            if _validate_evidence(item, chunk_index)
        ]
        if (
            not source
            or not target
            or source["canonical_name"].casefold() == target["canonical_name"].casefold()
            or relationship_type not in RELATIONSHIP_TYPES
            or not evidence
        ):
            continue
        key = (
            source["canonical_name"].casefold(),
            target["canonical_name"].casefold(),
            relationship_type,
        )
        if key in seen_relationships:
            continue
        seen_relationships.add(key)
        relationships.append({
            "source": source["canonical_name"],
            "target": target["canonical_name"],
            "type": relationship_type,
            "classification": relationship.get("classification", "inferred"),
            "explanation": relationship.get("explanation", ""),
            "confidence": float(relationship.get("confidence", 0.5)),
            "evidence": _deduplicate_evidence(evidence),
        })
    return {
        "concepts": concepts,
        "relationships": relationships,
        "possible_matches": possible_matches,
        "errors": errors,
        "completed_chunks": len(progress["completed"]),
        "failed_chunks": len(progress["failed"]),
        "limited": len(chunks) < len(all_chunks),
        "start_index": start_index,
        "max_chunks": max_chunks,
    }
