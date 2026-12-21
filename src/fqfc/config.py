"""Configuracao: variaveis de ambiente (no GitHub, vem dos Secrets) ou o arquivo .env local (nunca vai pro git)."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load_env() -> None:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip().strip('"\''))


def need(name: str) -> str:
    load_env()
    v = os.environ.get(name, "")
    if not v:
        raise RuntimeError(f"{name} nao configurado")
    return v


GRAPH_VERSION = "v26.0"
