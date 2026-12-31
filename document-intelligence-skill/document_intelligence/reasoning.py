import json
import re

from .providers import ProviderError
from .retrieval import GraphRetriever


VALID_STATUSES = {"answered", "insufficient_evidence", "contradictory"}


def _validate_answer_evidence(evidence, context_evidence):
    if not isinstance(evidence, list):
        raise ProviderError("Answer evidence must be a list.")
    for item in evidence:
        if not isinstance(item, dict):
            raise ProviderError("Answer evidence items must be objects.")
        document_id = item.get("document_id")
        location = item.get("location")
        excerpt = item.get("excerpt", "")
        matched = False
        for source in context_evidence:
            if source.get("document_id") != document_id:
                continue
            if location != source.get("location"):
                continue
            source_excerpt = source.get("excerpt", "")
            if (
                not excerpt
                or not source_excerpt
                or excerpt in source_excerpt
                or source_excerpt in excerpt
            ):
                matched = True
                break
        if not matched:
            raise ProviderError("Answer evidence was not found in retrieved context.")
    return evidence


def _validate_answer_response(response, context_evidence=None, context=None):
    if not isinstance(response, dict):
        raise ProviderError("Answer response must be a JSON object.")
    answer = response.get("answer")
    status = response.get("status")
    confidence = response.get("confidence")
    evidence = response.get("evidence", [])
    external = response.get("external_knowledge_used", False)
    if not isinstance(answer, str) or not answer.strip():
        raise ProviderError("Answer response must contain a non-empty answer.")
    if status not in VALID_STATUSES:
        raise ProviderError("Answer response has an invalid status.")
    if (
        not isinstance(confidence, (int, float))
        or isinstance(confidence, bool)
        or confidence < 0
        or confidence > 1
    ):
        raise ProviderError("Answer confidence must be between 0 and 1.")
    evidence = _validate_answer_evidence(evidence, context_evidence or [])
    if external is not False:
        raise ProviderError("Answer must not claim external knowledge.")
    if context:
        if context.get("missing_evidence") and status != "insufficient_evidence":
            raise ProviderError("Missing evidence requires insufficient_evidence status.")
        if context.get("contradictions") and status != "contradictory":
            raise ProviderError("Contradictory evidence requires contradictory status.")
        if status in {"answered", "contradictory"} and not evidence:
            raise ProviderError("Answered and contradictory responses require evidence.")
    return {
        "answer": answer.strip(),
        "status": status,
        "confidence": float(confidence),
        "evidence": evidence,
        "external_knowledge_used": False,
    }


def _prompt(task, context, question, history=None):
    return json.dumps({
        "task": task,
        "question": question,
        "history": history or [],
        "context": context,
    }, ensure_ascii=False)


def answer_question(
    graph,
    question,
    provider,
    mode="auto",
    concept_names=None,
    history=None,
):
    retriever = GraphRetriever(graph)
    context = retriever.context(
        question,
        mode=mode,
        concept_names=concept_names,
    )
    if context.missing_evidence:
        return {
            "answer": "No source-grounded evidence was found for this question.",
            "status": "insufficient_evidence",
            "confidence": 0,
            "evidence": [],
            "external_knowledge_used": False,
            "context": context.to_dict(),
        }
    try:
        response = provider.generate(
            _prompt("answer_question", context.to_dict(), question, history),
        )
        validated = _validate_answer_response(
            response,
            context_evidence=context.evidence,
            context=context.to_dict(),
        )
    except Exception as error:
        return {
            "answer": f"Answer generation failed: {error}",
            "status": "insufficient_evidence",
            "confidence": 0,
            "evidence": [],
            "external_knowledge_used": False,
            "context": context.to_dict(),
            "error": str(error),
        }
    return {
        **validated,
        "context": context.to_dict(),
    }


def answer_compare(
    graph,
    first_concept,
    second_concept,
    provider,
    history=None,
):
    return answer_question(
        graph,
        f"Compare {first_concept} and {second_concept}.",
        provider,
        mode="compare",
        concept_names=[first_concept, second_concept],
        history=history,
    )
