#!/usr/bin/env python3
"""
PulseLog Phase 2: LLM Anomaly Severity & Category Classifier (`classify.py`)

Ingests raw log JSON payloads from raw/, clusters repeating stack trace signatures,
and uses Groq LLM (Llama-3.3-70b-versatile) or an offline rule fallback to classify error
severity, root-cause failure category, and write Markdown post-mortems into wiki/.
"""

import os
import re
import json
import time
import glob
import hashlib
from typing import Dict, List, Any
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

try:
    import groq
    groq_client = groq.Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None
except Exception:
    groq_client = None


def load_raw_logs(raw_dir: str = "raw") -> List[Dict[str, Any]]:
    """Load all JSON log payloads from raw/."""
    files = glob.glob(os.path.join(raw_dir, "*.json"))
    logs = []
    for fp in files:
        try:
            with open(fp, "r", encoding="utf-8") as f:
                data = json.load(f)
                logs.append(data)
        except Exception as e:
            print(f"[!] Warning: Could not read {fp}: {e}")
    return logs


def group_logs_into_clusters(logs: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Cluster raw log payloads by service, log_level, and normalized message signature."""
    clusters: Dict[str, List[Dict[str, Any]]] = {}
    for log in logs:
        service = log.get("service", "unknown")
        level = log.get("log_level", "INFO")
        msg = log.get("message", "")
        # Clean message signature (first 50 chars without digits/UUIDs)
        msg_sig = re.sub(r'\d+|[a-f0-9]{8,}', '', msg[:50]).strip()
        log_hash = log.get("log_hash") or hashlib.md5(f"{service}:{level}:{msg_sig}".encode()).hexdigest()[:8]
        
        cluster_key = f"{service}:{level}:{log_hash}"
        if cluster_key not in clusters:
            clusters[cluster_key] = []
        clusters[cluster_key].append(log)
    return clusters


def call_llm_classification(cluster: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Call Groq LLM API to classify cluster severity, category, and failure cause."""
    sample = cluster[0]
    total_events = sum(item.get("event_count", 1) for item in cluster)
    service = sample.get("service", "unknown-service")
    log_level = sample.get("log_level", "ERROR")
    message = sample.get("message", "")
    stack_trace = sample.get("stack_trace", "")

    # Fast heuristic fallback if no valid Groq API key is set
    if not groq_client or not GROQ_API_KEY or GROQ_API_KEY == "your_groq_api_key_here":
        severity = "CRITICAL" if log_level in ["CRITICAL", "FATAL"] else ("ERROR" if log_level == "ERROR" else "WARN")
        category = "Infrastructure Failure"
        if "Connection" in message or "pool" in message.lower():
            category = "Connection Pool Exhaustion"
        elif "Timeout" in message or "504" in message:
            category = "Infrastructure Timeout"
        elif "deadlock" in message.lower() or "Postgres" in message:
            category = "Database Lock"
        elif "Dependency failure" in message:
            category = "Cascading Failure"

        return {
            "title": f"{category} in {service}",
            "severity": severity,
            "category": category,
            "root_cause_summary": f"Automated cluster analysis identified {message[:120]}...",
            "symptoms": f"Elevated error velocity of {total_events} events in {service}.",
            "suggested_action": f"Inspect connection pool settings and network latency for {service}."
        }

    prompt = f"""
You are an expert Reliability Engineering & Incident Triaging AI. Analyze this cluster of {total_events} application error events from service '{service}'.

Service: {service}
LogLevel: {log_level}
Log Message: {message}
Stack Trace Signature:
{stack_trace[:1000]}

Respond ONLY with a valid JSON object matching this exact schema:
{{
  "title": "Short descriptive incident title (max 10 words)",
  "severity": "CRITICAL" | "ERROR" | "WARN" | "INFO",
  "category": "Connection Pool Exhaustion" | "Infrastructure Timeout" | "Database Lock" | "Cascading Failure" | "Memory Leak" | "Authentication Failure" | "Application Bug",
  "root_cause_summary": "1-2 sentence explanation of the underlying root cause.",
  "symptoms": "Description of operational symptoms.",
  "suggested_action": "Initial recommended mitigation step."
}}
"""

    for attempt in range(1):
        try:
            response = groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=400,
                response_format={"type": "json_object"}
            )
            res_text = response.choices[0].message.content
            return json.loads(res_text)
        except Exception as err:
            print(f"[!] Groq API error / rate limit hit ({err}). Falling back to heuristic classification.")
            break

    # Offline Fallback
    severity = "CRITICAL" if log_level in ["CRITICAL", "FATAL"] else ("ERROR" if log_level == "ERROR" else "WARN")
    category = "Infrastructure Failure"
    if "Connection" in message or "pool" in message.lower():
        category = "Connection Pool Exhaustion"
    elif "Timeout" in message or "504" in message:
        category = "Infrastructure Timeout"
    elif "deadlock" in message.lower() or "Postgres" in message:
        category = "Database Lock"
    elif "Dependency failure" in message:
        category = "Cascading Failure"

    return {
        "title": f"{category} in {service}",
        "severity": severity,
        "category": category,
        "root_cause_summary": f"Automated cluster analysis identified {message[:120]}...",
        "symptoms": f"Elevated error velocity of {total_events} events in {service}.",
        "suggested_action": f"Inspect connection pool settings and network latency for {service}."
    }


def write_wiki_incident(cluster_id: int, cluster_key: str, cluster: List[Dict[str, Any]], analysis: Dict[str, Any], wiki_dir: str = "wiki") -> str:
    """Generate Markdown post-mortem with YAML frontmatter in wiki/."""
    os.makedirs(wiki_dir, exist_ok=True)
    inc_id = f"INC-2026-0805-{cluster_id:04d}"
    sample = cluster[0]
    
    timestamps = [item.get("timestamp") or item.get("first_seen") for item in cluster if item.get("timestamp")]
    first_seen = min(timestamps) if timestamps else "2026-08-05T07:00:00Z"
    last_seen = max(timestamps) if timestamps else "2026-08-05T07:30:00Z"
    total_events = sum(item.get("event_count", 1) for item in cluster)

    affected_services = list(set(item.get("service") for item in cluster if item.get("service")))

    def clean_yaml_val(val: Any) -> str:
        return str(val or "").replace('"', "'").replace("\n", " ").strip()

    title_clean = clean_yaml_val(analysis.get('title'))
    service_clean = clean_yaml_val(sample.get('service', 'unknown'))
    severity_clean = clean_yaml_val(analysis.get('severity', 'ERROR'))
    category_clean = clean_yaml_val(analysis.get('category', 'General Error'))
    summary_clean = clean_yaml_val(analysis.get('root_cause_summary', ''))

    content = f"""---
id: {inc_id}
title: "{title_clean}"
service: "{service_clean}"
severity: "{severity_clean}"
category: "{category_clean}"
root_cause_summary: "{summary_clean}"
first_seen: "{first_seen}"
last_seen: "{last_seen}"
event_count: {total_events}
affected_services:
{chr(10).join(f'  - "{clean_yaml_val(s)}"' for s in affected_services)}
correlated_incidents: []
---

# Incident Report: {analysis.get('title')}

## Operational Summary
- **Incident ID**: `{inc_id}`
- **Primary Service**: `{sample.get('service')}`
- **Severity**: `{analysis.get('severity')}`
- **Category**: `{analysis.get('category')}`
- **Total Events**: `{total_events}`

## Root Cause Analysis
{analysis.get('root_cause_summary')}

## Symptoms & Failure Impact
{analysis.get('symptoms')}

## Recommended Remediation
{analysis.get('suggested_action')}

## Correlated Incident Cascades
*No correlated incident wikilinks assigned yet. Run `link.py` to auto-link.*

## Stack Trace Signature
```
{sample.get('stack_trace') or sample.get('message')}
```
"""

    file_path = os.path.join(wiki_dir, f"{inc_id}.md")
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content)

    return file_path


def classify_all_anomalies(raw_dir: str = "raw", wiki_dir: str = "wiki") -> int:
    """Classify all raw logs and populate wiki/ vault."""
    logs = load_raw_logs(raw_dir)
    if not logs:
        print(f"[!] No raw log files found in '{raw_dir}'. Run 'python capture.py --simulate' first.")
        return 0

    print(f"[*] Loaded {len(logs)} raw log payloads from '{raw_dir}/'. Clustering anomalies...")
    clusters = group_logs_into_clusters(logs)
    print(f"[*] Grouped into {len(clusters)} distinct error & telemetry clusters.")

    incident_count = 0
    for idx, (c_key, c_logs) in enumerate(clusters.items()):
        # Only create wiki incidents for WARN, ERROR, or CRITICAL clusters
        sample_level = c_logs[0].get("log_level", "INFO")
        if sample_level in ["ERROR", "CRITICAL", "WARN"] or len(c_logs) > 5:
            incident_count += 1
            analysis = call_llm_classification(c_logs)
            out_file = write_wiki_incident(incident_count, c_key, c_logs, analysis, wiki_dir)

    print(f"[SUCCESS] Anomaly classification complete: {incident_count} incident post-mortems generated in '{wiki_dir}/'.")
    return incident_count


def main():
    classify_all_anomalies(raw_dir="raw", wiki_dir="wiki")


if __name__ == "__main__":
    main()
