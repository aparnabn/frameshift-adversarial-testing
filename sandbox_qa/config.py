"""Target configuration, read only from environment variables (or a local .env file)."""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field

from .redact import REDACT


def load_dotenv(path: str = ".env") -> None:
    """Tiny .env loader (no third-party dependency). Existing environment variables win."""
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))


DEFAULT_ENDPOINTS = {
    "flavors": "/flavors",
    "templates": "/templates",
    "sandboxes": "/sandboxes",
    "sandbox": "/sandboxes/{id}",
    "exec": "/sandboxes/{id}/exec",
    "stop": "/sandboxes/{id}/stop",
    "start": "/sandboxes/{id}/start",
    "network": "/sandboxes/{id}/network",
    "ports": "/sandboxes/{id}/ports",
}


@dataclass
class Target:
    base_url: str
    api_key: str
    api_prefix: str = ""
    region: str = ""
    region_header: str = "x-region"
    auth_scheme: str = "bearer"  # bearer | header
    auth_header: str = "X-API-Key"  # used when auth_scheme == "header"
    env_name: str = "staging"  # staging | qa | production (free text, "production" is special)
    id_path: str = "details.id"
    state_path: str = "details.status"
    endpoints: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_ENDPOINTS))

    @property
    def is_production(self) -> bool:
        return self.env_name.strip().lower() in {"prod", "production", "live"}

    def url(self, key: str, **params: str) -> str:
        return self.endpoints[key].format(**params)


def load_target(require_key: bool = True) -> Target:
    load_dotenv()
    base = os.environ.get("TARGET_BASE_URL", "").strip()
    key = os.environ.get("TARGET_API_KEY", "").strip()
    missing = [n for n, v in (("TARGET_BASE_URL", base),) if not v]
    if require_key and not key:
        missing.append("TARGET_API_KEY")
    if missing:
        sys.exit("Missing environment variables: " + ", ".join(missing) + " (see .env.example)")
    endpoints = dict(DEFAULT_ENDPOINTS)
    endpoints.update(json.loads(os.environ.get("TARGET_ENDPOINTS_JSON", "{}")))
    target = Target(
        base_url=base,
        api_key=key,
        api_prefix=os.environ.get("TARGET_API_PREFIX", ""),
        region=os.environ.get("TARGET_REGION", ""),
        region_header=os.environ.get("TARGET_REGION_HEADER", "x-region"),
        auth_scheme=os.environ.get("TARGET_AUTH_SCHEME", "bearer"),
        auth_header=os.environ.get("TARGET_AUTH_HEADER", "X-API-Key"),
        env_name=os.environ.get("QA_TARGET_ENV", "staging"),
        id_path=os.environ.get("TARGET_ID_PATH", "details.id"),
        state_path=os.environ.get("TARGET_STATE_PATH", "details.status"),
        endpoints=endpoints,
    )
    REDACT.add_secret(key)
    REDACT.add_url(base)
    return target
