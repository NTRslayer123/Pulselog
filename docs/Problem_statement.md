# Project: PulseLog — Autonomous Log Anomaly Detection & AI Incident Triaging

> Ingest live application logs & telemetry, compute log semantic embeddings to detect root-cause anomalies, auto-cluster related errors into incidents, render interactive incident timelines, and synthesize root-cause diagnosis with recommended pull request fixes.

---

## 🏅 Weekly Badges & Progress

- [ ] 🏅 **The Telemetrist** (Week 1 / Phase 0 & 1): Ingest raw application log streams, stack traces, and system metrics into `raw/`.
- [ ] 🏅 **The Diagnostician** (Week 2 / Phase 2 & 3): LLM anomaly classification, error log clustering, and vector correlation auto-linking into `wiki/`.
- [ ] 🏅 **The Controller** (Week 3 / Phase 4): Interactive incident topology graph and real-time timeline visualizer.
- [ ] 🏅 **The Responder** (Week 4 / Phase 5 & 6): RAG incident investigation engine, automated PR fix generator, and web deployment.

---

## 📂 System Pipeline & Architecture

```
Ingest App Logs, Telemetry & Stack Traces
 ↓
Log Normalization & Structured Ingestion (`capture.py`)
 ↓
LLM Error Severity Classification & Root Cause Clustering (`classify.py`)
 ↓
Vector Semantic Correlation & Incident Auto-Linking (`link.py`)
 ↓
Interactive Incident Timeline & Cluster Graph (`build_graph.py` & `app.py`)
 ↓
RAG Investigation & Auto-Fix Synthesizer (`ask.py`)
```

---

## 📄 Week-by-Week Problem Statements

### Week 1 — The Telemetrist: "Stream Logs, Structure Telemetry"

#### Problem
Distributed applications generate millions of unstructured log lines. During outages, engineers waste precious minutes searching through chaotic text. Build an ingestion pipeline that parses, timestamps, and structures log events.

#### Build Requirements
1. **Directory Structure**:
   - `raw/`: Stores normalized JSON payloads of log events, stack traces, and environment contexts.
   - `wiki/`: Target vault for classified incident signatures and post-mortems.
2. **Ingestion Script (`capture.py`)**:
   - Parse log files (JSON logs, Syslog, Python tracebacks, Docker container logs).
   - Extract timestamps, log levels (INFO, WARN, ERROR, CRITICAL), service names, trace IDs, and stack trace bodies.
   - Save to `raw/<timestamp_id>.json`.
3. **Validation**: Ingest 1,000+ real or simulated error log entries.

#### Acceptance Criteria
- [ ] Log parser handles multiple log formats (JSON, plain text tracebacks).
- [ ] Structured metadata extracted (timestamp, service name, log level, stack trace).
- [ ] Ingested log dataset containing at least 1,000 log events in `raw/`.

---

### Week 2 — The Diagnostician: "Classify Anomalies & Vector-Link Incidents"

#### Problem
Raw error logs repeat thousands of times per minute. Engineers need system-level clustering that identifies the *unique* underlying failure modes.

#### Build Requirements
1. **Anomaly & Error Classification (`classify.py`)**:
   - Send log clusters to an LLM to assign severity, error category (e.g., Database Timeout, OOM, Race Condition, Authentication Failure), and human-readable summary.
2. **Vector Correlation & Auto-Linking (`link.py`)**:
   - Generate embeddings for log message templates and stack traces.
   - Calculate semantic similarity across error events from different microservices.
   - Auto-link logs that occurred within the same cascading failure window using `[[wikilinks]]`.

#### Acceptance Criteria
- [ ] LLM classifies log streams into distinct incident signatures and categories.
- [ ] Vector similarity groups cascading errors across services into single incident objects.
- [ ] Automatic insertion of `[[wikilinks]]` linking symptom logs to root-cause logs.

---

### Week 3 — The Controller: "Visualize Incident Cascades"

#### Problem
Understanding how an error in service A caused a crash in service B requires visualizing the timeline and dependency graph of an incident.

#### Build Requirements
1. **Incident Graph Data Exporter (`build_graph.py`)**:
   - Convert incident wiki entries and error correlations into a nodes-and-edges JSON schema (`graph.json`).
2. **Interactive Timeline & Topology Graph**:
   - Render a dual-view web UI: a temporal timeline showing error spike velocity, and a force-directed graph showing cascading service impact.

#### Acceptance Criteria
- [ ] Export script builds temporal node/edge graph from incident records.
- [ ] Web visualizer displays interactive timeline and graph nodes.
- [ ] Hover tooltips reveal stack traces, affected service, and error frequency.

---

### Week 4 — The Responder: "RAG Root-Cause Q&A & Automated Fix Generation"

#### Problem
On-call engineers need instant answers to *"Why did payment processing fail at 14:30?"* and suggested code fixes to resolve the bug.

#### Build Requirements
1. **Incident RAG & Diagnosis Engine (`ask.py`)**:
   - Index the processed incident vault using vector search.
   - Synthesize root-cause post-mortems and generate proposed code diff fixes using LLMs.
2. **Web Dashboard Deployment (`app.py`)**:
   - Host the interactive incident visualizer and RAG triaging console on a public web URL.

#### Acceptance Criteria
- [ ] RAG engine synthesizes detailed incident post-mortems with exact log citations.
- [ ] LLM generates valid code diff patch suggestions for identified bug root causes.
- [ ] Fully functional web app deployed publicly.
