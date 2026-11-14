# Gateway

The only public HTTP entry point (behind nginx). Stateless; scale freely.

- `app/routes.yaml` — prefix → upstream, `auth: required|none`, rate-limit `tier`, `websocket`. Longest prefix wins; anything unlisted 404s; `/internal` can never be routed (`RouteTable.load` refuses it). Add a route here instead of writing code.
- `edge.py` — JWT verify (JWKS from auth, cached) for `auth: required`; sliding-window rate limit keyed by `tier:user` or `tier:ip`. Limiter **fails open** if Redis is down.
- `proxy.py` — streaming httpx proxy; strips hop-by-hop + spoofable headers (`x-user-*`, `x-internal-*`, `x-forwarded-*`), sets X-Forwarded-* and X-Request-ID, keeps repeated Set-Cookie.
- `ws_proxy.py` — relays `/api/v1/ws/*` to session-service; upstream handshake refusal → close 4401, upstream down → 1013.
- `GET /api/v1/config` (no auth, cached 5 min): client-facing tunables from `config/haazri.yaml` (`app/public_config.py`).
- `/health` aggregates upstreams + redis (503 when degraded); `/openapi.json` + `/docs` merge every service's public paths.
- Client IP: `TRUSTED_PROXIES` CIDRs decide whether X-Forwarded-For is honoured (see `common.logging.client_ip`).
