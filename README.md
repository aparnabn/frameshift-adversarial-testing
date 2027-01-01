# Frame-shift adversarial testing for sandbox platforms

[![CI](https://github.com/aparnabn/frameshift-adversarial-testing/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/aparnabn/frameshift-adversarial-testing/actions/workflows/ci.yml)

A staged, evidence-logging test harness for services that run untrusted code in disposable sandboxes (VMs or containers behind a REST API). It packages a testing method, **frame-shift testing**, as runnable code: a read-only reconnaissance stage, a conformance stage, a docs-versus-behaviour stage, and an adversarial stage that is gated behind explicit approval and a non-production target.

> **How this was built:** outcome-directed agentic engineering. Aparna Narayana wrote the specs, test harnesses, acceptance gates and verification loops; AI coding agents wrote much of the code; she reviewed, tested and decided what shipped.

> **Disclaimer:** this is a generic re-implementation of testing methods and harness patterns. It contains no proprietary data, no real endpoints, credentials, account identifiers or customer information, and it is not affiliated with any vendor. Point it only at systems you own or are explicitly authorised to test.

## The problem

Specification-driven testing finds what the spec says. It misses what a bad-faith tenant, a noisy neighbour, an AI agent or a user with odd input will actually do. Code-execution platforms have a large unexpected surface: isolation between tenants, resource exhaustion, stop/start state, network policy that is *stored* but not *enforced*, and error formats that differ between layers. This project makes those checks repeatable, safe to run against your own staging account, and easy to report on.

## The frame-shift method (short version)

Question the spec first, test broadly second, go deep last. Full description in [docs/METHOD.md](docs/METHOD.md).

1. Challenge every assumption in the requirements before running anything.
2. Build a breadth-first coverage map (about two cases per area until the map is complete).
3. Rotate perspectives: first-time user, power user, admin, AI agent, bad-faith user, poor-network user.
4. Cross-cutting checks: limits, security, observability, docs, regressions.
5. Go deep on the two or three riskiest areas.
6. Reflect: list what was **not** tested and why.

## Components

| Path | What it is |
|---|---|
| `sandbox_qa/` | HTTP adapter with evidence logging, redaction, recorder, owned-resource lifecycle and cleanup |
| `stages/stage0_readonly.py` | Read-only reconnaissance: catalog, auth failures, error format. Creates nothing |
| `stages/stage1_conformance.py` | Contract conformance: create validation, lifecycle, exec, stop/start, idempotent delete |
| `stages/stage2_gaps.py` | Documentation versus behaviour: env-var limits, TTL, network policy enforced versus stored, stdin ceiling |
| `stages/stage3_frameshift.py` | Adversarial probes (non-production only): isolation, escape probes, resource exhaustion, hostile names, races. Dangerous cases are listed as DEFERRED and never run |
| `boundary_matrix/` | 41-row data-driven boundary and negative matrix (names, TTL, schema, pagination, exec, ports, identity) with CSV and Markdown output |
| `reporting/render_report.py` | Turns stage results into Markdown and HTML with status colours and optional priority/impact annotations |
| `docs/METHOD.md` | The method and triage vocabulary |
| `sample_output/` | Clearly labelled **synthetic** example output |
| `tests/` | Offline unit tests (no network, no credentials) |

See [ARCHITECTURE.md](ARCHITECTURE.md) for the data flow and the stage gates.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate     # optional: nothing to install, stdlib only
cp .env.example .env                                  # then fill in your own test target
python -m unittest discover -s tests                  # offline checks
python run_all.py --plan                              # what each stage may touch
python -m boundary_matrix.run_matrix --plan           # render the boundary matrix as NOT RUN, no network
python run_all.py --stages 0                          # read-only reconnaissance
python run_all.py --stages 0 1 2                      # + conformance and gaps (creates and deletes own resources)
python run_all.py --stages 0 1 2 3 --approve-adversarial   # non-production only
python -m reporting.render_report results report_out
```

## Configure the target

Set `TARGET_BASE_URL` and `TARGET_API_KEY` (a throwaway account). If your platform's paths or response shapes differ,
override them without touching code: `TARGET_API_PREFIX`, `TARGET_ENDPOINTS_JSON` (endpoint templates),
`TARGET_ID_PATH` and `TARGET_STATE_PATH` (dotted paths into responses), `TARGET_AUTH_SCHEME` and `TARGET_AUTH_HEADER`.
Set `QA_TARGET_ENV=production` to make stage 3 refuse to run. For a platform that is not plain JSON over HTTP, replace
`sandbox_qa/client.py`: the stages depend only on `ApiClient.call()` and the `Resp` fields.

All configuration comes from environment variables or a local `.env` file (ignored by git). Keys are never read from
files that are committed and never written to logs, reports or evidence.

## Safety design

- **Redaction everywhere.** Secrets registered at start-up are replaced by exact match; the target host, resource ids, bearer tokens, key-like assignments, IPs, emails, UUIDs and long opaque strings are scrubbed before anything is written.
- **Self-created-resource-only cleanup.** Every resource gets a run-tagged name and its id is recorded the moment it is created. Cleanup (on exit and on SIGINT/SIGTERM) deletes only those ids. It never lists-and-deletes by pattern.
- **Read-only first.** Stage 0 creates nothing. Each stage must be requested explicitly; stage 3 additionally needs `--approve-adversarial` and refuses production targets.
- **Never executed:** forged credentials, unauthenticated internal control-plane calls and cross-tenant access appear only as DEFERRED rows needing explicit approval and a throwaway account.
- **Evidence is local.** JSONL evidence goes to `evidence/`, results to `results/`; both are git-ignored.
- Probes run inside guests you created and are bounded (timeouts, capped sizes, bounded process counts).

## Engineering notes

- [What broke and how I fixed it](WHAT_BROKE.md): real failures, root causes, fixes and the tests that keep them fixed.

## License

MIT, see [LICENSE](LICENSE).
