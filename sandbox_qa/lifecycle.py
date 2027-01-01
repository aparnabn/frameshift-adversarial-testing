"""Resource lifecycle helpers. Cleanup is limited to resources THIS run created."""
from __future__ import annotations

import atexit
import signal
import sys
import time
from typing import Any

from .client import ApiClient, Resp, dig
from .config import Target


class Owned:
    """Registry of resource ids created by this run. Nothing else is ever deleted."""

    def __init__(self, client: ApiClient, target: Target, tag: str) -> None:
        self.client, self.target, self.tag = client, target, tag
        self.ids: list[str] = []
        self._cleaned = False
        atexit.register(self.cleanup)
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, self._on_signal)

    def _on_signal(self, signum: int, _frame: Any) -> None:
        print(f"signal {signum}: cleaning up own resources", flush=True)
        self.cleanup()
        sys.exit(130)

    def name(self, label: str) -> str:
        return f"qa-{label}-{self.tag}"

    def create(self, label: str, ttl: int | None = 900, **extra: Any) -> tuple[str | None, Resp]:
        body: dict[str, Any] = {"name": self.name(label)}
        if ttl is not None:
            body["ttl_seconds"] = ttl
        body.update(extra)
        resp = self.client.call("POST", self.target.url("sandboxes"), body)
        rid = dig(resp.data, self.target.id_path) if resp.data else None
        if rid:
            self.ids.append(rid)
        return rid, resp

    def state(self, rid: str) -> str | None:
        resp = self.client.call("GET", self.target.url("sandbox", id=rid))
        return dig(resp.data, self.target.state_path) if resp.data else None

    def wait_state(self, rid: str, wanted: set[str], limit: float = 120, poll: float = 2) -> str | None:
        deadline, state = time.time() + limit, None
        while time.time() < deadline:
            state = self.state(rid)
            if state and state.upper() in {w.upper() for w in wanted}:
                return state
            time.sleep(poll)
        return state

    def new_active(self, label: str, **kw: Any) -> str | None:
        rid, _ = self.create(label, **kw)
        if rid and self.wait_state(rid, {"ACTIVE", "RUNNING", "READY"}):
            return rid
        return rid

    def exec(self, rid: str, cmd: str, timeout_seconds: int = 30, **extra: Any) -> Resp:
        body = {"cmd": cmd, "timeout_seconds": timeout_seconds}
        body.update(extra)
        return self.client.call("POST", self.target.url("exec", id=rid), body, timeout=timeout_seconds + 30)

    def cleanup(self) -> dict[str, int]:
        if self._cleaned:
            return {}
        self._cleaned = True
        deleted = 0
        for rid in self.ids:
            resp = self.client.call("DELETE", self.target.url("sandbox", id=rid))
            deleted += int(resp.status in (200, 202, 204, 404))
        print(f"cleanup: {deleted}/{len(self.ids)} own resources removed", flush=True)
        return {"created": len(self.ids), "deleted": deleted}
