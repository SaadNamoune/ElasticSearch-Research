# Elasticsearch CVE Analysis — Research Notes

## CVEs Analyzed in This Research

### CVE-2021-22145 — Memory Disclosure via Aggregations

**CVSS**: 4.9 (Medium)  
**Affected**: Elasticsearch 7.13.0–7.13.1  
**Type**: CWE-209 (Information Exposure Through Error Message)

**Summary**: An attacker with `monitor` privilege could trigger an OOM-adjacent condition during aggregation that caused internal heap memory bytes to be included in error responses.

**Root Cause** (from source analysis):
- `BucketsAggregator.java`: bucket count check was post-collection, not pre-allocation
- Memory circuit breaker `IndicesQueryCache` did not account for aggregation temp buffers

**Patch**: Added pre-flight bucket count estimate in `AggregatorFactories.build()` before collection begins.

**Impact for Algerian enterprises**: Low direct risk, but demonstrates that read-only roles still present attack surface. Relevant for CRSSI audits.

---

### CVE-2021-22144 — Arbitrary Code Execution via Mustache Injection

**CVSS**: 6.5 (Medium)  
**Affected**: Elasticsearch 7.x with Mustache template scripts enabled  
**Type**: CWE-94 (Improper Control of Code Generation)

**Summary**: Mustache template renderer allowed accessing Java system properties via `{{sys['java.class.path']}}`, enabling information disclosure. In cluster configurations where `script.allowed_types: stored`, this expanded to partial RCE.

**Relevance to Research**: Watcher alerting (used in ObservaBoard alert notifications) uses Mustache templates. Research verified ObservaBoard's `siem_api.ts` routes do not expose template rendering to untrusted input.

---

### CVE-2023-31419 — Stack Overflow via Regex in Query String

**CVSS**: 7.5 (High)  
**Affected**: Elasticsearch < 8.9.0  
**Type**: CWE-121 (Stack-Based Buffer Overflow)

**Summary**: Specially crafted wildcard query strings (`?`) caused unbounded regex backtracking in Lucene's `RegexpQuery`, leading to stack overflow and node crash (DoS).

**PoC Query**:
```
GET /index/_search
{
  "query": {
    "query_string": {
      "query": "a" + ("?a" * 300)
    }
  }
}
```

**Root Cause**: `RegexpQuery` in Lucene 9.5 did not cap NFA state exploration.

**Mitigation**: Upgraded to ES 8.9.0+. In research environment: `search.max_regex_length: 1000` cluster setting.

---

### Transport Protocol Attack Surface (Ongoing Research)

**Class under analysis**: `org.elasticsearch.transport.TcpTransport`  
**Attack surface**: Node discovery via `_cluster/state` gossip

When `network.host: 0.0.0.0` is set without `xpack.security.enabled: true`:
1. Any host can connect to port 9300 (transport)
2. Node join protocol accepts `HandshakeRequest` without credential check
3. A fake node can observe cluster state, shard locations, and node metadata

**Recommendation for Algerian deployments**:
```yaml
# elasticsearch.yml
network.host: _local_
xpack.security.enabled: true
xpack.security.transport.ssl.enabled: true
xpack.security.transport.ssl.verification_mode: full
cluster.initial_master_nodes: ["dz-es-master-01"]
```

---

## Summary Table

| CVE | Severity | ES Versions | Fixed In | DZ Impact |
|---|---|---|---|---|
| CVE-2021-22145 | Medium | 7.13.0-7.13.1 | 7.13.2 | Low |
| CVE-2021-22144 | Medium | 7.x (Mustache) | 7.13.3 | Medium (Watcher) |
| CVE-2023-31419 | High | <8.9.0 | 8.9.0 | High (DoS) |
| Transport gossip | High | All (misconfigured) | Config fix | Critical |

## Research Tools

- `dz/security/transport_analysis.py` — automated misconfiguration scanner
- `dz/benchmarks/soc_workload_benchmark.py` — stress testing under SOC workloads
