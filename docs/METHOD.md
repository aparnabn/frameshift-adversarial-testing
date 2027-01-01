# The frame-shift method

Normal QA follows the spec as written and goes deep on each item. **Frame-shift testing** changes the order:
question the spec first, test broadly second, go deep last.

## Steps

1. **Challenge the requirements.** Before running anything, list every assumption the spec makes: who the users are,
   what data and environment it expects, the order of steps, what counts as success and what is out of scope. Label each as
   *plausible*, *questionable*, *missing* or *contradictory* and say why. Deliver this list before any result.
2. **Breadth-first coverage map.** Touch every feature, entry point, user type, integration and variant at a shallow level.
   Cap the first pass at about two cases per area until the map is complete. Mark each area *covered*, *partly covered* or
   *not covered*.
3. **Rotate perspectives.** One pass each as: a first-time user, a power user, an admin, an AI agent calling the API,
   someone acting in bad faith, and someone on a poor network or an odd locale. Ask what each would do that the spec did not expect.
4. **Cross-cutting checks.** Performance and limits, security, observability, docs, and regressions of known bugs, at breadth level.
5. **Go deep** on the two or three riskiest areas that steps 1-4 exposed.
6. **Reflect.** "What did we not test, and why?" List the remaining blind spots.

## Report format

1. Assumptions challenged, with questions for the requirement owner
2. Coverage map
3. Gaps and unexpected behaviour found while testing broadly
4. Deep-dive findings with severity
5. What was not tested and why

## How this repository maps to the steps

| Step | Where |
|---|---|
| 1 Challenge requirements | docs only (a human or an agent does this before running code) |
| 2 Breadth map | stages 0-2 (shallow checks across catalog, auth, lifecycle, exec, network) |
| 3 Perspectives | stage 3 (bad-faith tenant, noisy neighbour, odd-input user), boundary matrix (malformed-input user) |
| 4 Cross-cutting | boundary matrix, stage 2 limits, redacted evidence log |
| 5 Deep | add focused modules under stages/ for what the earlier stages expose |
| 6 Reflect | DEFERRED rows and the "not run" list in the report |

## Triage vocabulary

Classify every finding before filing it. Fewer false bugs reach developers that way.

- **Product bug**: behaviour contradicts the documented contract or a safety expectation.
- **Documented behaviour**: surprising but written down. Not a bug.
- **Docs gap**: the behaviour is real and sensible but undocumented, or the docs are wrong.
- **Environment**: the staging setup, quota or credential is the cause.

## Honest claims

State the conditions of every measurement (concurrency, region, warm vs cold). A number that only holds at a
lower concurrency than the marketing claim is a finding, not a pass.
