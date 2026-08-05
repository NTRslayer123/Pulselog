#!/usr/bin/env python3
"""
PulseLog Phase 4: Topology Graph & Velocity Exporter (`build_graph.py`)

Reads incident records and [[wikilinks]] from wiki/, builds a NetworkX directed topology graph,
computes temporal log volume velocity over time intervals, and exports graph.json.
"""

import os
import re
import json
import glob
import networkx as nx
from typing import Dict, List, Any
from dateutil import parser as dt_parser


COLOR_MAP = {
    "CRITICAL": "#FF4B4B",
    "ERROR": "#FFA500",
    "WARN": "#F0E68C",
    "INFO": "#1E90FF",
    "SERVICE": "#00D26A"
}


def parse_wiki_record(filepath: str) -> Dict[str, Any]:
    """Parse frontmatter and links from a wiki markdown file."""
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    frontmatter = {}
    fm_match = re.match(r'^---\s*\n(.*?)\n---\s*\n(.*)$', content, re.DOTALL)
    if fm_match:
        fm_text, _ = fm_match.groups()
        for line in fm_text.splitlines():
            if ":" in line:
                key, val = line.split(":", 1)
                key = key.strip()
                val = val.strip().strip('"').strip("'")
                if key == "event_count":
                    try:
                        val = int(val)
                    except ValueError:
                        val = 1
                frontmatter[key] = val

    # Extract [[INC-xxx]] links
    wikilinks = re.findall(r'\[\[(INC-[\w\-]+)\]\]', content)
    unique_links = sorted(list(set(wikilinks)))

    inc_id = frontmatter.get("id") or os.path.splitext(os.path.basename(filepath))[0]
    return {
        "id": inc_id,
        "title": frontmatter.get("title", inc_id),
        "service": frontmatter.get("service", "unknown"),
        "severity": frontmatter.get("severity", "ERROR"),
        "category": frontmatter.get("category", "General Error"),
        "event_count": int(frontmatter.get("event_count", 1)),
        "first_seen": frontmatter.get("first_seen", ""),
        "last_seen": frontmatter.get("last_seen", ""),
        "root_cause_summary": frontmatter.get("root_cause_summary", ""),
        "wikilinks": [l for l in unique_links if l != inc_id]
    }


def build_topology_graph(wiki_dir: str = "wiki", output_json: str = "graph.json") -> Dict[str, Any]:
    """Build NetworkX topology graph and export graph.json schema."""
    files = glob.glob(os.path.join(wiki_dir, "*.md"))
    if not files:
        print(f"[!] No wiki markdown files found in '{wiki_dir}'. Run classify.py first.")
        return {}

    records = [parse_wiki_record(fp) for fp in files]
    print(f"[*] Loaded {len(records)} incident records from '{wiki_dir}/'. Building graph...")

    G = nx.DiGraph()

    # Track microservices to create service group nodes
    services = set(r["service"] for r in records if r.get("service"))

    # 1. Add Service Group Nodes
    for svc in services:
        G.add_node(
            f"SVC-{svc}",
            label=svc,
            type="service",
            service=svc,
            color=COLOR_MAP["SERVICE"],
            shape="hexagon",
            size=25,
            title=f"Microservice: {svc}"
        )

    # 2. Add Incident Nodes & Service Edges
    for r in records:
        node_id = r["id"]
        sev = r["severity"]
        G.add_node(
            node_id,
            label=f"{r['id']}\n{r['title'][:20]}...",
            type="incident",
            service=r["service"],
            severity=sev,
            category=r["category"],
            event_count=r["event_count"],
            first_seen=r["first_seen"],
            root_cause_summary=r["root_cause_summary"],
            color=COLOR_MAP.get(sev, "#FFA500"),
            shape="dot",
            size=15 + min(r["event_count"], 30),
            title=f"Incident {r['id']}: {r['title']} ({sev})"
        )
        # Link incident node to its microservice
        if r["service"]:
            G.add_edge(f"SVC-{r['service']}", node_id, relationship="belongs_to", weight=1)

    # 3. Add Incident Correlation Edges
    edge_count = 0
    record_ids = set(r["id"] for r in records)
    for r in records:
        source_id = r["id"]
        for target_id in r["wikilinks"]:
            if target_id in record_ids:
                G.add_edge(source_id, target_id, relationship="cascades_to", weight=2)
                edge_count += 1

    print(f"[*] Graph built: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges.")

    # 4. Generate Temporal Velocity Timeseries
    timeline_dict: Dict[str, Dict[str, int]] = {}
    for r in records:
        ts_str = r.get("first_seen")
        if ts_str:
            try:
                dt = dt_parser.parse(ts_str)
                time_bucket = dt.strftime("%Y-%m-%d %H:%M")
            except Exception:
                time_bucket = "2026-08-05 07:00"
        else:
            time_bucket = "2026-08-05 07:00"

        if time_bucket not in timeline_dict:
            timeline_dict[time_bucket] = {"event_count": 0, "critical_count": 0, "error_count": 0}

        timeline_dict[time_bucket]["event_count"] += r["event_count"]
        if r["severity"] == "CRITICAL":
            timeline_dict[time_bucket]["critical_count"] += r["event_count"]
        elif r["severity"] == "ERROR":
            timeline_dict[time_bucket]["error_count"] += r["event_count"]

    timeline_series = [
        {
            "timestamp": k,
            "event_count": v["event_count"],
            "critical_count": v["critical_count"],
            "error_count": v["error_count"]
        }
        for k, v in sorted(timeline_dict.items())
    ]

    # Format JSON payload
    nodes_payload = [
        {
            "id": n,
            "label": data.get("label", n),
            "type": data.get("type", "incident"),
            "service": data.get("service", ""),
            "severity": data.get("severity", ""),
            "category": data.get("category", ""),
            "event_count": data.get("event_count", 1),
            "first_seen": data.get("first_seen", ""),
            "color": data.get("color", "#FFA500"),
            "shape": data.get("shape", "dot"),
            "size": data.get("size", 15),
            "title": data.get("title", n)
        }
        for n, data in G.nodes(data=True)
    ]

    edges_payload = [
        {
            "source": u,
            "target": v,
            "relationship": data.get("relationship", "linked"),
            "weight": data.get("weight", 1)
        }
        for u, v, data in G.edges(data=True)
    ]

    output_payload = {
        "summary": {
            "total_nodes": G.number_of_nodes(),
            "total_edges": G.number_of_edges(),
            "incident_nodes": len(records),
            "service_nodes": len(services),
            "total_cascades": edge_count
        },
        "nodes": nodes_payload,
        "edges": edges_payload,
        "timeline": timeline_series
    }

    with open(output_json, "w", encoding="utf-8") as f:
        json.dump(output_payload, f, indent=2)

    print(f"[SUCCESS] Topology graph export complete: Saved '{output_json}' ({G.number_of_nodes()} nodes, {G.number_of_edges()} edges).")
    return output_payload


def main():
    build_topology_graph(wiki_dir="wiki", output_json="graph.json")


if __name__ == "__main__":
    main()
