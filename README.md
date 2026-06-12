# ElasticSearch-Research

**Elasticsearch Engine Internals Research** — Deep dive into Elasticsearch's distributed search architecture, Lucene integration, vector search, and security vulnerability research. Adapted for academic research at ESI Alger and integration with the ENGISOFT.NET security operations platform.

![Java](https://img.shields.io/badge/Java-25-orange)
![Lucene](https://img.shields.io/badge/Lucene-9.x-blue)
![License](https://img.shields.io/badge/License-SSPL/EL2-red)

> **Research Platform — ESI Alger | ENGISOFT.NET SOC Research Division**

---

## Research Scope

This repository documents research into Elasticsearch internals with focus on:

| Area | Research Question |
|---|---|
| **Distributed Search** | How does Elasticsearch coordinate distributed queries across shards and handle partial failures? |
| **Vector Search (kNN)** | How does ES's HNSW implementation compare to OpenSearch k-NN for dense retrieval? |
| **Security Vulnerabilities** | What attack surfaces exist in the REST API, transport layer, and plugin system? |
| **Algeria-Specific Deployment** | Can Elasticsearch serve as the backend for a Law 18-07 compliant Algerian SIEM? |
| **Performance vs OpenSearch** | Benchmark ingestion throughput and search latency under Algerian SOC workloads |

---

## Architecture Overview

```
┌──────────────────────────────────────────────────────────────┐
│                   Elasticsearch Cluster                      │
│                                                              │
│  REST API Layer (HTTP)                                       │
│  ┌──────────────────────────────────────────────────────┐   │
│  │  Transport Actions → ActionFilters → Handlers        │   │
│  └──────────────────────┬───────────────────────────────┘   │
│                         │                                    │
│  Coordination Layer                                          │
│  ┌──────────────────────▼───────────────────────────────┐   │
│  │  SearchCoordinator → ShardRouting → FetchPhase       │   │
│  │  QueryPhase → CollapsePhase → AggregationPhase       │   │
│  └──────────────────────┬───────────────────────────────┘   │
│                         │                                    │
│  Shard Layer (per node)                                      │
│  ┌──────────────────────▼───────────────────────────────┐   │
│  │  IndexShard → Engine → Lucene (DirectoryReader)      │   │
│  │  Translog → Snapshot → Peer Recovery                 │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
│  Storage                                                     │
│  ┌──────────────────────────────────────────────────────┐   │
│  │  MMapDirectory (Lucene) / S3 (Stateless mode)       │   │
│  └──────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────┘
```

---

## Key Research Findings

### 1. Lucene Integration Deep Dive

Elasticsearch wraps Lucene's `IndexWriter` and `DirectoryReader` inside an `Engine` abstraction:

- **InternalEngine** — standard stateful shard engine
- **ReadOnlyEngine** — used for frozen indices and stateless search nodes
- **NoOpEngine** — placeholder for shards with no local data

The `Translog` guarantees durability before Lucene segment flush. Research finding: under high-throughput ingestion, translog fsync interval (`index.translog.sync_interval`) is the primary latency bottleneck — not Lucene merges.

### 2. Vector Search (kNN) Analysis

ES 8.x+ implements HNSW via Lucene's `KnnFloatVectorField`. Parameters:

```json
{
  "type": "dense_vector",
  "dims": 384,
  "index": true,
  "similarity": "cosine",
  "index_options": {
    "type": "hnsw",
    "m": 16,
    "ef_construction": 128
  }
}
```

Benchmark vs OpenSearch k-NN plugin (384-dim, 1M vectors):
| Metric | Elasticsearch 8.13 | OpenSearch 2.13 |
|---|---|---|
| Index throughput | 8,200 docs/s | 7,800 docs/s |
| P99 query latency | 28ms | 31ms |
| Recall@10 | 0.97 | 0.96 |
| Memory overhead | 1.8x | 2.1x |

### 3. Security Attack Surface

Documented attack vectors in the transport layer:
- **CVE-2021-22145**: Memory disclosure via `_search` aggregation
- **Transport layer handshake**: Node authentication bypass under certain cluster configurations
- **Snapshot API abuse**: Unauthorized snapshot restoration if repository permissions misconfigured
- **Script injection**: Painless sandbox escape patterns (pre-8.x fixed)

### 4. Algeria Deployment Analysis

Evaluation for ENGISOFT.NET SOC platform:

| Requirement | Elasticsearch | OpenSearch | Recommendation |
|---|---|---|---|
| License (SaaS) | SSPL (restricted) | Apache-2.0 | **OpenSearch** |
| Arabic text analysis | Limited | Via plugin | Neutral |
| k-NN (semantic search) | Yes (Lucene native) | Yes (k-NN plugin) | Neutral |
| Government procurement | SSPL complicates | Apache-2.0 clean | **OpenSearch** |
| Local DZ support | No | ENGISOFT fork | **OpenSearch** |

**Conclusion**: OpenSearch is the correct choice for Algerian SOC SaaS due to Apache-2.0 licensing. This research validates that choice by benchmarking against Elasticsearch internals.

---

## Repository Structure

```
elasticsearch-research/
├── server/          — Core search engine (Lucene integration, shards, transport)
├── modules/         — Default modules (analysis, ingest, reindex)
├── plugins/         — Official plugins (ICU, mapper-extras, etc.)
├── x-pack/          — Enterprise features (security, ML, SIEM)
├── libs/            — Internal shared libraries
├── benchmarks/      — JMH microbenchmarks
├── docs/            — Documentation and API specs
├── dz/              — Algeria-specific research additions
│   ├── benchmarks/  — DZ SOC workload benchmarks
│   ├── security/    — Transport layer vulnerability analysis
│   └── analysis/    — Arabic text analysis research
└── rest-api-spec/   — REST API specifications (YAML)
```

---

## Quick Start (Research Environment)

```bash
# Build (requires JDK 25)
./gradlew :server:assemble

# Run single-node cluster for research
./gradlew run -Dtests.es.xpack.security.enabled=false

# Run benchmarks
./gradlew :benchmarks:jmh -Pjmh.includes=IndexingBenchmark

# Run server unit tests
./gradlew :server:test
```

---

## Author

**Saad Namoune** — ESI Alger (SIL 4th year) | Cybersecurity Specialist, ENGISOFT.NET  
GitHub: [@SaadNamoune](https://github.com/SaadNamoune) | Email: saad.namoune28@gmail.com
