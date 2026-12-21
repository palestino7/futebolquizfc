"""Estado do perfil em JSON dentro do repositorio (state/): agenda, posts publicados, metricas e aprendizado.

Repositorio publico: nada de segredo aqui. As respostas ficam so como 'hash' (o juiz compara sem guardar o texto).
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

from fqfc.config import ROOT

BRT = timezone(timedelta(hours=-3))
STATE = ROOT / "state"
POSTS = STATE / "posts.json"
LEARNING = STATE / "learning.json"
START = date(2026, 12, 24)  # primeiro Reel

THEMES = ["trajetoria", "que_final", "quem_jogou_mais", "que_time", "que_estadio", "nunca_jogou",
          "verdade_mentira", "jogaram_juntos", "quiz", "que_ano"]
THEME_NAMES = {
    "trajetoria": "Quem é esse jogador?", "que_final": "Que final foi essa?", "quem_jogou_mais": "Quem jogou mais?",
    "que_time": "Que time é esse?", "que_estadio": "Que estádio é esse?", "nunca_jogou": "Em que time ele nunca jogou?",
    "verdade_mentira": "Verdade ou mentira", "jogaram_juntos": "Em que time eles jogaram juntos?",
    "quiz": "Pergunta de craque", "que_ano": "Que ano foi esse?",
}
# Formatos aprovados pelo usuario. Tema fora desta lista nunca e publicado: o horario usa um aprovado.
APPROVED = {"trajetoria"}


def now() -> datetime:
    return datetime.now(UTC)


def h(text: str) -> str:
    return hashlib.sha256(("fqfc|" + text).encode()).hexdigest()[:20]


def load(path: Path, default: dict) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return default


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def posts() -> dict:
    return load(POSTS, {"start": START.isoformat(), "slots": []})


def learning() -> dict:
    return load(LEARNING, {"weights": {t: 1 / len(THEMES) for t in THEMES}, "history": []})


def reels_per_day(d: date) -> int:
    """Semana 1 (ate 03/01/2027): 1 por dia. Semana 2: 2 por dia. Da semana 3 em diante: 3 por dia (teto)."""
    monday_w2 = date(2027, 1, 4)
    if d < monday_w2:
        return 1
    if d < monday_w2 + timedelta(days=7):
        return 2
    return 3


SLOT_TIMES = {1: ["19:00"], 2: ["12:00", "20:00"], 3: ["11:00", "16:00", "21:00"]}


def slot_at(d: date, hhmm: str) -> datetime:
    hh, mm = map(int, hhmm.split(":"))
    return datetime(d.year, d.month, d.day, hh, mm, tzinfo=BRT)
