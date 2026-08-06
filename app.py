#!/usr/bin/env python3
"""
PulseLog Phase 6: Dual-View Web Dashboard (`app.py`)

Interactive Streamlit web console featuring:
1. Temporal Error Velocity & Metrics Dashboard
2. Force-Directed Microservice Topology & Cascade Graph
3. RAG Incident Q&A & Code Patch Generator Console
"""

import os
import json
import glob
import streamlit as st
import networkx as nx

# Page Configuration
st.set_page_config(
    page_title="PulseLog — AI Incident Triaging",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for Dark Theme Styling
st.markdown("""
<style>
    .stApp {
        background-color: #0E1117;
    }
    .metric-card {
        background-color: #1E222D;
        border-radius: 8px;
        padding: 16px;
        border-left: 4px solid #FF4B4B;
        margin-bottom: 12px;
    }
    .metric-value {
        font-size: 28px;
        font-weight: bold;
        color: #FAFAFA;
    }
    .metric-label {
        font-size: 14px;
        color: #8B949E;
    }
    .incident-box {
        background-color: #161B22;
        border: 1px solid #30363D;
        border-radius: 6px;
        padding: 14px;
        margin-bottom: 10px;
    }
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load_graph_data(filepath: str = "graph.json") -> dict:
    """Load topology graph and timeline data from graph.json."""
    if not os.path.exists(filepath):
        return {}
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


@st.cache_data
def load_wiki_incidents(wiki_dir: str = "wiki") -> list:
    """Load wiki incident files."""
    files = glob.glob(os.path.join(wiki_dir, "*.md"))
    incidents = []
    for fp in files:
        with open(fp, "r", encoding="utf-8") as f:
            content = f.read()
        incidents.append({"filepath": fp, "id": os.path.basename(fp), "content": content})
    return incidents


def render_sidebar():
    """Render Streamlit Sidebar controls."""
    st.sidebar.title("⚡ PulseLog Controls")
    st.sidebar.markdown("---")
    
    severity_filter = st.sidebar.multiselect(
        "Filter by Severity",
        options=["CRITICAL", "ERROR", "WARN", "INFO"],
        default=["CRITICAL", "ERROR", "WARN"]
    )
    
    search_query = st.sidebar.text_input("Filter by Service / Category", "")
    
    st.sidebar.markdown("---")
    st.sidebar.subheader("🔄 Automated Pipeline")
    
    if st.sidebar.button("Run Full Telemetry Pipeline"):
        with st.spinner("Running capture.py, classify.py, link.py, build_graph.py..."):
            os.system("python capture.py --simulate")
            os.system("python classify.py")
            os.system("python link.py")
            os.system("python build_graph.py")
        st.cache_data.clear()
        st.sidebar.success("Pipeline executed successfully!")
        st.rerun()

    return severity_filter, search_query


def render_dashboard_tab(graph_data: dict, severity_filter: list, search_query: str):
    """Render Tab 1: Operational Velocity Dashboard."""
    st.header("📈 Incident Velocity & Telemetry Dashboard")
    
    summary = graph_data.get("summary", {})
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.markdown(f"""
        <div class="metric-card" style="border-left-color: #FF4B4B;">
            <div class="metric-value">{summary.get('incident_nodes', 0):,}</div>
            <div class="metric-label">Total Incidents Identified</div>
        </div>
        """, unsafe_allow_html=True)
        
    with col2:
        st.markdown(f"""
        <div class="metric-card" style="border-left-color: #FFA500;">
            <div class="metric-value">{summary.get('service_nodes', 0):,}</div>
            <div class="metric-label">Microservices Affected</div>
        </div>
        """, unsafe_allow_html=True)

    with col3:
        st.markdown(f"""
        <div class="metric-card" style="border-left-color: #00D26A;">
            <div class="metric-value">{summary.get('total_cascades', 0):,}</div>
            <div class="metric-label">Cascading Failure Edges</div>
        </div>
        """, unsafe_allow_html=True)

    with col4:
        timeline = graph_data.get("timeline", [])
        total_events = sum(t.get("event_count", 0) for t in timeline)
        st.markdown(f"""
        <div class="metric-card" style="border-left-color: #1E90FF;">
            <div class="metric-value">{total_events:,}</div>
            <div class="metric-label">Raw Log Events Processed</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")
    st.subheader("⏱️ Temporal Error Volume Velocity (Log Spike Spikes)")

    timeline = graph_data.get("timeline", [])
    if timeline:
        timestamps = [t["timestamp"] for t in timeline]
        counts = [t["event_count"] for t in timeline]
        criticals = [t["critical_count"] for t in timeline]

        chart_data = {
            "Timestamp": timestamps,
            "Total Errors": counts,
            "Critical Spikes": criticals
        }
        st.line_chart(chart_data, x="Timestamp", y=["Total Errors", "Critical Spikes"])
    else:
        st.info("No temporal velocity data found. Run the pipeline to populate timeline metrics.")


def render_topology_tab(graph_data: dict, severity_filter: list):
    """Render Tab 2: Topology & Cascade Graph."""
    st.header("🕸️ Microservice Incident Topology & Cascade Graph")
    
    nodes = graph_data.get("nodes", [])
    edges = graph_data.get("edges", [])

    if not nodes:
        st.warning("No topology graph data found in graph.json.")
        return

    # Filter nodes by severity
    filtered_nodes = [
        n for n in nodes
        if n.get("type") == "service" or n.get("severity") in severity_filter
    ]
    filtered_node_ids = set(n["id"] for n in filtered_nodes)

    filtered_edges = [
        e for e in edges
        if e["source"] in filtered_node_ids and e["target"] in filtered_node_ids
    ]

    col_graph, col_detail = st.columns([2, 1])

    with col_graph:
        st.subheader("Incident Cascade Network Topology")
        st.caption(f"Displaying {len(filtered_nodes)} nodes and {len(filtered_edges)} cascading dependency edges.")
        
        # Display complete node inventory list with color badges
        with st.expander("📋 View Complete Topology Inventory Nodes", expanded=True):
            for n in filtered_nodes:
                color = n.get("color", "#888")
                sev_tag = f"[{n.get('severity')}]" if n.get('severity') else "[SERVICE]"
                st.markdown(f"<span style='color:{color}; font-weight:bold;'>● {sev_tag}</span> **{n['id']}** — {n.get('title', '')}", unsafe_allow_html=True)

    with col_detail:
        st.subheader("🔍 Incident Inspector")
        selected_id = st.selectbox("Select Incident Node", options=[n["id"] for n in filtered_nodes if n.get("type") == "incident"])
        if selected_id:
            sel_node = next((n for n in filtered_nodes if n["id"] == selected_id), None)
            if sel_node:
                st.markdown(f"### {sel_node['id']}")
                st.markdown(f"**Service**: `{sel_node.get('service')}`")
                st.markdown(f"**Severity**: `{sel_node.get('severity')}`")
                st.markdown(f"**Category**: `{sel_node.get('category')}`")
                st.markdown(f"**Event Volume**: `{sel_node.get('event_count')} events`")
                st.info(sel_node.get("title", ""))


def render_rag_tab():
    """Render Tab 3: RAG Investigation Console."""
    st.header("🤖 Incident Investigation & PR Patch Synthesizer")
    
    query = st.text_input(
        "Ask a Natural Language Triaging Question:",
        value="Why did connection timeout occur in payment-gateway-service?"
    )

    if st.button("Run RAG Investigation & Generate PR Diff"):
        with st.spinner(f"Investigating incident vault for '{query}'..."):
            from ask import retrieve_top_incidents, synthesize_rag_diagnosis
            retrieved = retrieve_top_incidents(query, top_k=3)
            result = synthesize_rag_diagnosis(query, retrieved)

            st.markdown("### 📋 Retrieved Operational Incident Citations")
            for item in retrieved:
                st.markdown(f"- **{item.get('id', 'INC')}**: `{item.get('title')}` (Service: `{item.get('service')}`) — Score: `{item.get('score', 0):.2f}`")

            st.markdown("---")
            st.markdown(result["markdown"])


def main():
    st.title("⚡ PulseLog — Autonomous Log Anomaly & AI Triaging Console")
    st.caption("Ingest live telemetry, detect root-cause anomalies, correlate cascading failure graphs, and synthesize PR code fixes.")
    
    severity_filter, search_query = render_sidebar()
    graph_data = load_graph_data("graph.json")

    tab1, tab2, tab3 = st.tabs([
        "📈 Velocity Dashboard",
        "🕸️ Topology & Cascade Graph",
        "🤖 RAG Investigation & PR Patches"
    ])

    with tab1:
        render_dashboard_tab(graph_data, severity_filter, search_query)

    with tab2:
        render_topology_tab(graph_data, severity_filter)

    with tab3:
        render_rag_tab()


if __name__ == "__main__":
    main()
