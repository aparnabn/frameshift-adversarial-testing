"""Staged runner. Each stage is a gate: a stage only runs if the previous one is allowed to.

  python run_all.py --plan                       # show the stages and what each may touch
  python run_all.py --stages 0                   # read-only reconnaissance
  python run_all.py --stages 0 1 2               # + conformance and doc-vs-behaviour gaps
  python run_all.py --stages 0 1 2 3 --approve-adversarial   # + adversarial probes (non-production only)
"""
from __future__ import annotations

import argparse
import importlib
import sys

STAGES = {
    0: ("stages.stage0_readonly", "read-only reconnaissance: creates and deletes nothing"),
    1: ("stages.stage1_conformance", "contract conformance: creates and deletes its own resources"),
    2: ("stages.stage2_gaps", "docs-vs-behaviour gaps: own resources, bounded inputs"),
    3: ("stages.stage3_frameshift", "adversarial probes: non-production only, explicit approval flag"),
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stages", type=int, nargs="*", default=[0])
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--approve-adversarial", action="store_true")
    args = parser.parse_args()

    if args.plan:
        for number, (module, description) in STAGES.items():
            print(f"stage {number}: {description}  [{module}]")
        return 0
    if 3 in args.stages and not args.approve_adversarial:
        sys.exit("stage 3 needs --approve-adversarial (and a non-production target)")

    from sandbox_qa.context import make_context

    exit_code = 0
    for number in sorted(args.stages):
        module = importlib.import_module(STAGES[number][0])
        ctx = make_context(f"stage{number}")
        try:
            module.run(ctx)
        finally:
            ctx.owned.cleanup()
            path = ctx.rec.save(ctx.results_dir)
            print(f"stage {number}: {ctx.rec.summary()} -> {path}")
        if ctx.rec.summary().get("FAIL"):
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
