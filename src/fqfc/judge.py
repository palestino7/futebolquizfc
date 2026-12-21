"""Juiz dos comentarios: responde SO a primeira pessoa que acertar (uma resposta por post, e pronto).

Compara por 'hash' (a resposta nao fica escrita no repositorio publico). Tambem oculta comentario ofensivo ou
com link (spam), para o post nao virar bagunca.
"""

from __future__ import annotations

import random
import re

from fqfc import state
from fqfc.themes.kit import norm

REPLIES = [
    "🏆 Primeiro a acertar! Mandou muito, @{u}.",
    "⚽ Na mosca, @{u}! Foi o primeiro a acertar.",
    "🏆 @{u} matou a charada primeiro!",
    "🎯 Acertou primeiro, @{u}! Craque demais.",
    "🔥 @{u} foi o primeiro a cravar! Respeito.",
]
BAD_WORDS = {"porra", "caralho", "puta", "merda", "fdp", "vagabundo", "viado", "macaco", "lixo humano", "otario",
             "arrombado", "corno", "buceta", "cu", "vsf", "tnc", "pqp"}
LINK = re.compile(r"https?://|www\.|\.com\b|t\.me/|wa\.me/", re.I)


def accept_hashes(accepts: list[str]) -> list[str]:
    out = set()
    for a in accepts:
        n = norm(a)
        if n:
            out.add(state.h(n))
    return sorted(out)


def candidates(text: str) -> set[str]:
    """Formas a comparar: comentario inteiro, pedacos de 1 a 4 palavras e a letra de 'letra B' / 'B)'."""
    n = norm(text)
    toks = n.split()
    out = {n}
    m = re.fullmatch(r"(?:letra |alternativa |opcao |e a |e o )?([a-d])", n)
    if m:
        out.add(m.group(1))
    for k in range(1, 5):
        for i in range(len(toks) - k + 1):
            piece = " ".join(toks[i:i + k])
            if k == 1 and len(piece) < 4 and piece not in ("v", "m"):
                continue  # 'a', 'e', 'o' soltos no meio da frase nao contam como resposta
            out.add(piece)
    return out


def is_correct(text: str, hashes: set[str], rejects: set[str] | None = None) -> bool:
    """Certo = cita a resposta e nao cita nenhuma alternativa errada (quem chuta duas nao leva)."""
    cs = {state.h(c) for c in candidates(text)}
    return bool(cs & hashes) and not (cs & (rejects or set()))


def offensive(text: str) -> bool:
    n = norm(text)
    toks = set(n.split())
    return bool(LINK.search(text)) or any((w in toks) if " " not in w else (w in n) for w in BAD_WORDS)


def judge_post(meta, slot: dict, own_username: str, rng: random.Random) -> dict:
    """Processa um post: oculta ofensivos e responde o primeiro acerto. Retorna o que mudou."""
    res = {"hidden": 0, "winner": None}
    judge = slot.setdefault("judge", {"done": False})
    comments = meta.ig_comments(slot["ig_id"])
    comments.sort(key=lambda c: c.get("timestamp", ""))
    hashes = set(slot.get("accept_hashes", []))
    rejects = set(slot.get("reject_hashes", [])) - hashes
    for c in comments:
        if c.get("username") == own_username:
            continue
        if not c.get("hidden") and offensive(c.get("text", "")):
            try:
                meta.ig_hide(c["id"])
                res["hidden"] += 1
            except Exception:  # noqa: BLE001 - moderacao nunca derruba a rodada
                pass
            continue
        if judge.get("done"):
            continue
        if is_correct(c.get("text", ""), hashes, rejects):
            meta.ig_reply(c["id"], rng.choice(REPLIES).format(u=c.get("username", "")))
            judge.update({"done": True, "winner": c.get("username"), "comment_id": c["id"],
                          "at": c.get("timestamp")})
            res["winner"] = c.get("username")
    return res
