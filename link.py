#!/usr/bin/env python3
"""
PulseLog Phase 3: Dense Vector Correlation & Wikilink Auto-Linker (`link.py`)

Vectorizes incident titles, summaries, and stack traces using TF-IDF / dense matrix,
computes pairwise cosine similarity with sliding temporal decay weighting,
auto-injects [[wikilinks]] for cascading microservice failures,
and saves embeddings.npy + embeddings_meta.json.
"""

import os
import re
import glob
import math
import json
import numpy as np
from datetime import datetime, timezone
from typing import Dict, List, Tuple, Any
from dateutil import parser as dt_parser
from sklearn.feature_extraction.text import TfidfVectorizer


def parse_wiki_file(filepath: str) -> Dict[str, Any]:
    """Parse frontmatter and markdown body of a wiki incident record."""
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    frontmatter = {}
    body = content

    fm_match = re.match(r'^---\s*\n(.*?)\n---\s*\n(.*)$', content, re.DOTALL)
    if fm_match:
        fm_text, body = fm_match.groups()
        for line in fm_text.splitlines():
            if ":" in line:
                key, val = line.split(":", 1)
                key = key.strip()
                val = val.strip().strip('"').strip("'")
                if key in ["event_count"]:
                    try:
                        val = int(val)
                    except ValueError:
                        pass
                frontmatter[key] = val

    inc_id = frontmatter.get("id") or os.path.splitext(os.path.basename(filepath))[0]
    return {
        "filepath": filepath,
        "id": inc_id,
        "title": frontmatter.get("title", ""),
        "service": frontmatter.get("service", ""),
        "severity": frontmatter.get("severity", ""),
        "category": frontmatter.get("category", ""),
        "root_cause_summary": frontmatter.get("root_cause_summary", ""),
        "first_seen": frontmatter.get("first_seen", ""),
        "body": body,
        "frontmatter": frontmatter
    }


def parse_utc_timestamp(ts_str: str) -> datetime:
    """Parse string timestamp into UTC datetime."""
    if not ts_str:
        return datetime.now(timezone.utc)
    try:
        dt = dt_parser.parse(ts_str)
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return datetime.now(timezone.utc)


def compute_temporal_decay(ts1_str: str, ts2_str: str, sigma_minutes: float = 15.0) -> float:
    """Gaussian temporal decay factor based on timestamp difference."""
    t1 = parse_utc_timestamp(ts1_str)
    t2 = parse_utc_timestamp(ts2_str)
    delta_mins = abs((t1 - t2).total_seconds()) / 60.0
    return math.exp(- (delta_mins ** 2) / (2 * (sigma_minutes ** 2)))


def generate_embeddings(records: List[Dict[str, Any]]) -> np.ndarray:
    """Generate dense vector embeddings for incident records."""
    texts = []
    for r in records:
        combined = f"{r['title']} {r['category']} {r['service']} {r['root_cause_summary']} {r['body'][:500]}"
        texts.append(combined)

    vectorizer = TfidfVectorizer(max_features=384)
    sparse_mat = vectorizer.fit_transform(texts)
    embeddings = sparse_mat.toarray()
    
    # Normalize rows to unit L2 norm for cosine similarity
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return embeddings / norms


def inject_wikilinks_into_file(filepath: str, correlations: List[str]):
    """Inject double-bracket [[INC-xxx]] wikilinks into file frontmatter and section."""
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    formatted_links = [f"[[{c}]]" for c in sorted(set(correlations))]
    links_yaml = "\n".join(f'  - "{l}"' for l in formatted_links) if formatted_links else "[]"
    links_md = "\n".join(f"- Correlated Cascade: {l}" for l in formatted_links) if formatted_links else "*No correlated incident cascades detected.*"

    # 1. Update YAML correlated_incidents
    if "correlated_incidents:" in content:
        content = re.sub(
            r'correlated_incidents:\s*\[.*?\]|correlated_incidents:\s*\n(?:\s*-\s*".*?"\n?)*',
            f'correlated_incidents:\n{links_yaml}',
            content,
            flags=re.DOTALL
        )

    # 2. Update Correlated Incident Cascades Section
    section_pattern = r'## Correlated Incident Cascades[\s\S]*?(?=\n#|\Z)'
    new_section = f"## Correlated Incident Cascades\n{links_md}\n\n"
    
    if re.search(section_pattern, content):
        content = re.sub(section_pattern, new_section, content)
    else:
        content += f"\n{new_section}"

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)


def auto_link_incidents(wiki_dir: str = "wiki", threshold: float = 0.35) -> int:
    """Run vector correlation auto-linker on all wiki incidents."""
    files = glob.glob(os.path.join(wiki_dir, "*.md"))
    if len(files) < 2:
        print(f"[*] Found {len(files)} incident note(s) in '{wiki_dir}'. Skipping auto-linking (minimum 2 required).")
        return 0

    print(f"[*] Parsing {len(files)} incident records from '{wiki_dir}/'...")
    records = [parse_wiki_file(fp) for fp in files]

    print("[*] Generating dense vector embeddings...")
    embeddings = generate_embeddings(records)
    
    # Save vector index & metadata
    np.save("embeddings.npy", embeddings)
    meta = [
        {
            "index": i,
            "id": r["id"],
            "title": r["title"],
            "service": r["service"],
            "severity": r["severity"],
            "filepath": r["filepath"]
        }
        for i, r in enumerate(records)
    ]
    with open("embeddings_meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    print("[*] Computing pairwise temporal cosine similarity matrix...")
    n = len(records)
    correlation_map: Dict[str, List[str]] = {r["id"]: [] for r in records}
    link_count = 0

    for i in range(n):
        candidates = []
        for j in range(n):
            if i == j:
                continue
            cos_sim = float(np.dot(embeddings[i], embeddings[j]))
            decay = compute_temporal_decay(records[i]["first_seen"], records[j]["first_seen"])
            adj_sim = cos_sim * decay

            if adj_sim >= 0.65 or (records[i]["service"] != records[j]["service"] and cos_sim >= 0.60):
                candidates.append((j, adj_sim))

        # Keep top 5 strongest correlated incident cascades per node
        candidates.sort(key=lambda x: x[1], reverse=True)
        for j, _ in candidates[:5]:
            id_i = records[i]["id"]
            id_j = records[j]["id"]
            if id_j not in correlation_map[id_i]:
                correlation_map[id_i].append(id_j)
            if id_i not in correlation_map[id_j]:
                correlation_map[id_j].append(id_i)
                link_count += 1

    print(f"[*] Discovered {link_count} cross-service incident correlations. Injecting [[wikilinks]]...")

    for r in records:
        links = correlation_map.get(r["id"], [])
        inject_wikilinks_into_file(r["filepath"], links)

    print(f"[SUCCESS] Vector auto-linking complete: {link_count} [[wikilinks]] injected across {len(records)} incident files.")
    return link_count


def main():
    auto_link_incidents(wiki_dir="wiki", threshold=0.35)


if __name__ == "__main__":
    main()
