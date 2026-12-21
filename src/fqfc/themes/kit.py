"""Pecas comuns dos temas: carregar imagens reais (com cache), artigos ('no/na', 'pro/pra') e o pacote de saida."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from PIL import Image

from fqfc import wiki
from fqfc.render import Reel

CACHE = Path(__file__).resolve().parents[3] / ".cache" / "img"


@dataclass
class Quiz:
    """Um Reel pronto para renderizar + o que o juiz e a legenda precisam saber."""

    theme: str
    reel: Reel
    question: str                     # 1a linha da legenda
    answer: str                       # resposta certa (NUNCA aparece no video nem na legenda)
    accepts: list[str]                # formas aceitas pelo juiz (nomes, apelidos, letra)
    key: str                          # identifica o conteudo (para nao repetir)
    credits: list[str] = field(default_factory=list)  # creditos das fotos (licenca exige)
    hashtags: list[str] = field(default_factory=list)
    difficulty: str = "medio"
    rejects: list[str] = field(default_factory=list)  # respostas erradas: chutar certa + errada nao vale


@lru_cache(maxsize=256)
def image(url: str) -> Image.Image:
    return Image.open(wiki.download(url, CACHE)).convert("RGBA")


@lru_cache(maxsize=256)
def crest(url: str, box: int) -> Image.Image:
    im = image(url)
    bb = im.getbbox()
    if bb:
        im = im.crop(bb)
    im = im.copy()
    im.thumbnail((box, box), Image.LANCZOS)
    return im


@lru_cache(maxsize=64)
def commons(file: str, width: int = 1080) -> tuple[Image.Image, str] | None:
    """Imagem do Commons + credito. Bandeiras (SVG) chegam convertidas em PNG pelo proprio Commons."""
    ph = wiki.photo_info(file, width)
    if not ph:
        return None
    return image(ph.url), ph.credit


FEM = {"juventus", "roma", "lazio", "fiorentina", "inter de milão", "inter", "sampdoria", "atalanta", "udinese",
       "portuguesa", "ponte preta", "chapecoense", "real sociedad", "salernitana", "reggina", "seleção brasileira",
       "seleção argentina", "seleção portuguesa", "seleção", "lusa", "sampaio corrêa", "academica", "académica"}


def fem(name: str) -> bool:
    return name.lower() in FEM or name.lower().startswith("seleção")


def no(name: str) -> str:
    return ("na " if fem(name) else "no ") + name


def pro(name: str) -> str:
    return ("pra " if fem(name) else "pro ") + name


def ao(name: str) -> str:
    return ("à " if fem(name) else "ao ") + name


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]+", " ", s).strip()


def year_words(y: int) -> str:
    """Le o ano por extenso para a voz nao tropecar (ex.: 1895 -> 'mil oitocentos e noventa e cinco')."""
    units = ["", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove"]
    teens = ["dez", "onze", "doze", "treze", "catorze", "quinze", "dezesseis", "dezessete", "dezoito", "dezenove"]
    tens = ["", "", "vinte", "trinta", "quarenta", "cinquenta", "sessenta", "setenta", "oitenta", "noventa"]
    hundreds = ["", "cento", "duzentos", "trezentos", "quatrocentos", "quinhentos", "seiscentos", "setecentos",
                "oitocentos", "novecentos"]

    def below100(n: int) -> str:
        if n < 10:
            return units[n]
        if n < 20:
            return teens[n - 10]
        return tens[n // 10] + (" e " + units[n % 10] if n % 10 else "")

    th, rest = divmod(y, 1000)
    parts = ["mil" if th == 1 else units[th] + " mil"]
    if rest:
        h, r = divmod(rest, 100)
        if h and r:
            parts.append(hundreds[h] + " e " + below100(r))
        elif h:
            parts.append("cem" if h == 1 else hundreds[h])
        else:
            parts.append(below100(r))
        return parts[0] + (" e " if (not h or not r) else " ") + parts[1]
    return parts[0]
