import json
from pathlib import Path

import pytest

from document_intelligence.visualization import (
    VisualizationError,
    render_html,
    render_mermaid,
    render_outputs,
    render_text,
    validate_graph,
)


SKILL_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_PATH = SKILL_ROOT / "examples" / "example-knowledge-graph.json"


@pytest.fixture
def graph():
    return json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))


def test_mermaid_contains_nodes_relationships_and_source_comments(graph):
    mermaid = render_mermaid(graph)
    assert "flowchart LR" in mermaid
    assert "document_course_notes" in mermaid
    assert "concept_active_recall" in mermaid
    assert "related_to" in mermaid
    assert "source:" in mermaid


def test_standalone_html_embeds_graph_and_source_inspector(graph):
    html = render_html(graph)
    assert "<!doctype html>" in html
    assert "application/json" in html
    assert "Knowledge graph inspector" in html
    assert "source_references" in html
    assert "Active recall" in html
    assert "const esc=" in html


def test_text_fallback_contains_evidence_and_locations(graph):
    text = render_text(graph)
    assert "DOCUMENTS" in text
    assert "RELATIONSHIPS" in text
    assert "source:" in text
    assert "evidence:" in text
    assert "Active recall" in text


def test_render_outputs_writes_all_formats(tmp_path, graph):
    outputs = render_outputs(graph, tmp_path)
    assert set(outputs) == {"mermaid", "html", "text"}
    assert Path(outputs["mermaid"]).is_file()
    assert Path(outputs["html"]).is_file()
    assert Path(outputs["text"]).is_file()


def test_invalid_graph_rejected_without_global_schema_weakening(graph):
    graph["nodes"][0]["unexpected"] = True
    with pytest.raises(VisualizationError):
        validate_graph(graph)


def test_deterministic_mermaid_output(graph):
    assert render_mermaid(graph) == render_mermaid(graph)
