# PulseLog — Autonomous Log Anomaly Detection & AI Incident Triaging

> Ingest live application logs & telemetry, compute dense vector embeddings to detect root-cause anomalies, auto-cluster related errors into incidents, render interactive temporal velocity timelines and service topology graphs, and synthesize root-cause diagnosis with recommended pull request fixes.

---

## 🏅 Weekly Badges & Progress

- [ ] 🏅 **The Telemetrist** (Week 1 / Phase 0 & 1): Ingest raw application log streams, stack traces, and system metrics into `raw/`.
- [ ] 🏅 **The Diagnostician** (Week 2 / Phase 2 & 3): LLM anomaly classification, error log clustering, and vector correlation auto-linking into `wiki/`.
- [ ] 🏅 **The Controller** (Week 3 / Phase 4): Interactive incident topology graph and real-time timeline visualizer.
- [ ] 🏅 **The Responder** (Week 4 / Phase 5 & 6): RAG incident investigation engine, automated PR fix generator, and web deployment.

---

## 📂 Repository Structure

```
pulselog/
├── docs/
│   ├── Problem_statement.md       # Core problem definition & 4-week milestones
│   ├── architecture.md            # Complete system architecture specification
│   ├── Implementation-plan.md     # Phase-by-phase implementation roadmap & verification
│   └── edge-case.md               # Edge-case handling & reliability guide
├── raw/                           # Normalized JSON telemetry ingestion payloads
├── wiki/                          # Processed Markdown incident vault with [[wikilinks]]
├── scratch/                       # Test scripts & verification suites
├── lib/                           # Helper utilities & data models
├── capture.py                     # Phase 1: Telemetry ingestion & log normalization engine
├── classify.py                    # Phase 2: LLM anomaly severity & category classifier
├── link.py                        # Phase 3: Dense vector correlation & [[wikilink]] auto-linker
├── build_graph.py                 # Phase 4: Topology graph & temporal velocity exporter
├── ask.py                         # Phase 5: RAG incident Q&A CLI & PR patch generator
├── app.py                         # Phase 6: Streamlit interactive dual-view dashboard
├── graph.json                     # Generated graph topology & temporal velocity schema
├── embeddings.npy                 # Dense vector embedding matrix
├── embeddings_meta.json           # Vector row mapping index
├── requirements.txt               # Production Python dependencies
├── .env.example                   # API key template (`GROQ_API_KEY`)
├── .gitignore                     # Git ignore configuration
└── README.md                      # System documentation
```

---

## 🚀 Quickstart & Usage

### 1. Installation Setup
```bash
# Activate virtual environment
python -m venv .venv
# On Windows:
.venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Groq API Key
Copy `.env.example` to `.env` and configure your Groq API key:
```env
GROQ_API_KEY=your_groq_api_key_here
```

### 3. Step-by-Step Pipeline Execution

#### Step 1: Simulate / Ingest Telemetry Logs (`capture.py`)
```bash
python capture.py --simulate
```

#### Step 2: Classify Anomalies & Cluster Failures (`classify.py`)
```bash
python classify.py
```

#### Step 3: Compute Vector Correlations & Auto-Link (`link.py`)
```bash
python link.py
```

#### Step 4: Build Topology Graph & Timeline (`build_graph.py`)
```bash
python build_graph.py
```

#### Step 5: Incident Investigation CLI (`ask.py`)
```bash
python ask.py "Why did Redis connection fail in payment-gateway-service?"
```

#### Step 6: Launch Interactive Web Triaging Console (`app.py`)
```bash
streamlit run app.py
```

---

## 🔒 Configuration & Environment

Create a `.env` file in the root directory:
```env
GROQ_API_KEY=gsk_...
AUTO_LINK_THRESHOLD=0.78
```
