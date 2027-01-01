# What broke and how I fixed it: frameshift-adversarial-testing

This file records real failures and risks found while building, deploying and hardening this project, and how each one is now guarded. The project was built through outcome-directed agentic engineering: AI agents wrote much of the code, and I set the specs, test harnesses and acceptance gates and verified the results.

Entries marked **Guarded against** describe a failure mode the code and tests are built to stop. They are not claims that an incident happened.

## 1. The original harness was full of environment-specific details

- **What broke / risk:** Publishing the original adversarial harness would have leaked hostnames, ticket keys and people's names.
- **How it showed up:** The pre-publication review found these details throughout the original code and notes.
- **Root cause:** The harness had been written against one real environment, with no separation between method and target.
- **Fix:** Rebuilt as a clean generic version instead of copying and scrubbing. The target is configured only through `.env`, a redactor scrubs every output, and a secret scan ran before release.
- **How we verify it stays fixed:** `tests/test_offline.py::test_exact_secret_and_host` and `test_patterns` check redaction of registered secrets, hosts, tokens, IPs, emails and UUIDs.
- **Evidence:** Build session notes (16 December 2026); `sandbox_qa/redact.py`; tests above.

## 2. Guarded against: adversarial probes reaching production by accident

- **What broke / risk:** Resource-exhaustion and isolation probes are harmful if they run against production or without sign-off.
- **How it showed up:** Design guard. No incident is claimed.
- **Root cause:** Staged test suites often run everything by default.
- **Fix:** Stage 0 is read-only. Each stage has to be requested explicitly, and stage 3 exits unless `--approve-adversarial` is given. It also records a BLOCKED row and refuses production targets. Forged-credential and cross-tenant cases are never run; they appear only as DEFERRED rows.
- **How we verify it stays fixed:** `run_all.py` (approval check) and `stages/stage3_frameshift.py` (production refusal). `test_cases_well_formed` validates the boundary matrix.
- **Evidence:** `run_all.py`; `stages/stage3_frameshift.py`; `tests/test_offline.py`.

## 3. Guarded against: cleanup deleting resources it did not create

- **What broke / risk:** A test run that is interrupted can leave billable resources behind, and a cleanup that deletes by name pattern can remove other people's resources.
- **How it showed up:** Design guard. No incident is claimed.
- **Root cause:** List-and-delete-by-pattern cleanup is the common shortcut.
- **Fix:** Every resource gets a run-tagged name, and its id is recorded the moment it is created. Cleanup deletes only those ids, on normal exit and on SIGINT or SIGTERM.
- **How we verify it stays fixed:** `sandbox_qa/lifecycle.py` signal handlers. `test_recorder_summary` checks the evidence recorder.
- **Evidence:** `sandbox_qa/lifecycle.py`; README "Safety design".

## Lessons that changed how I build

- **Rebuild rather than scrub.** Copying code and redacting it leaves residue. Re-implementing against a clean interface is safer and produces better code.
- **Gate adversarial testing like a production change:** explicit approval, a non-production check, and deferral for anything that needs a throwaway account.
- **Clean up only what you can prove you created.**
