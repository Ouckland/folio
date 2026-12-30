import json


def validate_graph_integrity(graph):
    errors = []
    nodes = graph.get("nodes", [])
    relationships = graph.get("relationships", [])
    documents = graph.get("documents", [])
    node_ids = set()
    document_ids = {
        document.get("document_id")
        for document in documents
        if document.get("document_id")
    }

    for index, node in enumerate(nodes):
        node_id = node.get("id")
        if not node_id:
            errors.append({"code": "missing_node_id", "node_index": index})
        elif node_id in node_ids:
            errors.append({"code": "duplicate_node_id", "node_id": node_id})
        node_ids.add(node_id)
        if node.get("type") == "concept":
            definition = node.get("properties", {}).get("definition", "")
            if not isinstance(definition, str) or not definition.strip():
                errors.append({"code": "empty_concept_definition", "node_id": node_id})
        for evidence in node.get("source_references", []):
            if evidence.get("document_id") not in document_ids:
                errors.append({
                    "code": "evidence_document_not_found",
                    "node_id": node_id,
                    "document_id": evidence.get("document_id"),
                })

    relationship_ids = set()
    relationship_keys = set()
    for index, relationship in enumerate(relationships):
        relationship_id = relationship.get("id")
        if relationship_id in relationship_ids:
            errors.append({"code": "duplicate_relationship_id", "relationship_id": relationship_id})
        relationship_ids.add(relationship_id)
        source = relationship.get("source")
        target = relationship.get("target")
        if source == target:
            errors.append({"code": "self_relationship", "relationship_id": relationship_id})
        if source not in node_ids or target not in node_ids:
            errors.append({
                "code": "relationship_endpoint_not_found",
                "relationship_id": relationship_id,
                "source": source,
                "target": target,
            })
        key = (source, target, relationship.get("type"), relationship.get("classification"))
        if key in relationship_keys:
            errors.append({"code": "duplicate_relationship", "relationship_id": relationship_id})
        relationship_keys.add(key)
        confidence = relationship.get("confidence", {}).get("value")
        if (
            not isinstance(confidence, (int, float))
            or isinstance(confidence, bool)
            or confidence < 0
            or confidence > 1
        ):
            errors.append({"code": "invalid_confidence", "relationship_id": relationship_id})
        for evidence in relationship.get("evidence", []):
            if evidence.get("document_id") not in document_ids:
                errors.append({
                    "code": "evidence_document_not_found",
                    "relationship_id": relationship_id,
                    "document_id": evidence.get("document_id"),
                })
            if not evidence.get("location"):
                errors.append({
                    "code": "missing_evidence_location",
                    "relationship_id": relationship_id,
                })
    return errors
