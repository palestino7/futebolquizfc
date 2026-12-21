"""Dados reais e checados: Wikipedia (ficha do jogador = carreira), Wikidata (fotos, altura, nascimento) e
Wikimedia Commons (fotos com licenca livre + credito do autor).

Regra de ouro: nenhum fato vem de uma fonte so. A carreira sai da ficha da Wikipedia em ingles (bem revisada) e os
clubes sao ligados ao Wikidata pelo proprio link da ficha. Dado que nao bate entre as fontes nao entra no video.
"""

from __future__ import annotations

import hashlib
import html
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

UA = {"User-Agent": "FutebolQuizFC-bot/0.1 (quiz de futebol; respeita robots e limites)"}
WD = "https://www.wikidata.org/w/api.php"
ENWIKI = "https://en.wikipedia.org/w/api.php"
COMMONS = "https://commons.wikimedia.org/w/api.php"
FREE_LICENSES = ("cc0", "cc by", "cc-by", "public domain", "pd", "attribution")

_client = httpx.Client(headers=UA, timeout=60, follow_redirects=True)
_last_call = [0.0]
_gap = [0.5]  # intervalo entre pedidos; aumenta sozinho se a Wikimedia pedir calma (429)


def get_json(url: str, **params: Any) -> dict:
    params.setdefault("format", "json")
    status = None
    for attempt in range(12):
        wait = _gap[0] - (time.time() - _last_call[0])  # educado com as APIs da Wikimedia
        if wait > 0:
            time.sleep(wait)
        try:
            r = _client.get(url, params=params)
            _last_call[0] = time.time()
            status = r.status_code
            if r.status_code == 200:
                return r.json()
            if r.status_code not in (429, 500, 502, 503, 504):
                r.raise_for_status()
            if r.status_code == 429:
                _gap[0] = min(4.0, _gap[0] * 2)
                time.sleep(min(120.0, float(r.headers.get("retry-after", "10") or 10)))
        except (httpx.TimeoutException, httpx.NetworkError):
            pass
        time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"falhou ({status}): {url} {params}")


# ------------------------------------------------------------------ Wikidata
_ENT: dict[str, tuple[frozenset, dict]] = {}   # memoria: o mesmo dado nunca e pedido duas vezes
_WT: dict[str, str] = {}
_LQ: dict[str, str | None] = {}
_PI: dict[tuple[str, int], Any] = {}


def entities(ids: list[str], props: str = "claims|labels|sitelinks") -> dict[str, dict]:
    want = frozenset(props.split("|"))
    out: dict[str, dict] = {}
    ids = [i for i in dict.fromkeys(ids) if i]
    todo = []
    for i in ids:
        got = _ENT.get(i)
        if got and want <= got[0]:
            out[i] = got[1]
        else:
            todo.append(i)
    for k in range(0, len(todo), 50):
        r = get_json(WD, action="wbgetentities", ids="|".join(todo[k:k + 50]), props=props, languages="pt|en")
        for q, e in r.get("entities", {}).items():
            _ENT[q] = (want, e)
            out[q] = e
    return out


def prefetch_wikitext(titles: list[str]) -> None:
    """Baixa o texto de ate 50 artigos por pedido (em vez de um por um)."""
    titles = [t for t in dict.fromkeys(titles) if t and t not in _WT]
    for k in range(0, len(titles), 50):
        chunk = titles[k:k + 50]
        r = get_json(ENWIKI, action="query", prop="revisions", rvprop="content", rvslots="main",
                     titles="|".join(chunk), redirects=1)
        q = r.get("query", {})
        norm = {n["from"]: n["to"] for n in q.get("normalized", [])}
        redir = {n["from"]: n["to"] for n in q.get("redirects", [])}
        text = {pg.get("title"): pg.get("revisions", [{}])[0].get("slots", {}).get("main", {}).get("*", "")
                for pg in q.get("pages", {}).values()}
        for t in chunk:
            final = redir.get(norm.get(t, t), norm.get(t, t))
            if final in text:
                _WT[t] = text[final]


def prefetch_photos(files: list[str], width: int = 1080) -> None:
    files = [f for f in dict.fromkeys(files) if f and (f, width) not in _PI]
    for k in range(0, len(files), 50):
        chunk = files[k:k + 50]
        r = get_json(COMMONS, action="query", titles="|".join("File:" + f for f in chunk), prop="imageinfo",
                     iiprop="extmetadata|size|url", iiurlwidth=width)
        q = r.get("query", {})
        norm = {n["from"]: n["to"] for n in q.get("normalized", [])}
        pages = {pg.get("title"): pg for pg in q.get("pages", {}).values()}
        for f in chunk:
            pg = pages.get(norm.get("File:" + f, "File:" + f), {})
            _PI[(f, width)] = _photo_from_page(f, pg)


def label(e: dict) -> str:
    L = e.get("labels", {})
    return (L.get("pt") or L.get("en") or {}).get("value", "")


def claim_ids(e: dict, prop: str) -> list[str]:
    out = []
    for c in e.get("claims", {}).get(prop, []):
        if c.get("rank") == "deprecated":
            continue
        v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if isinstance(v, dict) and "id" in v:
            out.append(v["id"])
    return out


def claim_value(e: dict, prop: str) -> Any:
    best = None
    for c in e.get("claims", {}).get(prop, []):
        if c.get("rank") == "deprecated":
            continue
        v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if v is None:
            continue
        if c.get("rank") == "preferred":
            return v
        best = best if best is not None else v
    return best


def claim_year(e: dict, prop: str) -> int | None:
    v = claim_value(e, prop)
    if isinstance(v, dict) and "time" in v:
        m = re.match(r"[+-](\d{4})", v["time"])
        return int(m.group(1)) if m else None
    return None


def claim_amount(e: dict, prop: str) -> float | None:
    v = claim_value(e, prop)
    if isinstance(v, dict) and "amount" in v:
        return float(v["amount"])
    return None


def search_items(query: str, limit: int = 500) -> list[str]:
    for attempt in range(5):
        r = get_json(WD, action="query", list="search", srsearch=query, srlimit=limit)
        if "query" in r:
            return [x["title"] for x in r["query"]["search"]]
        print("busca recusada, esperando:", str(r.get("error", r))[:120], flush=True)
        time.sleep(15 * (attempt + 1))
    return []


# ------------------------------------------------------------------ Wikipedia (ficha)
def enwiki_title(e: dict) -> str | None:
    return e.get("sitelinks", {}).get("enwiki", {}).get("title")


def wikitext(title: str) -> str:
    if title in _WT:
        return _WT[title]
    r = get_json(ENWIKI, action="query", prop="revisions", rvprop="content", rvslots="main", titles=title,
                 redirects=1)
    page = next(iter(r["query"]["pages"].values()))
    return page.get("revisions", [{}])[0].get("slots", {}).get("main", {}).get("*", "")


def infobox(text: str) -> dict[str, str]:
    m = re.search(r"\{\{\s*Infobox (?:football|soccer) biography", text, re.IGNORECASE)
    if not m:
        return {}
    i, depth = m.start(), 0
    j = i
    while j < len(text):
        if text.startswith("{{", j):
            depth += 1
            j += 2
            continue
        if text.startswith("}}", j):
            depth -= 1
            j += 2
            if depth == 0:
                break
            continue
        j += 1
    body = text[m.end():j - 2]
    params: dict[str, str] = {}
    depth, cur, buf = 0, None, ""
    k = 0
    parts, start = [], 0
    while k < len(body):  # divide por '|' de nivel zero
        if body.startswith("{{", k) or body.startswith("[[", k):
            depth += 1
            k += 2
            continue
        if body.startswith("}}", k) or body.startswith("]]", k):
            depth -= 1
            k += 2
            continue
        if body[k] == "|" and depth == 0:
            parts.append(body[start:k])
            start = k + 1
        k += 1
    parts.append(body[start:])
    for p in parts:
        if "=" in p:
            cur, _, buf = p.partition("=")
            params[cur.strip()] = buf.strip()
    return params


_LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]*))?\]\]")


def _years(s: str) -> tuple[int | None, int | None]:
    s = re.sub(r"<[^>]+>|\{\{[^}]*\}\}", "", s)
    ys = [int(y) for y in re.findall(r"(1[89]\d\d|20\d\d)", s)]
    if not ys:
        return None, None
    start = ys[0]
    end = ys[1] if len(ys) > 1 else (None if re.search(r"[–-]\s*$", s.strip()) else start)
    return start, end


@dataclass
class Spell:
    club_title: str
    club_name: str
    start: int | None
    end: int | None  # None = ate hoje
    loan: bool
    club_qid: str | None = None
    caps: int | None = None   # jogos (na ficha: so liga nacional, para clubes)
    goals: int | None = None


@dataclass
class Career:
    clubs: list[Spell] = field(default_factory=list)
    national: list[Spell] = field(default_factory=list)
    height_m: float | None = None


def _int(raw: str) -> int | None:
    raw = re.sub(r"<ref[^>]*>.*?</ref>|<ref[^>]*/>|<!--.*?-->", "", raw or "", flags=re.S)
    m = re.match(r"\s*\(?\s*(\d{1,4})\s*\)?\s*$", raw.replace("{{0}}", ""))
    return int(m.group(1)) if m else None


def qualified_claims(e: dict, prop: str) -> list[dict]:
    """Declaracoes com qualificadores: [{id, start, end, matches, goals, year}]."""
    out = []
    for c in e.get("claims", {}).get(prop, []):
        v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if not isinstance(v, dict) or "id" not in v:
            continue
        q = c.get("qualifiers", {})

        def qv(p: str):
            for s in q.get(p, []):
                dv = s.get("datavalue", {}).get("value")
                if isinstance(dv, dict) and "amount" in dv:
                    return int(float(dv["amount"]))
                if isinstance(dv, dict) and "time" in dv:
                    return int(dv["time"][1:5])
            return None

        out.append({"id": v["id"], "start": qv("P580"), "end": qv("P582"), "matches": qv("P1350"),
                    "goals": qv("P1351"), "year": qv("P585")})
    return out


def career_from_infobox(box: dict[str, str]) -> Career:
    car = Career()
    for prefix, target in (("", car.clubs), ("national", car.national), ("national_", car.national)):
        for n in range(1, 41):  # a ficha pode pular numeros (ex.: 1, 2, 4)
            if f"{prefix}years{n}" not in box and f"{prefix}{'team' if prefix else 'clubs'}{n}" not in box:
                continue
            key = f"{prefix}team{n}" if prefix else f"clubs{n}"
            club_raw = box.get(key, "")
            m = _LINK.search(club_raw)
            if m and not (prefix and re.search(r"under-|\bU-?\d\d|olympic|B team|amateur", m.group(1), re.I)):
                start, end = _years(box.get(f"{prefix}years{n}", ""))
                name = (m.group(2) or m.group(1)).strip()
                caps = _int(box.get(f"{prefix}caps{n}", ""))
                goals = _int(box.get(f"{prefix}goals{n}", ""))
                target.append(Spell(m.group(1).strip(), name, start, end, "loan" in club_raw.lower() or "→" in club_raw,
                                    caps=caps, goals=goals))
    h = re.search(r"(\d\.\d\d)\s*m", box.get("height", "")) or re.search(r"\|m=(\d\.\d+)", box.get("height", ""))
    if not h:
        h2 = re.search(r"height\|m=(\d\.\d+)", box.get("height", ""))
        h = h2
    if h:
        car.height_m = float(h.group(1))
    return car


def link_qids(titles: list[str]) -> dict[str, str]:
    """Titulo de artigo da Wikipedia (en) -> QID do Wikidata (segue redirecionamentos)."""
    out: dict[str, str] = {t: _LQ[t] for t in titles if t and _LQ.get(t)}
    titles = list(dict.fromkeys(t for t in titles if t and t not in _LQ))
    for k in range(0, len(titles), 50):
        chunk = titles[k:k + 50]
        r = get_json(ENWIKI, action="query", prop="pageprops", ppprop="wikibase_item", titles="|".join(chunk),
                     redirects=1)
        q = r.get("query", {})
        norm = {n["from"]: n["to"] for n in q.get("normalized", [])}
        redir = {n["from"]: n["to"] for n in q.get("redirects", [])}
        by_title = {p.get("title"): p.get("pageprops", {}).get("wikibase_item") for p in q.get("pages", {}).values()}
        for t in chunk:
            final = redir.get(norm.get(t, t), norm.get(t, t))
            _LQ[t] = by_title.get(final)
            if by_title.get(final):
                out[t] = by_title[final]
    return out


# ------------------------------------------------------------------ Commons (fotos com licenca livre)
@dataclass
class Photo:
    file: str
    url: str
    width: int
    height: int
    license: str
    artist: str

    @property
    def credit(self) -> str:
        return f"{self.artist} / Wikimedia Commons ({self.license})" if self.artist else \
            f"Wikimedia Commons ({self.license})"


def _clean(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", html.unescape(s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:80]


def photo_info(file: str, width: int = 1080) -> Photo | None:
    if (file, width) in _PI:
        return _PI[(file, width)]
    r = get_json(COMMONS, action="query", titles="File:" + file, prop="imageinfo", iiprop="extmetadata|size|url",
                 iiurlwidth=width)
    page = next(iter(r["query"]["pages"].values()))
    _PI[(file, width)] = _photo_from_page(file, page)
    return _PI[(file, width)]


def _photo_from_page(file: str, page: dict) -> Photo | None:
    if "imageinfo" not in page:
        return None
    ii = page["imageinfo"][0]
    md = ii.get("extmetadata", {})
    lic = _clean(md.get("LicenseShortName", {}).get("value", ""))
    if not any(lic.lower().startswith(f) for f in FREE_LICENSES):
        return None
    return Photo(file, ii.get("thumburl") or ii["url"], ii["width"], ii["height"], lic,
                 _clean(md.get("Artist", {}).get("value", "")))


def download(url: str, cache: Path) -> Path:
    cache.mkdir(parents=True, exist_ok=True)
    ext = Path(url.split("?")[0]).suffix.lower() or ".img"
    path = cache / (hashlib.md5(url.encode()).hexdigest()[:16] + ext)
    if not path.exists():
        for attempt in range(5):
            r = _client.get(url)
            if r.status_code == 200:
                path.write_bytes(r.content)
                break
            time.sleep(3 * (attempt + 1))
        else:
            raise RuntimeError(f"download falhou: {url}")
    return path
