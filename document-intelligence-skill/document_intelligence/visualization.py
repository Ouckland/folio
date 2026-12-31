import html
import json
import re
from pathlib import Path

from jsonschema import Draft202012Validator


VISUALIZATION_SCHEMA_VERSION = "4.0.0"
SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schemas" / "knowledge-graph.schema.json"


class VisualizationError(Exception):
    pass


def _safe_id(value):
    return re.sub(r"[^A-Za-z0-9_]", "_", value)


def _escape_mermaid(value):
    return (
        str(value)
        .replace('"', "&quot;")
        .replace("[", "&#91;")
        .replace("]", "&#93;")
        .replace("{", "&#123;")
        .replace("}", "&#125;")
        .replace("\n", " ")
    )


def _source_summary(source):
    document_id = source.get("document_id", "")
    location = source.get("location", {})
    location_type = location.get("type", "unknown")
    detail = (
        location.get("page_number")
        or location.get("section_title")
        or location.get("line_number")
        or location.get("detail")
        or ""
    )
    return f"{document_id} {location_type} {detail}".strip()


def _node_shape(node):
    if node["type"] == "document":
        return "([{}])"
    if node["type"] == "section":
        return "[/{}\\]"
    return "[{}]"


def render_mermaid(graph):
    lines = [
        "flowchart LR",
        "    %% Document Intelligence Knowledge Graph",
        "    %% Source references are included in comments below each node/edge.",
    ]
    node_ids = {}
    for node in graph["nodes"]:
        node_id = _safe_id(node["id"])
        node_ids[node["id"]] = node_id
        label = _escape_mermaid(node["label"])
        shape = _node_shape(node)
        lines.append(f"    {node_id}{shape.format(label)}")
        for source in node.get("source_references", []):
            lines.append(f"    %% {node_id} source: {_escape_mermaid(_source_summary(source))}")
    for relationship in graph["relationships"]:
        source = node_ids.get(relationship["source"])
        target = node_ids.get(relationship["target"])
        if source is None or target is None:
            continue
        label = _escape_mermaid(
            relationship.get("label")
            or relationship.get("type", "related_to")
        )
        classification = relationship.get("classification", "")
        edge = "-->" if classification == "explicit" else "-.->"
        lines.append(f"    {source} {edge}|{label}| {target}")
        for evidence in relationship.get("evidence", []):
            lines.append(
                f"    %% edge {source}->{target} source: "
                f"{_escape_mermaid(_source_summary(evidence))}"
            )
    return "\n".join(lines) + "\n"


def render_text(graph):
    lines = [
        "Document Intelligence Knowledge Graph",
        f"Title: {graph['graph_metadata']['title']}",
        f"Schema: {graph['schema_version']}",
        "",
        "DOCUMENTS",
    ]
    for document in graph["documents"]:
        lines.append(
            f"- {document['document_id']} | {document['filename']} "
            f"| {document['format']} | sha256={document['sha256']}"
        )
    lines.extend(["", "NODES"])
    for node in graph["nodes"]:
        lines.append(
            f"- [{node['type']}] {node['id']} | {node['label']}"
        )
        for source in node.get("source_references", []):
            lines.append(
                f"  source: {_source_summary(source)}"
                f" | excerpt={source.get('excerpt', '')}"
            )
    lines.extend(["", "RELATIONSHIPS"])
    for relationship in graph["relationships"]:
        lines.append(
            f"- {relationship['source']} --"
            f"{relationship['type']}[{relationship['classification']}]--> "
            f"{relationship['target']} | {relationship.get('explanation', '')}"
        )
        for evidence in relationship.get("evidence", []):
            lines.append(
                f"  evidence: {_source_summary(evidence)}"
                f" | excerpt={evidence.get('excerpt', '')}"
            )
    return "\n".join(lines) + "\n"


HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root{font-family:Arial,sans-serif;color:#17202a;background:#f5f7fa}
body{margin:0;display:grid;grid-template-columns:minmax(0,1fr) 360px;height:100vh}
#map{position:relative;overflow:hidden;background:#eef2f5}
#svg{width:100%;height:100%;cursor:grab}
#svg.is-panning{cursor:grabbing}
.node{cursor:pointer}.node rect,.node ellipse,.node polygon{stroke:#263238;stroke-width:2;fill:#fff}
.node.document rect,.node.document ellipse{fill:#dce8f5}.node.section polygon{fill:#e8e5f5}
.node.concept rect{fill:#fff4d6}.node.is-selected rect,.node.is-selected ellipse,.node.is-selected polygon{stroke:#d35400;stroke-width:4}
.edge{cursor:pointer}.edge path{fill:none;stroke:#607d8b;stroke-width:2}.edge.inferred path{stroke-dasharray:6 5}
.edge.is-selected path{stroke:#d35400;stroke-width:4}.edge text{font-size:11px;fill:#37474f}
#inspector{overflow:auto;padding:20px;background:#fff;border-left:1px solid #ccd4db}
#inspector h1{font-size:22px;margin-top:0}.eyebrow{color:#607d8b;font-size:12px;text-transform:uppercase}
.source{border-top:1px solid #dce3e8;padding-top:10px;margin-top:10px;white-space:pre-wrap}
.controls{position:absolute;top:12px;left:12px;display:flex;gap:6px;z-index:2}
.controls button{padding:8px 12px;border:1px solid #b0bec5;background:#fff;cursor:pointer}
@media(max-width:760px){body{grid-template-columns:1fr;grid-template-rows:minmax(55vh,1fr) 45vh}#inspector{border-left:0;border-top:1px solid #ccd4db}}
</style>
</head>
<body>
<main id="map">
<div class="controls"><button id="zoom-in">+</button><button id="zoom-out">−</button><button id="reset">Reset</button></div>
<svg id="svg" role="group" aria-label="Interactive knowledge graph"></svg>
</main>
<aside id="inspector"><p class="eyebrow">Knowledge graph inspector</p><h1 id="detail-title">Select a node or relationship</h1><div id="detail"></div></aside>
<script id="graph-data" type="application/json">__GRAPH_JSON__</script>
<script>
const graph=JSON.parse(document.getElementById("graph-data").textContent);
const svg=document.getElementById("svg"), detail=document.getElementById("detail"), title=document.getElementById("detail-title");
const ns="http://www.w3.org/2000/svg";
let scale=1,panX=0,panY=0,panning=false,start=null;
const nodeById=new Map(graph.nodes.map(n=>[n.id,n]));
const create=(name,a={})=>{const e=document.createElementNS(ns,name);Object.entries(a).forEach(([k,v])=>e.setAttribute(k,v));return e};
const esc=v=>String(v??"").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;").replaceAll("'","&#39;");
const pos=new Map();
const columns=Math.max(1,Math.ceil(Math.sqrt(graph.nodes.length)));
graph.nodes.forEach((n,i)=>pos.set(n.id,{x:120+(i%columns)*210,y:90+Math.floor(i/columns)*150}));
const layer=create("g",{id:"layer"});svg.append(layer);
const sourceText=s=>`${s.document_id||""} · ${s.location?.type||"unknown"} · ${s.location?.page_number||s.location?.section_title||s.location?.line_number||s.location?.detail||""}`;
const showSource=s=>`<div class="source"><strong>${esc(sourceText(s))}</strong><br>${s.heading?("Heading: "+esc(s.heading)+"<br>"):""}${s.section_path?.length?("Section path: "+esc(s.section_path.join(" / "))+"<br>"):""}${s.filename?("Filename: "+esc(s.filename)+"<br>"):""}${s.chunk_id?("Chunk: "+esc(s.chunk_id)+"<br>"):""}${s.block_id?("Block: "+esc(s.block_id)+"<br>"):""}${s.excerpt?("Excerpt: "+esc(s.excerpt)):""}</div>`;
const showNode=n=>{title.textContent=n.label;detail.innerHTML=`<p>${esc(n.type.toUpperCase())} · ${esc(n.id)}</p>${n.properties?.definition?("<p>"+esc(n.properties.definition)+"</p>"):""}${(n.source_references||[]).map(showSource).join("")}`};
const showEdge=r=>{title.textContent=r.label||r.type;detail.innerHTML=`<p>${esc(r.classification.toUpperCase())} · ${esc(r.type)}</p><p>${esc(r.explanation||"")}</p><p>${esc(r.source)} → ${esc(r.target)}</p>${(r.evidence||[]).map(showSource).join("")}`};
const setTransform=()=>layer.setAttribute("transform",`translate(${panX} ${panY}) scale(${scale})`);
const nodeClick=n=>showNode(n);
graph.nodes.forEach(n=>{const p=pos.get(n.id);const g=create("g",{class:"node "+n.type,"data-node":n.id,transform:`translate(${p.x} ${p.y})`});let shape;if(n.type==="document"){shape=create("ellipse",{rx:"72",ry:"34"})}else if(n.type==="section"){shape=create("polygon",{points:"-72,-34 72,-34 92,0 72,34 -72,34 -92,0"})}else{shape=create("rect",{x:"-72",y:"-34",width:"144",height:"68",rx:"6"})}const text=create("text",{"text-anchor":"middle","dominant-baseline":"middle","font-size":"12"});text.textContent=n.label.length>21?n.label.slice(0,19)+"…":n.label;g.append(shape,text);g.addEventListener("click",()=>nodeClick(n));layer.append(g)});
graph.relationships.forEach(r=>{const a=pos.get(r.source),b=pos.get(r.target);if(!a||!b)return;const g=create("g",{class:"edge "+(r.classification==="inferred"?"inferred":"explicit"),"data-edge":r.id});const path=create("path",{d:`M ${a.x} ${a.y} C ${(a.x+b.x)/2} ${a.y}, ${(a.x+b.x)/2} ${b.y}, ${b.x} ${b.y}`});const text=create("text",{x:(a.x+b.x)/2,y:(a.y+b.y)/2-8,"text-anchor":"middle"});text.textContent=r.type;g.append(path,text);g.addEventListener("click",()=>showEdge(r));layer.append(g)});
svg.addEventListener("wheel",e=>{e.preventDefault();scale=Math.max(.35,Math.min(3,scale*(e.deltaY<0?1.1:.9)));setTransform()});
svg.addEventListener("pointerdown",e=>{panning=true;start={x:e.clientX-panX,y:e.clientY-panY};svg.classList.add("is-panning")});
svg.addEventListener("pointermove",e=>{if(!panning)return;panX=e.clientX-start.x;panY=e.clientY-start.y;setTransform()});
svg.addEventListener("pointerup",()=>{panning=false;svg.classList.remove("is-panning")});
document.getElementById("zoom-in").onclick=()=>{scale=Math.min(3,scale*1.2);setTransform()};
document.getElementById("zoom-out").onclick=()=>{scale=Math.max(.35,scale*.8);setTransform()};
document.getElementById("reset").onclick=()=>{scale=1;panX=0;panY=0;setTransform()};
setTransform();
</script>
</body>
</html>"""


def render_html(graph):
    graph_json = json.dumps(graph, ensure_ascii=False, separators=(",", ":"))
    return HTML_TEMPLATE.replace("__TITLE__", html.escape(graph["graph_metadata"]["title"])).replace(
        "__GRAPH_JSON__",
        graph_json.replace("</", "<\\/"),
    )


def validate_graph(graph):
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    errors = list(Draft202012Validator(schema).iter_errors(graph))
    if errors:
        raise VisualizationError(
            "Graph failed JSON Schema validation: "
            + "; ".join(error.message for error in errors[:10])
        )
    return graph


def render_outputs(graph, output_dir, formats=("mermaid", "html", "text")):
    validate_graph(graph)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    outputs = {}
    if "mermaid" in formats:
        path = output_dir / "knowledge-graph.mmd"
        path.write_text(render_mermaid(graph), encoding="utf-8")
        outputs["mermaid"] = str(path)
    if "html" in formats:
        path = output_dir / "knowledge-graph.html"
        path.write_text(render_html(graph), encoding="utf-8")
        outputs["html"] = str(path)
    if "text" in formats:
        path = output_dir / "knowledge-graph.txt"
        path.write_text(render_text(graph), encoding="utf-8")
        outputs["text"] = str(path)
    return outputs
