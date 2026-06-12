"""
Elasticsearch Transport Layer Security Analysis
Research tool for analyzing ES/OpenSearch cluster transport security

Analyzes:
- TLS handshake configuration
- Node authentication
- Cluster state exposure (unauthenticated endpoints)
- Common misconfigurations in Algerian enterprise deployments
"""

import socket
import json
import ssl
import http.client
from dataclasses import dataclass
from typing import Optional


@dataclass
class TransportSecurityReport:
    host: str
    port: int
    tls_enabled: bool
    auth_required: bool
    exposed_endpoints: list[str]
    cluster_name: Optional[str]
    node_count: Optional[int]
    version: Optional[str]
    risk_level: str
    findings: list[str]


UNAUTHENTICATED_PROBE_ENDPOINTS = [
    "/",
    "/_cluster/health",
    "/_cluster/stats",
    "/_nodes",
    "/_cat/indices",
    "/_cat/nodes",
    "/_cat/shards",
    "/_security/user",
]

MISCONFIGURATION_PATTERNS = {
    "no_auth": "Cluster accessible without authentication — high risk",
    "default_password": "Default elastic:changeme credentials accepted",
    "plain_transport": "Transport layer not encrypted (no TLS)",
    "cluster_state_exposed": "_cluster/state accessible without auth",
    "nodes_info_exposed": "_nodes/stats accessible — reveals cluster topology",
}


def check_http_endpoint(host: str, port: int, path: str, use_tls: bool = False) -> Optional[dict]:
    """Probe an ES/OpenSearch HTTP endpoint."""
    try:
        if use_tls:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            conn = http.client.HTTPSConnection(host, port, context=ctx, timeout=5)
        else:
            conn = http.client.HTTPConnection(host, port, timeout=5)

        conn.request("GET", path, headers={"User-Agent": "ESResearch/1.0"})
        resp = conn.getresponse()
        body = resp.read(4096).decode("utf-8", errors="replace")
        conn.close()

        return {
            "status": resp.status,
            "body": json.loads(body) if resp.headers.get("content-type", "").startswith("application/json") else body,
        }
    except Exception as e:
        return {"error": str(e)}


def analyze_cluster(host: str, port: int = 9200) -> TransportSecurityReport:
    """
    Analyze an Elasticsearch/OpenSearch cluster for security misconfigurations.
    For use in authorized penetration testing and security audits only.
    """
    findings = []
    exposed = []
    cluster_name = None
    node_count = None
    version = None

    # Check TLS
    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        with socket.create_connection((host, port), timeout=5) as raw_sock:
            with ctx.wrap_socket(raw_sock, server_hostname=host) as tls_sock:
                tls_enabled = True
    except (ssl.SSLError, ConnectionResetError):
        tls_enabled = False
        findings.append(MISCONFIGURATION_PATTERNS["plain_transport"])

    use_tls = tls_enabled

    # Check unauthenticated access
    root = check_http_endpoint(host, port, "/", use_tls)
    auth_required = True
    if root and root.get("status") == 200:
        auth_required = False
        findings.append(MISCONFIGURATION_PATTERNS["no_auth"])
        if isinstance(root.get("body"), dict):
            version = root["body"].get("version", {}).get("number")
            cluster_name = root["body"].get("cluster_name")

    # Probe endpoints
    for endpoint in UNAUTHENTICATED_PROBE_ENDPOINTS:
        result = check_http_endpoint(host, port, endpoint, use_tls)
        if result and result.get("status") in (200, 403):
            if result["status"] == 200:
                exposed.append(endpoint)
                if endpoint == "/_nodes":
                    body = result.get("body", {})
                    if isinstance(body, dict):
                        node_count = len(body.get("nodes", {}))

    risk_level = "LOW"
    if not auth_required:
        risk_level = "CRITICAL"
    elif not tls_enabled:
        risk_level = "HIGH"
    elif exposed:
        risk_level = "MEDIUM"

    return TransportSecurityReport(
        host=host,
        port=port,
        tls_enabled=tls_enabled,
        auth_required=auth_required,
        exposed_endpoints=exposed,
        cluster_name=cluster_name,
        node_count=node_count,
        version=version,
        risk_level=risk_level,
        findings=findings,
    )


def print_report(report: TransportSecurityReport) -> None:
    print(f"\n{'='*60}")
    print(f"Elasticsearch Security Analysis Report")
    print(f"Target: {report.host}:{report.port}")
    print(f"{'='*60}")
    print(f"Risk Level: {report.risk_level}")
    print(f"TLS Enabled: {report.tls_enabled}")
    print(f"Auth Required: {report.auth_required}")
    if report.cluster_name:
        print(f"Cluster: {report.cluster_name}")
    if report.version:
        print(f"Version: {report.version}")
    if report.node_count is not None:
        print(f"Nodes: {report.node_count}")
    if report.exposed_endpoints:
        print(f"\nExposed Endpoints ({len(report.exposed_endpoints)}):")
        for ep in report.exposed_endpoints:
            print(f"  - {ep}")
    if report.findings:
        print(f"\nFindings:")
        for f in report.findings:
            print(f"  [!] {f}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(
        description="ES/OpenSearch transport security analyzer (authorized use only)"
    )
    parser.add_argument("host", help="Target host")
    parser.add_argument("--port", type=int, default=9200)
    args = parser.parse_args()

    print(f"Analyzing {args.host}:{args.port}...")
    report = analyze_cluster(args.host, args.port)
    print_report(report)
