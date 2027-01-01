# Architecture

> **How this was built:** outcome-directed agentic engineering. Aparna Narayana wrote the specs, test harnesses, acceptance gates and verification loops; AI coding agents wrote much of the code; she reviewed, tested and decided what shipped.

## Components and data flow

```mermaid
flowchart LR
  ENV[".env / environment variables"] --> CFG["config.load_target()"]
  CFG --> CLI["ApiClient (HTTP adapter)"]
  CFG --> RED["Redactor (secrets, host, ids, patterns)"]
  RUN["run_all.py (stage gates)"] --> S0["Stage 0 read-only"]
  RUN --> S1["Stage 1 conformance"]
  RUN --> S2["Stage 2 doc-vs-behaviour"]
  RUN --> S3["Stage 3 adversarial (non-prod, approved)"]
  MAT["boundary_matrix (data-driven)"] --> CLI
  S0 & S1 & S2 & S3 --> CLI
  CLI -->|requests| TGT[("Target sandbox platform (staging)")]
  CLI -->|redacted JSONL| EV["evidence/*.jsonl"]
  S0 & S1 & S2 & S3 --> REC["Recorder (PASS / FAIL / INFO / BLOCKED / DEFERRED)"]
  MAT --> REC
  S1 & S2 & S3 --> OWN["Owned registry (ids created by this run)"]
  OWN -->|cleanup on exit or signal| TGT
  RED --> CLI
  REC --> RES["results/*.json"]
  RES --> RPT["reporting/render_report.py"]
  RPT --> OUT["report.md / report.html"]
```

## Stage gates

```mermaid
flowchart TD
  A["Stage 0: read-only. Creates nothing"] -->|explicitly requested| B["Stage 1: conformance. Own resources only"]
  B --> C["Stage 2: docs vs behaviour. Bounded inputs"]
  C -->|"--approve-adversarial AND target is not production"| D["Stage 3: adversarial probes inside own guests"]
  D --> E["DEFERRED list: forged auth, internal control plane, cross-tenant. Never executed"]
```

## Test categories

| Category | Stage | Examples |
|---|---|---|
| Catalog and auth | 0 | list sizes/templates, missing and bad credentials, error body is JSON not HTML |
| Contract and lifecycle | 1 | create validation, active state, exec output and exit codes, timeout, stop/start, idempotent delete |
| Docs vs behaviour | 2 | env-var count and name rules, default TTL, network policy enforced on the data plane, stdin ceiling |
| Isolation and escape | 3 | cross-sandbox file visibility, kernel identity, host sockets, metadata address |
| Resource exhaustion | 3 | memory hog, bounded process flood, usable afterwards |
| Hostile input | 3 and matrix | traversal-style, homoglyph and normalisation names, malformed JSON, huge values |
| Concurrency | 3 | concurrent same-name create |
| Boundary matrix | matrix | 41 request cases with allowed-status sets |

## Evidence logging

Every request passes through `ApiClient.call()`. After redaction a record (timestamp, method, path, request excerpt,
status, elapsed, selected response headers, response excerpt) is appended to `evidence/<stage>-<tag>.jsonl`.
Stage results are separate: `results/<stage>.json` with one row per check.

## Resource lifecycle

`Owned.create()` registers the id immediately. `Owned.cleanup()` runs on normal exit, on exception (finally block in
`run_all.py`) and on SIGINT/SIGTERM. Names embed a per-run tag, but the tag is only a label: deletion is by recorded id.

## Extending

- New check: add a function to a stage module using `ctx.rec.check(...)` or `ctx.rec.add(...)`.
- New boundary case: add a row to `boundary_matrix/cases.py`.
- Different transport (SDK, gRPC, MCP): provide an adapter with the same `call()` contract, or see the sibling projects for SDK and MCP journey testers.
