#!/usr/bin/env python3
"""
PulseLog Phase 1: Ingestion & Telemetry Normalizer (`capture.py`)

Parses unstructured multi-format logs (JSON logs, Syslog, Python tracebacks, Docker logs),
extracts metadata (timestamps, log levels, service names, trace IDs, stack traces),
deduplicates flash storms via hash buffers, and saves normalized JSON payloads to raw/.
Includes a built-in synthetic log generator (--simulate) producing 1,000+ realistic logs.
"""

import os
import re
import json
import uuid
import hashlib
import argparse

from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
from dateutil import parser as dt_parser


SERVICES = [
    "payment-gateway-service",
    "checkout-api",
    "user-session-service",
    "auth-service",
    "database-cluster-primary",
    "notification-worker",
    "inventory-service",
    "redis-cache-cluster"
]

LOG_LEVELS = ["INFO", "WARN", "ERROR", "CRITICAL"]

ERROR_SCENARIOS = [
    {
        "service": "user-session-service",
        "level": "CRITICAL",
        "message": "Connection Pool Exhaustion: Unable to acquire Redis connection slot within 3000ms",
        "stack_trace": (
            "Traceback (most recent call last):\n"
            "  File \"/app/services/session_manager.py\", line 88, in get_user_session\n"
            "    conn = self.pool.get_connection(timeout=3.0)\n"
            "  File \"/app/lib/redis_pool.py\", line 142, in get_connection\n"
            "RedisConnectionPoolError: Timeout: Connection pool exhausted (max 100 connections reached)"
        ),
        "category": "Connection Pool Exhaustion"
    },
    {
        "service": "payment-gateway-service",
        "level": "ERROR",
        "message": "HTTP 504 Gateway Timeout: Upstream authorization endpoint /v2/charge failed to respond",
        "stack_trace": (
            "Traceback (most recent call last):\n"
            "  File \"/app/controllers/payment.py\", line 105, in process_payment\n"
            "    response = requests.post(AUTH_URL, json=payload, timeout=5.0)\n"
            "  File \"/usr/local/lib/python3.10/site-packages/requests/api.py\", line 115, in post\n"
            "requests.exceptions.ConnectTimeout: HTTPSConnectionPool(host='auth.internal', port=443): Read timed out."
        ),
        "category": "Infrastructure Timeout"
    },
    {
        "service": "checkout-api",
        "level": "ERROR",
        "message": "Transaction Aborted: Dependency failure in payment-gateway-service (HTTP 504)",
        "stack_trace": (
            "Traceback (most recent call last):\n"
            "  File \"/app/routes/checkout.py\", line 64, in submit_order\n"
            "    payment_res = payment_client.charge(cart.total)\n"
            "  File \"/app/clients/payment.py\", line 34, in charge\n"
            "PaymentGatewayError: Payment authorization failed due to upstream network timeout."
        ),
        "category": "Cascading Service Failure"
    },
    {
        "service": "database-cluster-primary",
        "level": "CRITICAL",
        "message": "FATAL: Out of Shared Memory / Deadlock Detected in Postgres Query Worker pid=4812",
        "stack_trace": (
            "2026-08-05 07:15:10 UTC [4812] ERROR: deadlock detected\n"
            "2026-08-05 07:15:10 UTC [4812] DETAIL: Process 4812 waits for ExclusiveLock on transaction 918402; blocked by process 4819.\n"
            "2026-08-05 07:15:10 UTC [4812] HINT: See server log for query details."
        ),
        "category": "Database Lock & Resource Exhaustion"
    },
    {
        "service": "inventory-service",
        "level": "WARN",
        "message": "High Latency Warning: Stock query response time exceeded SLA threshold (1850ms > 500ms)",
        "stack_trace": "WARN [inventory_service.db.query] Query SELECT * FROM stock WHERE item_id IN (...) took 1.852s",
        "category": "Performance Degradation"
    }
]


def normalize_timestamp(ts_str: Optional[str]) -> str:
    """Normalize any timestamp string or epoch into ISO-8601 UTC format."""
    if not ts_str:
        return datetime.now(timezone.utc).isoformat()
    try:
        # Check if float/int epoch
        if isinstance(ts_str, (int, float)) or (isinstance(ts_str, str) and ts_str.replace('.', '', 1).isdigit()):
            dt = datetime.fromtimestamp(float(ts_str), tz=timezone.utc)
            return dt.isoformat()
        dt = dt_parser.parse(ts_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        else:
            dt = dt.astimezone(timezone.utc)
        return dt.isoformat()
    except Exception:
        return datetime.now(timezone.utc).isoformat()


def compute_log_hash(service: str, level: str, message: str) -> str:
    """Compute MD5 hash template for log storm deduplication."""
    clean_msg = re.sub(r'\d+', 'N', message)  # Mask numeric IDs
    raw_str = f"{service}:{level}:{clean_msg}"
    return hashlib.md5(raw_str.encode("utf-8")).hexdigest()[:10]


def parse_raw_log_string(line: str) -> Dict[str, Any]:
    """Parse a single raw log string (JSON format, Syslog, or custom Python traceback line)."""
    line = line.strip()
    if not line:
        return {}

    # 1. Try JSON parsing
    if line.startswith("{") and line.endswith("}"):
        try:
            data = json.loads(line)
            return {
                "log_id": data.get("log_id", f"LOG-{uuid.uuid4().hex[:8].upper()}"),
                "timestamp": normalize_timestamp(str(data.get("timestamp") or data.get("time"))),
                "service": data.get("service") or data.get("service_name") or "unknown-service",
                "environment": data.get("environment") or "production",
                "log_level": (data.get("level") or data.get("log_level") or "INFO").upper(),
                "trace_id": data.get("trace_id") or f"tr-{uuid.uuid4().hex[:8]}",
                "message": data.get("message") or data.get("msg") or "",
                "stack_trace": data.get("stack_trace") or data.get("trace") or "",
                "raw_format": "json"
            }
        except Exception:
            pass

    # 2. Try Regex parsing for Standard Syslog / Python Log string
    # Example: 2026-08-05 07:14:22 [ERROR] payment-gateway-service: Connection timeout
    syslog_match = re.match(
        r'^(?P<timestamp>[\d\-T:\.Z\s]+)\s+\[(?P<level>INFO|WARN|ERROR|CRITICAL)\]\s+(?P<service>[\w\-]+):\s+(?P<message>.*)$',
        line
    )
    if syslog_match:
        gd = syslog_match.groupdict()
        return {
            "log_id": f"LOG-{uuid.uuid4().hex[:8].upper()}",
            "timestamp": normalize_timestamp(gd["timestamp"]),
            "service": gd["service"],
            "environment": "production",
            "log_level": gd["level"],
            "trace_id": f"tr-{uuid.uuid4().hex[:8]}",
            "message": gd["message"],
            "stack_trace": "",
            "raw_format": "syslog"
        }

    # 3. Fallback regex match for generic line
    level_match = re.search(r'\b(INFO|WARN|ERROR|CRITICAL|FATAL)\b', line, re.IGNORECASE)
    level = level_match.group(1).upper() if level_match else "INFO"
    if level == "FATAL":
        level = "CRITICAL"

    return {
        "log_id": f"LOG-{uuid.uuid4().hex[:8].upper()}",
        "timestamp": normalize_timestamp(None),
        "service": "app-service",
        "environment": "production",
        "log_level": level,
        "trace_id": f"tr-{uuid.uuid4().hex[:8]}",
        "message": line[:500],
        "stack_trace": line if len(line) > 100 else "",
        "raw_format": "unstructured_text"
    }


def generate_synthetic_log_dataset(count: int = 1000, output_dir: str = "raw") -> int:
    """Generate 1,000+ realistic error & normal telemetry logs in raw/."""
    os.makedirs(output_dir, exist_ok=True)
    import random

    base_time = datetime(2026, 8, 5, 7, 0, 0, tzinfo=timezone.utc)
    written_count = 0
    hash_buffer: Dict[str, Dict[str, Any]] = {}

    print(f"[*] Simulating {count} application logs and telemetry events...")

    for i in range(count):
        # 30% chance of cascading error scenario, 70% normal telemetry
        is_error = (random.random() < 0.35)
        
        # Advance timestamp slightly
        second_offset = int((i / count) * 1800)  # Spread across 30 minutes
        current_time = datetime.fromtimestamp(base_time.timestamp() + second_offset, tz=timezone.utc)
        ts_iso = current_time.isoformat()

        if is_error:
            scenario = random.choice(ERROR_SCENARIOS)
            service = scenario["service"]
            level = scenario["level"]
            msg = scenario["message"]
            stack = scenario["stack_trace"]
            trace_id = f"tr-cascade-{i // 20:04d}"  # Group 20 events per cascade trace
        else:
            service = random.choice(SERVICES)
            level = random.choice(["INFO", "INFO", "INFO", "WARN"])
            msg = f"Process step executed successfully for request_id={uuid.uuid4().hex[:8]}"
            stack = ""
            trace_id = f"tr-norm-{uuid.uuid4().hex[:8]}"

        log_hash = compute_log_hash(service, level, msg)

        if log_hash in hash_buffer:
            # Aggregate event into existing storm buffer
            hash_buffer[log_hash]["event_count"] += 1
            hash_buffer[log_hash]["last_seen"] = ts_iso
        else:
            log_payload = {
                "log_id": f"LOG-{i+1:05d}-{uuid.uuid4().hex[:4].upper()}",
                "timestamp": ts_iso,
                "first_seen": ts_iso,
                "last_seen": ts_iso,
                "event_count": 1,
                "service": service,
                "environment": "production-us-east-1",
                "log_level": level,
                "trace_id": trace_id,
                "message": msg,
                "stack_trace": stack,
                "log_hash": log_hash,
                "raw_format": "simulated_telemetry"
            }
            hash_buffer[log_hash] = log_payload

    # Flush hash buffer to disk
    for idx, (h_key, payload) in enumerate(hash_buffer.items()):
        out_path = os.path.join(output_dir, f"{idx+1:04d}_{payload['log_id']}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        written_count += 1

    total_events = sum(p["event_count"] for p in hash_buffer.values())
    print(f"[SUCCESS] Telemetry capture complete: {total_events} log events normalized into {written_count} aggregated payloads in '{output_dir}/'.")
    return written_count


def ingest_log_file(file_path: str, output_dir: str = "raw") -> int:
    """Ingest an external log file (JSON or raw text) into raw/."""
    os.makedirs(output_dir, exist_ok=True)
    if not os.path.exists(file_path):
        print(f"[!] Error: File not found at {file_path}")
        return 0

    count = 0
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()

    current_trace_lines = []
    
    for idx, line in enumerate(lines):
        parsed = parse_raw_log_string(line)
        if parsed:
            out_file = os.path.join(output_dir, f"file_ingest_{idx+1:05d}.json")
            with open(out_file, "w", encoding="utf-8") as f_out:
                json.dump(parsed, f_out, indent=2)
            count += 1

    print(f"[SUCCESS] Ingested {count} logs from '{file_path}' into '{output_dir}/'.")
    return count


def main():
    parser = argparse.ArgumentParser(description="PulseLog Ingestion & Telemetry Normalizer")
    parser.add_argument("--simulate", action="store_true", help="Generate synthetic log dataset of 1,000+ events")
    parser.add_argument("--count", type=int, default=1000, help="Number of simulated events (default: 1000)")
    parser.add_argument("--log-file", type=str, default="", help="Path to external log file to ingest")
    parser.add_argument("--output-dir", type=str, default="raw", help="Output directory for raw JSON payloads")

    args = parser.parse_args()

    if args.simulate or (not args.log_file and not os.path.exists("raw")):
        generate_synthetic_log_dataset(count=args.count, output_dir=args.output_dir)
    elif args.log_file:
        ingest_log_file(args.log_file, output_dir=args.output_dir)
    else:
        # Default run simulate if raw is empty
        raw_files = [f for f in os.listdir(args.output_dir) if f.endswith(".json")] if os.path.exists(args.output_dir) else []
        if not raw_files:
            generate_synthetic_log_dataset(count=args.count, output_dir=args.output_dir)
        else:
            print(f"[INFO] Directory '{args.output_dir}' already contains {len(raw_files)} log payloads. Use --simulate to regenerate.")


if __name__ == "__main__":
    main()

