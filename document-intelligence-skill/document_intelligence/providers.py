import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from difflib import SequenceMatcher
from urllib.parse import urljoin


class ProviderError(Exception):
    pass


class LLMProvider:
    name = "base"

    def generate(self, prompt, response_schema=None):
        raise NotImplementedError


@dataclass
class OpenAICompatibleProvider(LLMProvider):
    name = "openai"
    api_key: str = ""
    model: str = "gpt-4o-mini"
    base_url: str = "https://api.openai.com/v1"
    timeout: int = 60
    retries: int = 2

    @classmethod
    def from_environment(cls, model=None, base_url=None, api_key_env="DOCUMENT_INTELLIGENCE_API_KEY"):
        api_key = os.getenv(api_key_env, "").strip()
        if not api_key:
            raise ProviderError(
                f"Set {api_key_env} to use the real LLM provider."
            )
        return cls(
            api_key=api_key,
            model=model or os.getenv("DOCUMENT_INTELLIGENCE_MODEL", "gpt-4o-mini"),
            base_url=base_url or os.getenv(
                "DOCUMENT_INTELLIGENCE_BASE_URL",
                "https://api.openai.com/v1",
            ),
            timeout=int(os.getenv("DOCUMENT_INTELLIGENCE_TIMEOUT", "60")),
            retries=int(os.getenv("DOCUMENT_INTELLIGENCE_RETRIES", "2")),
        )

    def generate(self, prompt, response_schema=None):
        endpoint = urljoin(self.base_url.rstrip("/") + "/", "chat/completions")
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Return only valid JSON. Never invent source evidence. "
                        "Use evidence from the supplied chunks."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0,
            "response_format": {"type": "json_object"},
        }
        request = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        last_error = None
        for attempt in range(self.retries + 1):
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    body = json.loads(response.read().decode("utf-8"))
                content = body["choices"][0]["message"]["content"]
                return json.loads(content)
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as error:
                last_error = error
                if attempt < self.retries:
                    time.sleep(0.25 * (attempt + 1))
                    continue
                raise ProviderError(f"LLM request failed: {error}") from error
            except (json.JSONDecodeError, KeyError, IndexError, TypeError) as error:
                raise ProviderError(f"LLM returned malformed JSON: {error}") from error
        raise ProviderError(f"LLM request failed: {last_error}")


class MockProvider(LLMProvider):
    name = "mock"

    def generate(self, prompt, response_schema=None):
        payload = json.loads(prompt)
        task = payload.get("task")
        chunks = payload.get("chunks", [])
        if task == "concept_extraction":
            return self._concepts(chunks)
        if task == "relationship_discovery":
            return self._relationships(payload.get("concepts", []), chunks)
        if task == "answer_question":
            return self._answer(payload)
        raise ProviderError("Mock provider received an unsupported task.")

    def _concepts(self, chunks):
        concepts = []
        seen = set()
        for chunk in chunks:
            content = chunk.get("content", "")
            local_concepts = []
            for match in re.finditer(
                r"\b([A-Z][A-Za-z0-9-]*(?:[ \t]+[a-z][A-Za-z0-9-]*){0,3})[ \t]+(?:is|means|refers to)[ \t]+([^.!?]{10,180}[.!?])",
                content,
            ):
                name, definition = match.group(1), match.group(2).strip()
                evidence = self._evidence_for_excerpt(chunk, definition)
                if evidence:
                    self._add_concept(
                        concepts,
                        seen,
                        name,
                        "technical_term",
                        definition,
                        evidence,
                        chunk,
                    )
                    if name not in local_concepts:
                        local_concepts.append(name)
            action_patterns = [
                (r"\b([A-Z][A-Za-z0-9-]*(?:[ \t]+[a-z][A-Za-z0-9-]*){0,3})[ \t]+requires[ \t]+([a-z][A-Za-z0-9-]*(?:[ \t]+(?!(?:and|or|to|that|by|for|with|during)\b)[a-z][A-Za-z0-9-]*){0,5})", "requires"),
                (r"\b([A-Z][A-Za-z0-9-]*(?:[ \t]+[a-z][A-Za-z0-9-]*){0,3})[ \t]+strengthens[ \t]+([a-z][A-Za-z0-9-]*(?:[ \t]+(?!(?:and|or|to|that|by|for|with|during)\b)[a-z][A-Za-z0-9-]*){0,5})", "causes"),
                (r"\b([A-Z][A-Za-z0-9-]*(?:[ \t]+[a-z][A-Za-z0-9-]*){0,3})[ \t]+determines[ \t]+([a-z][A-Za-z0-9-]*(?:[ \t]+(?!(?:and|or|to|that|by|for|with|during)\b)[a-z][A-Za-z0-9-]*){0,5})", "causes"),
                (r"\b([A-Z][A-Za-z0-9-]*(?:[ \t]+[a-z][A-Za-z0-9-]*){0,3})[ \t]+schedules[ \t]+([a-z][A-Za-z0-9-]*(?:[ \t]+(?!(?:and|or|to|that|by|for|with|during)\b)[a-z][A-Za-z0-9-]*){0,5})", "causes"),
                (r"\b([A-Z][A-Za-z0-9-]*(?:[ \t]+[a-z][A-Za-z0-9-]*){0,3})[ \t]+improves[ \t]+([a-z][A-Za-z0-9-]*(?:[ \t]+(?!(?:and|or|to|that|by|for|with|during)\b)[a-z][A-Za-z0-9-]*){0,5})", "causes"),
                (r"\b([A-Z][A-Za-z0-9-]*(?:[ \t]+[a-z][A-Za-z0-9-]*){0,3})[ \t]+can be combined with[ \t]+([A-Z][A-Za-z0-9-]*(?:[ \t]+[a-z][A-Za-z0-9-]*){0,3})", "similar_to"),
            ]
            for pattern, relationship_type in action_patterns:
                for match in re.finditer(pattern, content, re.I):
                    source_name = match.group(1).strip()
                    target_name = match.group(2).strip()
                    if source_name.casefold() in {"it", "this", "that"}:
                        if not local_concepts:
                            continue
                        source_name = local_concepts[-1]
                    if len(source_name) < 4 or len(target_name) < 4:
                        continue
                    source_evidence = self._evidence_for_excerpt(chunk, source_name)
                    target_evidence = self._evidence_for_excerpt(chunk, target_name)
                    if not source_evidence or not target_evidence:
                        continue
                    source_definition = match.group(0)
                    self._add_concept(
                        concepts,
                        seen,
                        source_name,
                        "concept",
                        source_definition,
                        source_evidence,
                        chunk,
                    )
                    if source_name not in local_concepts:
                        local_concepts.append(source_name)
                    self._add_concept(
                        concepts,
                        seen,
                        target_name,
                        "concept",
                        source_definition,
                        target_evidence,
                        chunk,
                    )
                    if target_name not in local_concepts:
                        local_concepts.append(target_name)
        return {"concepts": concepts}

    def _add_concept(self, concepts, seen, name, category, definition, evidence, chunk):
        key = name.strip().casefold()
        if key in seen:
            return
        seen.add(key)
        concepts.append({
            "canonical_name": name.strip(),
            "description": definition or f"Concept discussed in {chunk['document_metadata']['filename']}.",
            "definition": definition,
            "aliases": [],
            "category": category,
            "confidence": 0.9 if definition else 0.7,
            "evidence": evidence,
        })

    def _evidence_for_excerpt(self, chunk, excerpt):
        for source in chunk.get("source_blocks", []):
            text = source.get("text", "")
            if excerpt and excerpt in text:
                return [{
                    "document_id": chunk["document_metadata"]["document_id"],
                    "filename": chunk["document_metadata"]["filename"],
                    "chunk_id": chunk["chunk_id"],
                    "block_id": source["block_id"],
                    "location": source["location"],
                    "section_path": source.get("section_path", []),
                    "excerpt": excerpt,
                }]
        return []

    def _relationships(self, concepts, chunks):
        relationships = []
        seen = set()
        by_chunk = {}
        for concept in concepts:
            for evidence in concept.get("evidence", []):
                evidence_chunk_ids = evidence.get("chunk_ids", [])
                if evidence.get("chunk_id"):
                    evidence_chunk_ids = [
                        evidence["chunk_id"],
                        *evidence_chunk_ids,
                    ]
                for evidence_chunk_id in dict.fromkeys(evidence_chunk_ids):
                    by_chunk.setdefault(evidence_chunk_id, []).append(concept)
        for chunk in chunks:
            chunk_concepts = by_chunk.get(chunk["chunk_id"], [])
            content = chunk.get("content", "")
            explicit_patterns = [
                (r"([A-Za-z][A-Za-z0-9 -]{1,40})[ \t]+depends on[ \t]+([A-Za-z][A-Za-z0-9 -]{1,40})", "depends_on"),
                (r"([A-Za-z][A-Za-z0-9 -]{1,40})[ \t]+requires[ \t]+([A-Za-z][A-Za-z0-9 -]{1,40})", "requires"),
                (r"([A-Za-z][A-Za-z0-9 -]{1,40})[ \t]+causes[ \t]+([A-Za-z][A-Za-z0-9 -]{1,40})", "causes"),
                (r"([A-Za-z][A-Za-z0-9 -]{1,40})[ \t]+contradicts[ \t]+([A-Za-z][A-Za-z0-9 -]{1,40})", "contradicts"),
                (r"([A-Za-z][A-Za-z0-9 -]{1,40})[ \t]+explains[ \t]+([A-Za-z][A-Za-z0-9 -]{1,40})", "explains"),
                (r"([A-Za-z][A-Za-z0-9 -]{1,40})[ \t]+extends[ \t]+([A-Za-z][A-Za-z0-9 -]{1,40})", "extends"),
                (r"([A-Za-z][A-Za-z0-9 -]{1,40})[ \t]+is an example of[ \t]+([A-Za-z][A-Za-z0-9 -]{1,40})", "example_of"),
                (r"([A-Za-z][A-Za-z0-9 -]{1,40})[ \t]+strengthens[ \t]+([A-Za-z][A-Za-z0-9 -]{1,40}?)(?=[ \t]+(?:and|or|to|that|by|for|with|during)\b|[.!?]|$)", "causes"),
                (r"([A-Za-z][A-Za-z0-9 -]{1,40})[ \t]+determines[ \t]+([A-Za-z][A-Za-z0-9 -]{1,40}?)(?=[ \t]+(?:and|or|to|that|by|for|with|during)\b|[.!?]|$)", "causes"),
                (r"([A-Za-z][A-Za-z0-9 -]{1,40})[ \t]+schedules[ \t]+([A-Za-z][A-Za-z0-9 -]{1,40}?)(?=[ \t]+(?:and|or|to|that|by|for|with|during)\b|[.!?]|$)", "causes"),
                (r"([A-Za-z][A-Za-z0-9 -]{1,40})[ \t]+improves[ \t]+([A-Za-z][A-Za-z0-9 -]{1,40}?)(?=[ \t]+(?:and|or|to|that|by|for|with|during)\b|[.!?]|$)", "causes"),
                (r"([A-Za-z][A-Za-z0-9 -]{1,40})[ \t]+can be combined with[ \t]+([A-Za-z][A-Za-z0-9 -]{1,40})", "similar_to"),
            ]
            for pattern, relationship_type in explicit_patterns:
                for match in __import__("re").finditer(pattern, content, __import__("re").I):
                    source_name = match.group(1).strip()
                    target_name = match.group(2).strip()
                    source = next((c for c in chunk_concepts if c["canonical_name"].casefold() == source_name.casefold()), None)
                    if source_name.casefold() in {"it", "this", "that"}:
                        source = chunk_concepts[0] if chunk_concepts else None
                    target = next((c for c in chunk_concepts if c["canonical_name"].casefold() == target_name.casefold()), None)
                    if not source or not target:
                        continue
                    evidence = [
                        item
                        for item in source["evidence"]
                        if chunk["chunk_id"] in {
                            item.get("chunk_id"),
                            *item.get("chunk_ids", []),
                        }
                    ]
                    target_evidence = [
                        item
                        for item in target["evidence"]
                        if chunk["chunk_id"] in {
                            item.get("chunk_id"),
                            *item.get("chunk_ids", []),
                        }
                    ]
                    if not evidence or not target_evidence:
                        continue
                    key = (source_name.casefold(), target_name.casefold(), relationship_type)
                    if key in seen:
                        continue
                    seen.add(key)
                    relationships.append({
                        "source": source["canonical_name"],
                        "target": target["canonical_name"],
                        "type": relationship_type,
                        "classification": "explicit",
                        "explanation": match.group(0),
                        "confidence": 0.95,
                        "evidence": evidence + target_evidence,
                    })
        return {"relationships": relationships}

    def _answer(self, payload):
        context = payload.get("context", {})
        concepts = context.get("concepts", [])
        evidence = context.get("evidence", [])
        relationships = context.get("relationships", [])
        contradictions = context.get("contradictions", [])
        question = payload.get("question", "")
        if context.get("missing_evidence") or not evidence:
            return {
                "answer": "No source-grounded evidence was found for this question.",
                "status": "insufficient_evidence",
                "confidence": 0,
                "evidence": [],
                "external_knowledge_used": False,
            }
        if contradictions:
            contradiction = contradictions[0]
            return {
                "answer": (
                    "Contradictory evidence was found. "
                    + contradiction.get("explanation", "")
                ).strip(),
                "status": "contradictory",
                "confidence": 0.85,
                "evidence": contradiction.get("evidence", []),
                "external_knowledge_used": False,
            }
        if context.get("mode") == "compare" and len(concepts) >= 2:
            first = concepts[0]
            second = concepts[1]
            answer = (
                f"{first['label']}: {first.get('definition') or first.get('description') or 'No definition was found.'} "
                f"{second['label']}: {second.get('definition') or second.get('description') or 'No definition was found.'}"
            )
        elif (
            re.search(r"\b(?:what is|define|describe|explain)\b", question, re.I)
            and concepts
        ):
            concept = concepts[0]
            answer = (
                concept.get("definition")
                or concept.get("description")
                or "No source-grounded definition was found."
            )
        elif relationships:
            relationship = relationships[0]
            answer = (
                f"{relationship['source']} {relationship['type']} "
                f"{relationship['target']}. "
                f"{relationship.get('explanation', '')}"
            ).strip()
        elif concepts:
            concept = concepts[0]
            answer = (
                concept.get("definition")
                or concept.get("description")
                or "No source-grounded definition was found."
            )
        else:
            answer = evidence[0].get("excerpt", "")
        return {
            "answer": answer,
            "status": "answered",
            "confidence": 0.85 if evidence else 0,
            "evidence": evidence,
            "external_knowledge_used": False,
        }
