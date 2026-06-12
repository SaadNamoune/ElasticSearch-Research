# Architecture — ElasticSearch-Research

## Elasticsearch Internal Architecture

```
Client Request (HTTP/REST)
         │
         ▼
┌─────────────────────────────────────────────────────────────┐
│                    REST Layer                               │
│   Netty4HttpServerTransport → HttpPipelinedRequest         │
│   RestController → Route matching → RestHandler            │
└─────────────────────────┬───────────────────────────────────┘
                          │ DispatchRequest
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                   Transport Layer                           │
│   TransportAction → ActionFilters → NodeClient             │
│   SecurityTransportFilter (TLS mTLS)                       │
└─────────────────────────┬───────────────────────────────────┘
                          │ ShardRouting
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                   Shard Engine                              │
│   ┌──────────────┐   ┌──────────────┐   ┌──────────────┐  │
│   │ InternalEngine│  │ReadOnlyEngine│   │  NoOpEngine  │  │
│   │ (primary     │  │(frozen/static│   │  (stateless  │  │
│   │  shard)      │  │ indices)     │   │   hollow)    │  │
│   └──────┬───────┘  └──────────────┘   └──────────────┘  │
│          │                                                  │
│   ┌──────▼───────────────────────────────────────────┐    │
│   │                Lucene                             │    │
│   │  IndexWriter → SegmentMerger → DirectoryReader   │    │
│   │  KnnFloatVectorField (HNSW) → KnnVectorQuery     │    │
│   └──────┬───────────────────────────────────────────┘    │
│          │                                                  │
│   ┌──────▼──────┐   ┌─────────────┐                       │
│   │  Translog   │   │  Snapshots  │                       │
│   │  (durability│   │  (S3/HDFS   │                       │
│   │   journal)  │   │   backup)   │                       │
│   └─────────────┘   └─────────────┘                       │
└────────────────────────────────────────────────────────────┘
```

## HNSW Vector Index Architecture

```
Document Ingestion
       │
       ▼ Dense vector field (384-dim float32)
       
┌─────────────────────────────────────────────────┐
│              Lucene HNSW Graph                  │
│                                                 │
│  Level 2: [ n1 ]────────────── [ n5 ]          │
│             │                    │              │
│  Level 1: [ n1 ]──[ n2 ]──[ n3 ]──[ n5 ]      │
│             │       │       │       │           │
│  Level 0: [n1]─[n2]─[n3]─[n4]─[n5]─[n6]─[n7] │
│            ↑                                    │
│       Entry point (layer 2)                    │
│                                                 │
│  Parameters: m=16, ef_construction=128          │
│  Similarity: cosine (via inner product norm)   │
└─────────────────────────────────────────────────┘
       │
       ▼ k-NN query: ef_search=100, k=10
       
Top-k results → Rescorer (BM25 hybrid) → Response
```

## Cluster Coordination

```
┌─────────────────────────────────────────────────────────────┐
│                   Cluster State                             │
│                                                             │
│   ┌──────────────┐  ClusterState  ┌──────────────────────┐ │
│   │ Master Node  │───publish──────► Data Nodes (x N)     │ │
│   │              │                │                      │ │
│   │ Coordination │◄───ack─────────│ Shard operations     │ │
│   │ (Raft-like)  │                │ Index/Delete/Get     │ │
│   └──────────────┘                └──────────────────────┘ │
│                                                             │
│   Master responsibilities:                                  │
│   - Shard allocation (AllocationDeciders)                  │
│   - Index template management                              │
│   - Node join/leave coordination                           │
│   - Cluster settings management                            │
└─────────────────────────────────────────────────────────────┘
```

## Security Architecture (x-pack)

```
Request → RestController
              │
              ▼ AuthenticationFilter
         Authentication
         ┌──────────────────────────────┐
         │  RealmChain (ordered)        │
         │  ├── NativeRealm (local)     │
         │  ├── LdapRealm              │
         │  ├── SamlRealm              │
         │  └── PKIRealm (cert-based)  │
         └──────────────────────────────┘
              │
              ▼ AuthorizationService
         Authorization
         ┌──────────────────────────────┐
         │  RolesStore                  │
         │  ├── Index-level privileges  │
         │  ├── Field-level security    │
         │  └── Document-level security │
         └──────────────────────────────┘
              │
              ▼
         ActionFilters → Transport → Shard
```

## Research Environment (DZ Lab Setup)

```
┌─────────────────────────────────────────────────────────────┐
│               Research Lab Network                          │
│                                                             │
│  ┌───────────────┐   ┌───────────────┐  ┌───────────────┐  │
│  │  ES Node 1    │   │  ES Node 2    │  │  ES Node 3    │  │
│  │  (master)     │   │  (data)       │  │  (data/ingest)│  │
│  │  32GB RAM     │   │  64GB RAM     │  │  64GB RAM     │  │
│  │  1TB NVMe     │   │  4TB NVMe     │  │  4TB NVMe     │  │
│  └───────┬───────┘   └───────┬───────┘  └───────┬───────┘  │
│          └───────────────────┴──────────────────┘          │
│                          ES Transport (9300)                │
│                                                             │
│  ┌───────────────────────────────────────────────────────┐  │
│  │              Traffic Generator                        │  │
│  │  Apache JMeter / Rally (esrally) benchmark harness   │  │
│  │  Custom DZ SOC workload: 10K events/min syslog data  │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```
