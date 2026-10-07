"""Loads routes.yaml and resolves a request path to its route (longest prefix wins)."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import yaml


@dataclass(frozen=True, slots=True)
class Tier:
    limit: int
    window: int


@dataclass(frozen=True, slots=True)
class Route:
    prefix: str
    upstream: str
    auth: Literal["required", "none"]
    tier: str
    websocket: bool = False

    def matches(self, path: str) -> bool:
        return path == self.prefix or path.startswith(self.prefix.rstrip("/") + "/")


@dataclass(frozen=True, slots=True)
class RouteTable:
    routes: tuple[Route, ...]
    tiers: dict[str, Tier]

    @classmethod
    def load(cls, path: Path, upstreams: set[str]) -> "RouteTable":
        data = yaml.safe_load(path.read_text())
        tiers = {name: Tier(**cfg) for name, cfg in data["tiers"].items()}
        routes = tuple(
            sorted((Route(**r) for r in data["routes"]), key=lambda r: len(r.prefix), reverse=True)
        )
        for r in routes:
            if r.upstream not in upstreams:
                raise ValueError(f"route {r.prefix} uses unknown upstream {r.upstream!r}")
            if r.tier not in tiers:
                raise ValueError(f"route {r.prefix} uses unknown tier {r.tier!r}")
            if r.prefix.startswith("/internal"):
                raise ValueError("internal routes must never be exposed")
        return cls(routes=routes, tiers=tiers)

    def resolve(self, path: str, *, websocket: bool = False) -> Route | None:
        segments = path.split("?")[0].split("/")
        if "internal" in segments or ".." in segments:
            return None
        for route in self.routes:
            if route.websocket == websocket and route.matches(path):
                return route
        return None
