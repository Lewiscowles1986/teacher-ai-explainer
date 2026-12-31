"""Environment-driven server configuration."""

import os


def resolve_bind(env=None):
    """Resolve the backend bind address and port.

    Precedence:
      deployment (Cloud Run injects K_SERVICE and PORT) -> PORT wins
      development                                      -> BE_PORT, then PORT, then 8000

    Honouring PORT ahead of BE_PORT on Cloud Run means a stale BE_PORT left in a shell
    or .env cannot shadow the real port the platform assigned.
    """
    env = os.environ if env is None else env
    if env.get("K_SERVICE"):
        port = env.get("PORT") or env.get("BE_PORT") or "8000"
    else:
        port = env.get("BE_PORT") or env.get("PORT") or "8000"
    return env.get("BE_HOST", "0.0.0.0"), int(port)
