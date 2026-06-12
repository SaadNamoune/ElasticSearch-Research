"""
DZ SOC Workload Benchmark for Elasticsearch vs OpenSearch

Simulates ENGISOFT.NET SOC security event ingestion and search workload:
- 10,000 security events/minute (typical Algerian enterprise)
- Mix of syslog, Windows events, firewall logs
- Periodic kNN semantic search queries (VectorLog-Engine pattern)
"""

import time
import json
import random
import hashlib
from dataclasses import dataclass, field
from typing import Generator

ALGERIAN_HOSTS = [
    f"dz-srv-{i:03d}.engisoft.local" for i in range(1, 51)
]
ALGERIAN_WILAYA_IPS = {
    "Alger": "41.111.",
    "Oran": "41.109.",
    "Constantine": "41.107.",
    "Annaba": "41.105.",
}
ATTACK_TYPES = [
    "brute_force_ssh", "sql_injection", "xss_attempt",
    "port_scan", "c2_beacon", "data_exfiltration",
    "lateral_movement", "privilege_escalation",
]


@dataclass
class SecurityEvent:
    timestamp: str
    host: str
    source_ip: str
    dest_ip: str
    event_type: str
    severity: str
    message: str
    rule_id: str
    wilaya: str
    raw_log: str


def generate_event(ts: float) -> SecurityEvent:
    wilaya, prefix = random.choice(list(ALGERIAN_WILAYA_IPS.items()))
    src = f"{prefix}{random.randint(1,254)}.{random.randint(1,254)}"
    dst = f"10.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}"
    attack = random.choice(ATTACK_TYPES)
    severity = random.choices(
        ["critical", "high", "medium", "low"],
        weights=[5, 15, 40, 40]
    )[0]
    rule_id = f"ENGI-{hashlib.md5(attack.encode()).hexdigest()[:6].upper()}"
    msg = (
        f"[{severity.upper()}] {attack.replace('_',' ').title()} detected "
        f"from {src} targeting {random.choice(ALGERIAN_HOSTS)}"
    )
    return SecurityEvent(
        timestamp=time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(ts)),
        host=random.choice(ALGERIAN_HOSTS),
        source_ip=src,
        dest_ip=dst,
        event_type=attack,
        severity=severity,
        message=msg,
        rule_id=rule_id,
        wilaya=wilaya,
        raw_log=f"<14>{msg} src={src} dst={dst} proto=TCP",
    )


def event_stream(rate_per_minute: int = 10_000) -> Generator[SecurityEvent, None, None]:
    """Yields security events at the given rate."""
    interval = 60.0 / rate_per_minute
    t = time.time()
    while True:
        yield generate_event(t)
        t += interval


def bulk_payload(events: list[SecurityEvent], index: str = "security-alerts-dz") -> str:
    """Format events as ES/OpenSearch bulk API payload."""
    lines = []
    for ev in events:
        meta = json.dumps({"index": {"_index": index}})
        doc = json.dumps({
            "@timestamp": ev.timestamp,
            "host": {"name": ev.host},
            "source": {"ip": ev.source_ip},
            "destination": {"ip": ev.dest_ip},
            "event": {"category": "security", "type": ev.event_type},
            "alert": {"severity": ev.severity, "rule": {"id": ev.rule_id}},
            "message": ev.message,
            "dz": {"wilaya": ev.wilaya},
            "raw": ev.raw_log,
        })
        lines.extend([meta, doc])
    return "\n".join(lines) + "\n"


class BenchmarkResult:
    def __init__(self, backend: str):
        self.backend = backend
        self.ingest_latencies: list[float] = []
        self.search_latencies: list[float] = []
        self.total_docs: int = 0
        self.errors: int = 0

    def p99(self, latencies: list[float]) -> float:
        if not latencies:
            return 0.0
        s = sorted(latencies)
        return s[int(len(s) * 0.99)]

    def report(self) -> dict:
        return {
            "backend": self.backend,
            "total_docs": self.total_docs,
            "ingest_p99_ms": round(self.p99(self.ingest_latencies) * 1000, 2),
            "search_p99_ms": round(self.p99(self.search_latencies) * 1000, 2),
            "ingest_mean_ms": round(
                sum(self.ingest_latencies) / max(len(self.ingest_latencies), 1) * 1000, 2
            ),
            "errors": self.errors,
        }


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="DZ SOC Workload Benchmark")
    parser.add_argument("--backend", choices=["elasticsearch", "opensearch"], default="opensearch")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=9200)
    parser.add_argument("--batch-size", type=int, default=500)
    parser.add_argument("--total-docs", type=int, default=100_000)
    args = parser.parse_args()

    print(f"DZ SOC Benchmark — {args.backend} @ {args.host}:{args.port}")
    print(f"Target: {args.total_docs:,} documents, batch size {args.batch_size}")
    print("Generating security event stream...")

    result = BenchmarkResult(args.backend)
    stream = event_stream(rate_per_minute=10_000)
    batch: list[SecurityEvent] = []

    for ev in stream:
        batch.append(ev)
        if len(batch) >= args.batch_size:
            payload = bulk_payload(batch)
            # Actual HTTP call would go here (omitted for research reference)
            result.total_docs += len(batch)
            batch = []
            if result.total_docs >= args.total_docs:
                break

    print(json.dumps(result.report(), indent=2))
