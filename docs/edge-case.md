# Edge-Case Handling & Reliability Specifications: PulseLog

> Detailed edge-case management strategies, reliability safeguards, and fault-tolerance mechanisms across all phases of the PulseLog architecture and implementation plan.

---

## 1. Phase 1: Ingestion & Telemetry Normalizer (`capture.py`)

### 1.1 Unstructured Multi-Line Stack Traces & Interleaved Logs
- **Scenario**: Application exception tracebacks span 50+ lines or are interleaved with unrelated INFO logs from parallel thread workers.
- **Mitigation Strategy**:
  - Implement a stateful multi-line buffer in `capture.py`.
  - Identify stack trace headers (`Traceback (most recent call last):`, `Exception in thread`, `Caused by:`) and accumulate indented/subsequent lines until a new timestamped log header or flush timeout (500ms) occurs.

### 1.2 Missing, Invalid, or Disparate Timestamp Formats
- **Scenario**: Ingested log streams contain epoch timestamps (`1785923662`), Syslog date strings (`Aug  5 07:14:22`), or ISO-8601 missing UTC offsets.
- **Mitigation Strategy**:
  - Implement a multi-strategy datetime parser using `python-dateutil` and regex fallback patterns.
  - Convert all extracted timestamps into standardized ISO-8601 UTC strings (`YYYY-MM-DDTHH:MM:SS.fffZ`).
  - If timestamp parsing fails completely, assign the current ingestion server UTC time and tag the payload with `"timestamp_flag": "ingestion_assigned"`.

### 1.3 High-Velocity Log Storms & Flash Duplication
- **Scenario**: A single failing service streams 10,000 identical `ConnectionRefusedError` logs per second during an outage, risking disk space exhaustion in `raw/`.
- **Mitigation Strategy**:
  - Implement an in-memory sliding hash buffer (`md5(service + log_level + message_template)`).
  - Aggregate duplicate events within a 5-second window into a single JSON payload with an incremented `"event_count"` and `"sample_timestamps"` array.

### 1.4 Malformed or Truncated JSON Payload Lines
- **Scenario**: Container logs are truncated mid-string due to Docker log buffer caps (`max-size`).
- **Mitigation Strategy**:
  - Safe JSON deserialization wrapped in `try-except`.
  - Fallback to plain-text regex pattern matching to salvage `service_name`, `log_level`, and message substring, saving payload with `"raw_format": "truncated_text"`.

---

## 2. Phase 2: LLM Anomaly Severity & Category Classifier (`classify.py`)

### 2.1 Groq API Rate Limits & Quota Exhaustion (HTTP 429 / 503)
- **Scenario**: Bulk log classification hits Groq API rate limits during large outage simulation runs.
- **Mitigation Strategy**:
  - **Exponential Backoff with Jitter**: Automatically retry requests with `retries=4`, base delay=2s, maximum delay=32s.
  - **Model Fallback Cascade**: `llama-3.3-70b-versatile` $\rightarrow$ `llama-3.1-8b-instant`.
  - **Offline Heuristic Classifier**: Fallback to rule-based classification assigning severity based on log level keywords (`CRITICAL` for unhandled exceptions, `ERROR` for database timeouts) and generating standard Markdown post-mortems if API remains offline.

### 2.2 Malformed LLM Response Formats & Code Block Wrapping
- **Scenario**: Groq LLM returns markdown fences (````json ... ````) or extra conversational commentary despite structured output prompts.
- **Mitigation Strategy**:
  - Extract JSON content using greedy regex pattern `r'\{[\s\S]*\}'`.
  - Validate response against Pydantic schema (`IncidentClassificationModel`). Re-prompt or fallback to default field values if key attributes (`severity`, `category`) are missing.

### 2.3 Noise & Spurious Low-Severity Logs
- **Scenario**: Millions of `WARN` or non-fatal `INFO` logs clutter the classification queue.
- **Mitigation Strategy**:
  - Filter out `INFO` and isolated `WARN` logs prior to LLM classification unless they occur within a 2-minute window of a `CRITICAL` or `ERROR` spike.

---

## 3. Phase 3: Dense Vector Correlation & Auto-Linker (`link.py`)

### 3.1 Generic Log Template Vector Noise
- **Scenario**: Generic error messages (e.g., "NullPointerException", "Internal Server Error") yield high vector similarity between completely unrelated microservice bugs.
- **Mitigation Strategy**:
  - **Time-Window Decay Weighting**: Multiply raw cosine similarity by a Gaussian temporal decay factor based on timestamp delta:  
    $$S_{\text{adjusted}} = S_{\text{cosine}} \times \exp\left(-\frac{\Delta t^2}{2 \sigma^2}\right) \quad (\sigma = 15\text{ mins})$$
  - Enforce a tuned similarity threshold ($S_{\text{adjusted}} \ge 0.78$).

### 3.2 Cold-Start Vault Execution (< 2 Incidents)
- **Scenario**: Running `link.py` when only 0 or 1 incident records exist in `wiki/`.
- **Mitigation Strategy**:
  - Check file count prior to embedding generation. If `count < 2`, write empty index to `embeddings.npy` and `embeddings_meta.json` and exit gracefully with standard log output.

### 3.3 Idempotent Wikilink Injection
- **Scenario**: Running `link.py` repeatedly appends duplicate `[[INC-xxx]]` tags to incident Markdown files.
- **Mitigation Strategy**:
  - Parse YAML frontmatter and Markdown sections explicitly.
  - Replace the `correlated_incidents:` key in YAML and overwrite the `## Correlated Incident Cascades` block cleanly using regex replace (`r"## Correlated Incident Cascades[\s\S]*?(?=\n#|\Z)"`).

---

## 4. Phase 4 & 6: Topology Graph & Web Visualizer (`build_graph.py` & `app.py`)

### 4.1 Standalone / Disconnected Incident Nodes
- **Scenario**: An isolated background worker crash has zero cross-service correlations or wikilinks.
- **Mitigation Strategy**:
  - Retain standalone nodes in `graph.json` styled with dashed borders.
  - Provide a Streamlit UI toggle button (*"Hide Standalone Incidents"*) to declutter the canvas view.

### 4.2 Circular Failure Cascades (Bidirectional Feedback Loops)
- **Scenario**: Service A connection pool exhaustion causes Service B timeouts, which triggers retries that further crash Service A.
- **Mitigation Strategy**:
  - Construct a directed graph (`nx.DiGraph`).
  - Represent circular loops with bidirectional directed edges ($A \rightarrow B$ and $B \rightarrow A$) while avoiding recursive stack overflow during graph metrics calculation.

### 4.3 UI Canvas Rendering Performance & Node Crowding
- **Scenario**: 500+ incident nodes crash or freeze the Streamlit Vis-network HTML canvas.
- **Mitigation Strategy**:
  - Implement severity filtering checkboxes in Streamlit sidebar (`CRITICAL`, `ERROR`).
  - Cap initial rendered graph nodes to top-50 most recent incidents with pagination controls.

---

## 5. Phase 5: Incident RAG Q&A & Code Fix Synthesizer (`ask.py`)

### 5.1 Out-of-Domain or Irrelevant Queries
- **Scenario**: User inputs non-operational questions ("How do I cook pasta?").
- **Mitigation Strategy**:
  - Evaluate max cosine similarity between query embedding and `embeddings.npy`.
  - If max similarity $< 0.40$, return: *"No relevant operational incidents found matching your query. Please ask about application logs, service outages, or error tracebacks."*

### 5.2 Invalid Unified Git Code Diff Syntax
- **Scenario**: LLM generates conversational text around code diffs or omits `--- a/` / `+++ b/` patch headers.
- **Mitigation Strategy**:
  - Strip markdown formatting fences (```diff ... ```).
  - Validate patch headers using regex `r"^--- a/.*?\n\+\+\+ b/.*?\n@@ -\d+,\d+ \+\d+,\d+ @@"` before displaying in the patch inspector UI.

---

*End of Edge-Case Handling & Reliability Specifications for PulseLog.*
