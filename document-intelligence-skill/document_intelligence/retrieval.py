import re
from collections import defaultdict
from dataclasses import dataclass


def _tokens(value):
    return {
        token
        for token in re.findall(r"[a-z0-9]+", value.casefold())
        if len(token) > 1
    }


def _source_key(source):
    return (
        source.get("document_id"),
        source.get("chunk_id"),
        source.get("block_id"),
        source.get("excerpt", ""),
        repr(source.get("location", {})),
    )


def _deduplicate_sources(sources):
    result = []
    seen = set()
    for source in sources:
        key = _source_key(source)
        if key in seen:
            continue
        seen.add(key)
        result.append(source)
    return result


@dataclass
class RetrievalContext:
    question: str
    mode: str
    concepts: list
    documents: list
    relationships: list
    evidence: list
    contradictions: list
    missing_evidence: bool

    def to_dict(self):
        return {
            "question": self.question,
            "mode": self.mode,
            "concepts": self.concepts,
            "documents": self.documents,
            "relationships": self.relationships,
            "evidence": self.evidence,
            "contradictions": self.contradictions,
            "missing_evidence": self.missing_evidence,
        }


class GraphRetriever:
    def __init__(self, graph):
        self.graph = graph
        self.nodes = graph.get("nodes", [])
        self.documents = graph.get("documents", [])
        self.relationships = graph.get("relationships", [])
        self.node_by_id = {node["id"]: node for node in self.nodes}
        self.document_by_id = {
            document["document_id"]: document
            for document in self.documents
        }
        self.concepts = [
            node for node in self.nodes if node.get("type") == "concept"
        ]
        self.concept_by_id = {
            concept["id"]: concept
            for concept in self.concepts
        }
        self.relationships_by_node = defaultdict(list)
        for relationship in self.relationships:
            self.relationships_by_node[relationship["source"]].append(relationship)
            self.relationships_by_node[relationship["target"]].append(relationship)
        self.alias_index = {}
        for concept in self.concepts:
            aliases = concept.get("properties", {}).get("aliases", [])
            names = [
                concept["label"],
                *aliases,
            ]
            for name in names:
                self.alias_index.setdefault(name.casefold(), concept["id"])

    def find_concept(self, query):
        query_key = query.strip().casefold()
        if query_key in self.alias_index:
            return self.concept_by_id.get(self.alias_index[query_key])
        exact = [
            concept
            for concept in self.concepts
            if concept["label"].casefold() == query_key
        ]
        if exact:
            return exact[0]
        query_tokens = _tokens(query)
        ranked = []
        for concept in self.concepts:
            label_tokens = _tokens(concept["label"])
            aliases = concept.get("properties", {}).get("aliases", [])
            alias_tokens = set().union(*(_tokens(alias) for alias in aliases)) if aliases else set()
            score = len(query_tokens & (label_tokens | alias_tokens))
            if query_key in concept["label"].casefold():
                score += 2
            if score:
                ranked.append((score, concept))
        return max(ranked, key=lambda item: item[0])[1] if ranked else None

    def search(self, query, limit=10):
        query_tokens = _tokens(query)
        query_key = query.strip().casefold()
        ranked = []
        for node in self.nodes:
            text = " ".join([
                node.get("label", ""),
                node.get("properties", {}).get("description", ""),
                node.get("properties", {}).get("definition", ""),
                " ".join(
                    node.get("properties", {}).get("aliases", [])
                ),
            ])
            node_tokens = _tokens(text)
            score = len(query_tokens & node_tokens)
            if query_key and query_key in text.casefold():
                score += 3
            if score:
                ranked.append((score, node))
        ranked.sort(key=lambda item: (-item[0], item[1]["id"]))
        return [node for _, node in ranked[:limit]]

    def related(self, concept_id, relationship_type=None):
        result = []
        for relationship in self.relationships_by_node.get(concept_id, []):
            if relationship_type and relationship.get("type") != relationship_type:
                continue
            other_id = (
                relationship["target"]
                if relationship["source"] == concept_id
                else relationship["source"]
            )
            other = self.node_by_id.get(other_id)
            if other:
                result.append((relationship, other))
        return result

    def evidence_for_concept(self, concept_id):
        concept = self.concept_by_id.get(concept_id)
        if not concept:
            return []
        return _deduplicate_sources(concept.get("source_references", []))

    def evidence_for_relationship(self, relationship):
        return _deduplicate_sources(relationship.get("evidence", []))

    def contradictions(self, concept_id=None):
        result = []
        for relationship in self.relationships:
            if relationship.get("type") != "contradicts":
                continue
            if concept_id and concept_id not in {
                relationship["source"],
                relationship["target"],
            }:
                continue
            result.append(relationship)
        return result

    def compare(self, first_concept_id, second_concept_id):
        first = self.concept_by_id.get(first_concept_id)
        second = self.concept_by_id.get(second_concept_id)
        if not first or not second:
            return None
        relationship = next(
            (
                item
                for item in self.relationships
                if {
                    item["source"],
                    item["target"],
                } == {first_concept_id, second_concept_id}
            ),
            None,
        )
        evidence = _deduplicate_sources(
            self.evidence_for_concept(first_concept_id)
            + self.evidence_for_concept(second_concept_id)
            + (self.evidence_for_relationship(relationship) if relationship else [])
        )
        return {
            "first": first,
            "second": second,
            "relationship": relationship,
            "evidence": evidence,
        }

    def context(self, question, mode="auto", concept_names=None):
        concept_names = concept_names or []
        concepts = []
        for name in concept_names:
            concept = self.find_concept(name)
            if concept:
                concepts.append(concept)
        if not concepts:
            search = self.search(question, limit=5)
            concepts = [
                node
                for node in search
                if node.get("type") == "concept"
            ]
        evidence = []
        relationships = []
        contradictions = []
        for concept in concepts:
            evidence.extend(self.evidence_for_concept(concept["id"]))
            relationships.extend(
                relationship
                for relationship, _ in self.related(concept["id"])
            )
            contradictions.extend(self.contradictions(concept["id"]))
        evidence = _deduplicate_sources(evidence)
        relationships = list({
            relationship["id"]: relationship
            for relationship in relationships
        }.values())
        contradictions = list({
            relationship["id"]: relationship
            for relationship in contradictions
        }.values())
        if mode == "compare" and len(concepts) >= 2:
            comparison = self.compare(concepts[0]["id"], concepts[1]["id"])
            if comparison:
                evidence = comparison["evidence"]
                if comparison["relationship"]:
                    relationships = [comparison["relationship"]]
        return RetrievalContext(
            question=question,
            mode=mode,
            concepts=[
                {
                    "id": concept["id"],
                    "label": concept["label"],
                    "definition": concept.get("properties", {}).get("definition", ""),
                    "description": concept.get("properties", {}).get("description", ""),
                    "aliases": concept.get("properties", {}).get("aliases", []),
                    "category": concept.get("properties", {}).get("category", ""),
                }
                for concept in concepts
            ],
            documents=[
                {
                    "document_id": document["document_id"],
                    "filename": document["filename"],
                    "format": document["format"],
                }
                for document in self.documents
                if any(
                    source.get("document_id") == document["document_id"]
                    for source in evidence
                )
            ],
            relationships=[
                {
                    "id": relationship["id"],
                    "source": relationship["source"],
                    "target": relationship["target"],
                    "type": relationship["type"],
                    "classification": relationship["classification"],
                    "explanation": relationship.get("explanation", ""),
                    "evidence": relationship.get("evidence", []),
                }
                for relationship in relationships
            ],
            evidence=evidence,
            contradictions=[
                {
                    "id": relationship["id"],
                    "source": relationship["source"],
                    "target": relationship["target"],
                    "explanation": relationship.get("explanation", ""),
                    "evidence": relationship.get("evidence", []),
                }
                for relationship in contradictions
            ],
            missing_evidence=not evidence,
        )
