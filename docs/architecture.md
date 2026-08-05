# System Architecture Document: PulseLog

**Project Name**: PulseLog — Autonomous Log Anomaly Detection & AI Incident Triaging  
**Version**: 1.0.0  
**Status**: Complete System Architecture Specification  
**Target Platform**: Python 3.10+ / Groq API (Llama-3.3-70b) / SentenceTransformers / Streamlit / Vis.js / NetworkX  

---

## 1. Executive Summary & Architectural Vision

**PulseLog** is an autonomous, real-time log ingestion, anomaly detection, incident correlation, and automated triaging engine. In modern distributed cloud infrastructures and microservice environments, applications stream millions of unstructured log lines per minute. During operational outages or cascading failures, on-call engineers spend critical time sifting through duplicate stack traces and scattered log files to determine the true root cause.

PulseLog eliminates operational diagnostic latency by automatically parsing multi-format telemetry logs, normalizing structured event payloads into a local `raw/` vault, performing LLM-driven anomaly severity classification and root-cause error clustering (`classify.py`), computing dense vector semantic embeddings to discover cross-service cascading failure correlations with automatic `[[wikilinks]]` in a Markdown `wiki/` vault (`link.py`), building an interactive temporal velocity and topology graph (`build_graph.py`), and serving an interactive RAG-powered incident investigation assistant that generates automated code diff patches (`ask.py` & `app.py`).

### Key Architectural Pillars
1. **Multi-Format Log Normalization & Telemetry Capture**: Robust ingestion of JSON logs, Syslog strings, Python tracebacks, and Docker logs into structured metadata payloads (`raw/<timestamp_id>/`).
2. **LLM Anomaly Severity & Root-Cause Clustering**: Automated categorization into operational severity tiers (**CRITICAL**, **ERROR**, **WARN**, **INFO**) and root-cause failure modes (Database Timeout, OOM, Race Condition, Auth Failure) with standardized Markdown post-mortem templates (`wiki/`).
3. **Unsupervised Cross-Service Vector Correlation & Wikilinking**: Dense vector embeddings (`sentence-transformers` / `all-MiniLM-L6-v2`) and cosine similarity matrix calculation to detect cascading cross-service failure windows and inject double-bracket `[[wikilinks]]`.
4. **Dual-View Incident Topology Graph & Temporal Visualizer**: Force-directed network graph (Vis-network / NetworkX) showing microservice impact edges alongside a high-resolution error velocity temporal timeline.
5. **RAG Diagnosis & Automated PR Fix Synthesizer**: Vector retrieval over the incident knowledge vault coupled with LLM reasoning to synthesize root-cause post-mortems and generate ready-to-apply Git unified code diff patches.

---

## 2. System Architecture Diagram

```mermaid
flowchart TB
    subgraph IngestionLayer["1. Multi-Source Telemetry Ingestion"]
        JSON_LOGS[App JSON Logs]
        SYS_LOGS[Syslog / Container Streams]
        PY_TRACE[Python Tracebacks / Exception Logs]
        ENV_CTX[Environment & Deployment Metadata]
    end

    subgraph CaptureModule["2. Log Normalizer & Ingest Engine (capture.py)"]
        PARSER[Log Format Normalizer Engine]
        META_EXTRACT[Metadata Extractor\n(Timestamp, Service, Level, StackTrace)]
        RAW_VAULT[("raw/ Directory\n(Normalized JSON Event Payloads)")]
    end

    subgraph ClassifyModule["3. LLM Anomaly Classifier & Clusterer (classify.py)"]
        GROQ_LLM["Groq LLM API\n(Llama-3.3-70b-versatile)"]
        ANOMALY_ENGINE[Anomaly Severity & Category Classifier\n(CRITICAL, ERROR, WARN, INFO)]
        WIKI_VAULT[("wiki/ Directory\n(Markdown Vault + YAML Frontmatter)")]
    end

    subgraph LinkModule["4. Vector Correlation & Auto-Linker (link.py)"]
        EMBED_GEN["SentenceTransformers Vectorizer\n(all-MiniLM-L6-v2)"]
        COSINE_ENGINE[Temporal-Window Cosine Similarity Engine]
        VECTOR_STORE[("embeddings.npy\n(Vector Index & Metadata)")]
    end

    subgraph GraphModule["5. Topology & Velocity Graph Exporter (build_graph.py)"]
        GRAPH_ENGINE[NetworkX Topology Builder]
        GRAPH_JSON[("graph.json\n(Temporal Node & Edge Topology Schema)")]
    end

    subgraph RAGModule["6. Incident RAG & Auto-Fix Synthesizer (ask.py)"]
        QUERY_EMBEDDER[Query Vector Embedder]
        VECTOR_RETRIEVER[Semantic Incident Retriever]
        FIX_SYNTHESIZER[Root-Cause & Code Diff Patch Synthesizer\n(Groq LLM)]
    end

    subgraph DashboardFrontend["7. Interactive Triaging Console (app.py)"]
        TEMPORAL_TIMELINE[Error Velocity Temporal Timeline]
        TOPOLOGY_GRAPH[Interactive Microservice Force Graph\n(Vis.js / Streamlit)]
        RAG_CONSOLE[Incident Investigation & PR Patch Console]
    end

    %% Data Flow Connections
    JSON_LOGS & SYS_LOGS & PY_TRACE & ENV_CTX --> PARSER
    PARSER --> META_EXTRACT
    META_EXTRACT --> RAW_VAULT

    RAW_VAULT --> ANOMALY_ENGINE
    ANOMALY_ENGINE <--> GROQ_LLM
    ANOMALY_ENGINE --> WIKI_VAULT

    WIKI_VAULT --> EMBED_GEN
    EMBED_GEN --> VECTOR_STORE
    VECTOR_STORE --> COSINE_ENGINE
    COSINE_ENGINE -->|Inject [[wikilinks]]| WIKI_VAULT

    WIKI_VAULT --> GRAPH_ENGINE
    GRAPH_ENGINE --> GRAPH_JSON
    GRAPH_JSON --> TOPOLOGY_GRAPH
    GRAPH_JSON --> TEMPORAL_TIMELINE

    RAG_CONSOLE --> QUERY_EMBEDDER
    QUERY_EMBEDDER --> VECTOR_RETRIEVER
    VECTOR_STORE & WIKI_VAULT --> VECTOR_RETRIEVER
    VECTOR_RETRIEVER --> FIX_SYNTHESIZER
    GROQ_LLM <--> FIX_SYNTHESIZER
    FIX_SYNTHESIZER --> RAG_CONSOLE
```

---

## 3. Storage & Data Schema Specifications

PulseLog operates on a file-system-first architecture designed for zero database overhead, maximum auditability, and direct Git compatibility.

```
pulselog/
├── raw/                      # Normalized raw telemetry payloads (JSON)
│   └── <timestamp_id>.json
├── wiki/                     # Incident vault & failure mode signatures (Markdown + YAML)
│   ├── INC-2026-001.md
│   └── INC-2026-002.md
├── docs/                     # Documentation & architectural blueprints
│   ├── Problem_statement.md
│   └── architecture.md
├── embeddings.npy            # Vector embedding matrix for fast similarity search
├── embeddings_meta.json      # Mapping index between vector row IDs and wiki incident paths
├── graph.json                # Topology graph and timeline velocity JSON payload
├── capture.py                # Telemetry ingestion & log normalization engine
├── classify.py               # LLM anomaly severity & error clustering script
├── link.py                   # Vector correlation & [[wikilink]] auto-linker
├── build_graph.py            # Graph data exporter & NetworkX topology builder
├── ask.py                    # RAG root-cause Q&A & PR diff generator CLI
└── app.py                    # Dual-view Streamlit incident triaging dashboard
```

### 3.1 Raw Log Payload Schema (`raw/<timestamp_id>.json`)
```json
{
  "log_id": "LOG-89421A",
  "timestamp": "2026-08-05T07:14:22.104Z",
  "service": "payment-gateway-service",
  "environment": "production-us-east-1",
  "log_level": "ERROR",
  "trace_id": "tr-98b4-411a",
  "span_id": "sp-0041a",
  "message": "Connection error: Failed to connect to Redis cache node redis-primary:6379 (Timeout 5000ms)",
  "stack_trace": "Traceback (most recent call last):\n  File \"/app/services/cache.py\", line 42, in get_session\n    redis_conn.connect(timeout=5)\nRedisConnectionError: Timeout 5000ms exceeded",
  "host": "ip-10-0-4-12.ec2.internal",
  "raw_format": "python_traceback"
}
```

### 3.2 Wiki Incident Entry Schema (`wiki/INC-<id>.md`)
```markdown
---
id: INC-2026-0805-001
title: "Redis Connection Timeout in Payment Gateway Service"
service: "payment-gateway-service"
severity: "CRITICAL"
category: "Infrastructure Timeout"
root_cause_summary: "Redis primary cache instance exhausted available socket connections under spike traffic."
first_seen: "2026-08-05T07:14:22Z"
last_seen: "2026-08-05T07:18:45Z"
event_count: 142
affected_services:
  - "payment-gateway-service"
  - "checkout-api"
  - "user-session-service"
correlated_incidents:
  - "[[INC-2026-0805-002]]"
---

# Incident Overview: Redis Connection Timeout in Payment Gateway Service

## Failure Symptoms & Error Pattern
High volume of socket connection timeout errors when attempting session validation prior to authorization.

## Root Cause Analysis
Cascading failure initiated by connection pool exhaustion in `user-session-service` which propagated to `payment-gateway-service`.

## Correlated Incident Cascades
- Root Cause Trigger: [[INC-2026-0805-002]] (User Session Pool Exhaustion)
- Secondary Symptom: [[INC-2026-0805-003]] (Checkout API HTTP 504 Gateway Timeout)

## Stack Trace Signature
```
Traceback (most recent call last):
  File "/app/services/cache.py", line 42, in get_session
    redis_conn.connect(timeout=5)
RedisConnectionError: Timeout 5000ms exceeded
```
```

---

## 4. Detailed Module Specifications

### 4.1 Ingestion & Log Normalizer (`capture.py`)
- **Responsibility**: Ingests raw unstructured log files, multi-line stack traces, Syslog streams, and JSON log lines. Standardizes disparate timestamps into ISO-8601 UTC format. Extracts `service`, `trace_id`, `log_level`, and clean stack traces.
- **Key Functions**:
  - `parse_log_line(line: str) -> dict`: Regex & JSON heuristic log parser.
  - `extract_stack_trace(lines: List[str]) -> str`: Multi-line exception traceback aggregator.
  - `save_normalized_log(log_payload: dict, output_dir: str)`: Atomically writes structured JSON files into `raw/`.

### 4.2 LLM Anomaly Severity & Category Classifier (`classify.py`)
- **Responsibility**: Processes normalized JSON logs from `raw/`, clusters repeating stack trace templates, and calls Groq LLM (`Llama-3.3-70b-versatile`) to generate incident metadata, severity assignments, category tags, and Markdown incident entries in `wiki/`.
- **Key Functions**:
  - `cluster_log_events(logs: List[dict]) -> List[List[dict]]`: Groups log messages by trace signature heuristics.
  - `classify_incident_cluster(cluster: List[dict]) -> dict`: Calls LLM with structured JSON response schema to output severity, failure mode category, and post-mortem summary.
  - `generate_wiki_entry(cluster: List[dict], analysis: dict)`: Generates Markdown files with full YAML frontmatter in `wiki/`.

### 4.3 Vector Correlation & Auto-Linker (`link.py`)
- **Responsibility**: Embeds incident titles, summaries, and stack traces into a dense vector space using `SentenceTransformers`. Evaluates pairwise cosine similarity across incident files occurring within a sliding temporal window ($\Delta t \le 15\text{ mins}$).
- **Key Functions**:
  - `build_incident_embeddings(wiki_dir: str) -> np.ndarray`: Encodes all incident records into 384-dimensional dense vectors.
  - `compute_correlation_matrix(embeddings: np.ndarray, threshold: float = 0.78) -> List[Tuple]`: Identifies semantic cross-service links.
  - `inject_wikilinks(wiki_dir: str, correlations: List[Tuple])`: Injects `[[INC-XXXX]]` references into Markdown frontmatter and correlation sections.

### 4.4 Topology Graph & Timeline Exporter (`build_graph.py`)
- **Responsibility**: Parses `wiki/` files and their `[[wikilinks]]` relationships to build a NetworkX graph structure. Computes temporal log volume velocity over time intervals. Exports `graph.json`.
- **Schema Output (`graph.json`)**:
  - `nodes`: List of incident and service nodes with metadata (severity, failure category, event count, service name).
  - `edges`: Directed edges representing cascading dependencies (source incident $\rightarrow$ target incident).
  - `timeline`: Time-series array `[ { timestamp: ISO, event_count: int, critical_count: int } ]` for error velocity chart rendering.

### 4.5 Incident RAG & Auto-Fix Synthesizer (`ask.py`)
- **Responsibility**: CLI interface for querying incident post-mortems and generating bug fixes. Embeds user prompt, retrieves top-$k$ relevant incident files from vector index, constructs RAG context prompt, and generates synthesized incident diagnosis alongside proposed Git unified code diff patches.

### 4.6 Dual-View Incident Triaging Dashboard (`app.py`)
- **Responsibility**: Streamlit interactive web user interface featuring:
  1. **Temporal Velocity Visualizer**: Line & bar chart showing incident spike rate over time.
  2. **Force-Directed Incident Topology Graph**: Interactive Vis-network container displaying service nodes, incident nodes, and cascading failure edges with hover tooltips.
  3. **RAG Incident Console**: Natural language query input, incident log citation display, and interactive Git patch preview console.

---

## 5. Implementation & Verification Plan

| Phase | Milestone | Core Deliverables | Target File | Verification Metric |
| :--- | :--- | :--- | :--- | :--- |
| **Phase 1** | The Telemetrist | Log normalizer, parser, telemetry capture script | `capture.py` | 1,000+ logs parsed into `raw/` with zero missing timestamps |
| **Phase 2** | The Diagnostician | LLM anomaly classification, incident clustering, Markdown vault creation | `classify.py` | Valid YAML frontmatter & categories for all log clusters in `wiki/` |
| **Phase 3** | Vector Correlation | SentenceTransformer embedding engine, cosine similarity matrix, `[[wikilink]]` auto-injection | `link.py` | Accurate `[[INC-xxx]]` links across cascading microservice errors |
| **Phase 4** | The Controller | NetworkX topology builder, timeline velocity exporter, `graph.json` generator | `build_graph.py` | Valid `graph.json` schema with node/edge topology and timeline data |
| **Phase 5** | The Responder | Vector RAG query engine, automated code diff patch synthesizer | `ask.py` | Accurate root-cause citations & syntactically valid code diff patches |
| **Phase 6** | Web Dashboard | Dual-view interactive dashboard with timeline, topology graph & RAG console | `app.py` | Seamless web UI rendering with interactive node inspection |

---

*End of Architecture Document for PulseLog.*
