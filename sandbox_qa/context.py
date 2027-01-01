from __future__ import annotations

import os
import time
from dataclasses import dataclass

from .client import ApiClient
from .config import Target, load_target
from .lifecycle import Owned
from .recorder import Recorder


@dataclass
class Context:
    target: Target
    client: ApiClient
    owned: Owned
    rec: Recorder
    results_dir: str
    tag: str


def make_context(stage: str, results_dir: str = "results") -> Context:
    target = load_target()
    tag = time.strftime("%m%d%H%M%S")
    evidence = os.path.join("evidence", f"{stage}-{tag}.jsonl")
    client = ApiClient(target, evidence)
    return Context(target, client, Owned(client, target, tag), Recorder(stage), results_dir, tag)
