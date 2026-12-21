"""Pecas de texto sobre paises (artigo, preposicao) e recorte com zoom de fotos."""

from __future__ import annotations


from PIL import Image

from fqfc.render import (ease_back)

FLAGS: dict[str, str] = {}  # pais -> url da bandeira (preenchido a partir de data/cups.json)
HASHTAGS = ["#futebol", "#quizdefutebol", "#futebolbrasileiro", "#desafio", "#futebolraiz"]
ART = {"Brasil": "o", "Uruguai": "o", "Chile": "o", "México": "o", "Catar": "o", "Japão": "o",
       "Estados Unidos": "os"}  # o resto e feminino (a Italia, a Franca...)


def artigo(pais: str) -> str:
    return ART.get(pais, "a")


def em(pais: str) -> str:
    if pais == "Coreia do Sul e Japão":
        return "na Coreia do Sul e no Japão"
    a = artigo(pais)
    return {"o": "no", "os": "nos", "a": "na"}[a] + " " + pais


def punch(t: float) -> float:
    return 1.12 - 0.12 * ease_back(t / 0.5)


def zoomed(photo: Image.Image, w: int, h: int, zoom: float, fx: float = 0.5, fy: float = 0.5) -> Image.Image:
    """Recorte w:h com zoom (zoom=1: foto inteira enquadrada) centrado em (fx, fy) da foto."""
    pw, ph = photo.size
    r = w / h
    cw, ch = (pw, pw / r) if pw / ph < r else (ph * r, ph)
    cw, ch = cw / zoom, ch / zoom
    cx = min(max(fx * pw, cw / 2), pw - cw / 2)
    cy = min(max(fy * ph, ch / 2), ph - ch / 2)
    box = (int(cx - cw / 2), int(cy - ch / 2), int(cx + cw / 2), int(cy + ch / 2))
    return photo.crop(box).resize((w, h), Image.BILINEAR)
