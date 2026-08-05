# Implementation Plan: PulseLog — Autonomous Log Anomaly Detection & AI Incident Triaging

**Project**: PulseLog  
**Based on**: [architecture.md](file:///g:/My%20Drive/projects/pulselog/docs/architecture.md) and [02_pulselog_incident_triaging.md](file:///g:/My%20Drive/projects/problem_statements/02_pulselog_incident_triaging.md)  
**Target Directory**: `g:\My Drive\projects\pulselog\`  

---

## 1. Overview & Objectives

PulseLog is an autonomous, real-time log ingestion, anomaly detection, incident correlation, and automated triaging system. It parses unstructured logs and telemetry across distributed microservices, normalizes event payloads into a local `raw/` vault, leverages LLMs to classify error severity and cluster failure signatures into a Markdown `wiki/` vault, computes dense vector embeddings to discover cascading incident correlations with `[[wikilinks]]`, builds an interactive temporal velocity and topology graph, and hosts an interactive RAG assistant capable of synthesizing root-cause post-mortems and generating proposed Git code diff patches.

---

## 2. User Review Required

> [!IMPORTANT]
> - **Groq LLM Integration**: PulseLog will use Groq API (`Llama-3.3-70b-versatile`) via `GROQ_API_KEY` for high-throughput anomaly classification and PR diff generation.
> - **Embeddings Model**: We will use `SentenceTransformers` (`all-MiniLM-L6-v2`) for local CPU vector embeddings without requiring external embedding API calls.
> - **Local Data Vault Structure**: All payloads will be stored in local file-system directories (`raw/`, `wiki/`, `embeddings.npy`, `graph.json`) ensuring 100% offline auditability and git friendliness.

---

## 3. Proposed Changes & Component Architecture

### Component 1: Environment & Project Setup

#### [NEW] [requirements.txt](file:///g:/My%20Drive/projects/pulselog/requirements.txt)
Dependencies: `groq`, `sentence-transformers`, `numpy`, `networkx`, `streamlit`, `streamlit-vis-network`, `python-dotenv`, `pydantic`.

#### [NEW] [.env.example](file:///g:/My%20Drive/projects/pulselog/.env.example)
Template environment configuration for `GROQ_API_KEY`.

---

### Component 2: Telemetry Ingestion & Log Normalizer (`Week 1: The Telemetrist`)

#### [NEW] [capture.py](file:///g:/My%20Drive/projects/pulselog/capture.py)
- Implement multi-format log parser handling:
  - Structured JSON application logs
  - Syslog & Docker container logs
  - Python exception tracebacks
- Normalize timestamps into ISO-8601 UTC format.
- Extract `log_id`, `timestamp`, `service`, `environment`, `log_level`, `trace_id`, `message`, and `stack_trace`.
- Save output as structured JSON objects into `raw/<timestamp_id>.json`.
- Include a synthetic log generator (`--simulate`) producing 1,000+ realistic error log events across microservices (e.g., `payment-gateway`, `checkout-api`, `user-session-service`, `db-cluster`).

---

### Component 3: LLM Anomaly Severity & Root-Cause Clustering (`Week 2: The Diagnostician`)

#### [NEW] [classify.py](file:///g:/My%20Drive/projects/pulselog/classify.py)
- Load JSON log payloads from `raw/`.
- Cluster log events by error trace signature heuristics.
- Call Groq LLM API (`Llama-3.3-70b-versatile`) to generate:
  - Incident title & severity rating (`CRITICAL`, `ERROR`, `WARN`, `INFO`)
  - Error category classification (Database Timeout, OOM, Race Condition, Auth Failure, Connection Exhaustion)
  - Human-readable failure symptoms and root-cause summary
- Generate Markdown post-mortem records with structured YAML frontmatter in `wiki/INC-<timestamp>-<seq>.md`.

---

### Component 4: Vector Semantic Correlation & Wikilinking (`Week 2: The Diagnostician`)

#### [NEW] [link.py](file:///g:/My%20Drive/projects/pulselog/link.py)
- Vectorize incident titles, summaries, and stack traces using `SentenceTransformers` (`all-MiniLM-L6-v2`).
- Compute pairwise cosine similarity matrix across incident records occurring within sliding temporal windows ($\Delta t \le 15\text{ mins}$).
- Identify cross-service cascading failure correlations ($\text{similarity} \ge 0.78$).
- Inject double-bracket `[[INC-xxx]]` wikilinks into `wiki/` markdown frontmatter and body sections.
- Save vector index to `embeddings.npy` and mapping metadata to `embeddings_meta.json`.

---

### Component 5: Topology Graph & Velocity Exporter (`Week 3: The Controller`)

#### [NEW] [build_graph.py](file:///g:/My%20Drive/projects/pulselog/build_graph.py)
- Read all Markdown incident entries from `wiki/` and extract `[[wikilink]]` references.
- Construct NetworkX directed graph containing:
  - Microservice nodes & incident signature nodes
  - Cascading impact edges (source incident $\rightarrow$ target incident)
- Compute temporal log volume velocity over hourly/minute time windows.
- Export topology graph and temporal velocity series into `graph.json`.

---

### Component 6: Incident RAG Q&A & Code Diff Patch Synthesizer (`Week 4: The Responder`)

#### [NEW] [ask.py](file:///g:/My%20Drive/projects/pulselog/ask.py)
- CLI RAG investigation interface.
- Encode user question (*"Why did payment processing fail at 14:30?"*).
- Perform vector similarity search against `embeddings.npy` to retrieve top-$k$ incident post-mortems from `wiki/`.
- Construct contextual prompt with exact log citations and stack traces.
- Query Groq LLM to synthesize:
  1. Detailed incident diagnosis with exact line & file citations
  2. Suggested unified Git code diff patch (`--- a/src/service.py \n +++ b/src/service.py`) to fix the root cause.

---

### Component 7: Dual-View Web Dashboard (`Week 4: The Responder`)

#### [NEW] [app.py](file:///g:/My%20Drive/projects/pulselog/app.py)
- Interactive Streamlit dashboard with 3 primary views:
  1. **Temporal Velocity View**: High-resolution error velocity timeline showing incident spikes over time.
  2. **Incident Topology Graph View**: Interactive force-directed graph (Vis.js / NetworkX) displaying service boundaries and cascading failure links with hover stack trace tooltips.
  3. **RAG Incident Console**: Interactive natural language query box, log citation preview, and interactive PR code diff patch inspector.

---

## 4. Verification Plan

### Automated Tests
1. **Log Normalization Test (`capture.py`)**:
   - Run `python capture.py --simulate` to ingest 1,000 log events into `raw/`.
   - Verify zero unparsed timestamps and complete extraction of service names & stack traces.
2. **Classification & Clustering Test (`classify.py`)**:
   - Run `python classify.py` to cluster raw logs into `wiki/` entries.
   - Verify valid YAML frontmatter parsing and incident severity assignments.
3. **Vector Auto-Linking Test (`link.py`)**:
   - Run `python link.py`.
   - Confirm generation of `embeddings.npy` and automated injection of `[[INC-xxx]]` wikilinks.
4. **Graph Build Test (`build_graph.py`)**:
   - Run `python build_graph.py`.
   - Validate structure of generated `graph.json` (nodes, edges, timeline array).
5. **RAG & Patch Synthesizer Test (`ask.py`)**:
   - Run `python ask.py "Why did Redis connection fail in payment service?"`.
   - Verify retrieval of relevant incident citations and valid unified diff formatting.

### Manual Verification
1. Launch Streamlit UI (`streamlit run app.py`).
2. Verify interactive force graph layout, node hover tooltips, temporal timeline velocity chart, and RAG Q&A console.
