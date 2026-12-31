"""Environment-driven server configuration."""

import os

# Cloud Run and containers reach the process through the container's interface, so a wildcard
# bind is the only default that works there; BE_HOST narrows it. Suppressed because binding
# every interface is the intended server behaviour, not an accidental hardcoded address.
DEFAULT_HOST = "0.0.0.0"  # nosec B104


def resolve_bind(env=None):
    """Resolve the backend bind address and port.

    Precedence:
      deployment (Cloud Run injects K_SERVICE and PORT) -> PORT wins
      development                                      -> BE_PORT, then PORT, then 8000

    Honouring PORT ahead of BE_PORT on Cloud Run means a stale BE_PORT left in a shell
    or .env cannot shadow the real port the platform assigned.

    BE_HOST selects the interface, defaulting to DEFAULT_HOST (all interfaces) so the dev
    container and Cloud Run can reach the server; set BE_HOST=127.0.0.1 to keep it local.
    """
    env = os.environ if env is None else env
    if env.get("K_SERVICE"):
        port = env.get("PORT") or env.get("BE_PORT") or "8000"
    else:
        port = env.get("BE_PORT") or env.get("PORT") or "8000"
    return env.get("BE_HOST") or DEFAULT_HOST, int(port)
