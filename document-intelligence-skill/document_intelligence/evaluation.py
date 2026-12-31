import json
from pathlib import Path


def _normalize(value):
    return " ".join(value.casefold().split())


def _concept_labels(graph):
    return {
        _normalize(node["label"])
        for node in graph.get("nodes", [])
        if node.get("type") == "concept"
    }


def _relationship_triplets(graph):
    node_by_id = {
        node["id"]: node
        for node in graph.get("nodes", [])
    }
    return {
        (
            _normalize(node_by_id[relationship["source"]]["label"]),
            relationship["type"],
            _normalize(node_by_id[relationship["target"]]["label"]),
        )
        for relationship in graph.get("relationships", [])
        if relationship["source"] in node_by_id
        and relationship["target"] in node_by_id
    }


def _precision_recall(expected, actual):
    expected = {_normalize(item) for item in expected}
    actual = set(actual)
    true_positive = len(expected & actual)
    precision = true_positive / len(actual) if actual else 0.0
    recall = true_positive / len(expected) if expected else 0.0
    return {
        "precision": precision,
        "recall": recall,
        "true_positive": true_positive,
        "expected": len(expected),
        "actual": len(actual),
    }


def evaluate_graph(graph, dataset):
    cases = dataset.get("cases", [dataset])
    expected_concepts = [
        concept
        for case in cases
        for concept in case.get("expected_concepts", [])
    ]
    expected_relationships = [
        relationship
        for case in cases
        for relationship in case.get("expected_relationships", [])
    ]
    actual_concepts = _concept_labels(graph)
    actual_relationships = _relationship_triplets(graph)
    normalized_expected_relationships = {
        (
            _normalize(item["source"]),
            item["type"],
            _normalize(item["target"]),
        )
        for item in expected_relationships
    }
    relationship_true_positive = len(
        normalized_expected_relationships & actual_relationships
    )
    relationship_precision = (
        relationship_true_positive / len(actual_relationships)
        if actual_relationships
        else 0.0
    )
    relationship_recall = (
        relationship_true_positive / len(normalized_expected_relationships)
        if normalized_expected_relationships
        else 0.0
    )
    evidence_verified = 0
    evidence_total = 0
    document_ids = {
        document["document_id"]
        for document in graph.get("documents", [])
    }
    for node in graph.get("nodes", []):
        for source in node.get("source_references", []):
            evidence_total += 1
            if source.get("document_id") in document_ids and source.get("location"):
                evidence_verified += 1
    for relationship in graph.get("relationships", []):
        for evidence in relationship.get("evidence", []):
            evidence_total += 1
            if evidence.get("document_id") in document_ids and evidence.get("location"):
                evidence_verified += 1
    return {
        "concepts": _precision_recall(expected_concepts, actual_concepts),
        "relationships": {
            "precision": relationship_precision,
            "recall": relationship_recall,
            "true_positive": relationship_true_positive,
            "expected": len(normalized_expected_relationships),
            "actual": len(actual_relationships),
        },
        "source_evidence": {
            "verified": evidence_verified,
            "total": evidence_total,
            "ratio": evidence_verified / evidence_total if evidence_total else 0.0,
        },
    }


def load_dataset(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))
