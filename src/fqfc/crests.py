"""Escudos dos clubes (TheSportsDB, API gratuita) ligados ao QID do Wikidata, com conferencia de pais e esporte."""

from __future__ import annotations

import json
import re
import time
import unicodedata
from pathlib import Path

import httpx

from fqfc.wiki import UA

API = "https://www.thesportsdb.com/api/v1/json/123/searchteams.php"
DATA = Path(__file__).resolve().parents[2] / "data" / "crests.json"
_last = [0.0]


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(fc|cf|ac|sc|ec|cr|se|afc|ssc|as|club|clube|de|futebol|football|calcio|regatas|esporte|sport|"
               r"associazione|sociedade|esportiva|the|f\.c\.)\b", " ", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _search(name: str) -> list[dict]:
    wait = 2.2 - (time.time() - _last[0])  # chave gratuita: ~30 pedidos/minuto
    if wait > 0:
        time.sleep(wait)
    for attempt in range(5):
        try:
            r = httpx.get(API, params={"t": name}, headers=UA, timeout=30)
            _last[0] = time.time()
            if r.status_code == 200 and r.content.strip():
                return r.json().get("teams") or []
        except (httpx.TimeoutException, httpx.NetworkError, ValueError):
            pass
        time.sleep(10 * (attempt + 1))
    # falha de rede/limite: nao guarda "sem escudo" (senao o clube ficaria sem escudo para sempre)
    raise RuntimeError(f"TheSportsDB indisponivel para {name!r}")


UK = {"england", "scotland", "wales", "northern ireland"}


def _same_country(wikidata_en: str, sportsdb: str) -> bool:
    """Wikidata diz 'United Kingdom' para clubes ingleses; o TheSportsDB diz 'England'."""
    a, b = _norm(wikidata_en), _norm(sportsdb)
    return a == b or (a == "united kingdom" and b in UK)


class Crests:
    """Mapa QID -> {badge, formed, team}. Salvo em data/crests.json (vai junto no repositorio)."""

    def __init__(self, path: Path = DATA) -> None:
        self.path = path
        self.map: dict[str, dict | None] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.map, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")

    def lookup(self, qid: str, names: list[str], country_en: str | None, national: bool = False) -> dict | None:
        if qid in self.map:
            return self.map[qid]
        found = None
        from fqfc.data import nice  # nome como o torcedor fala: 'Club Atletico River Plate' -> 'River Plate'

        names = list(dict.fromkeys([n for n in names if n] + [nice(n) for n in names if n]))
        wanted = {_norm(n) for n in names if n}
        for name in dict.fromkeys(n for n in names if n):
            for t in _search(name):
                if t.get("strSport") != "Soccer" or t.get("strGender") not in (None, "", "Male"):
                    continue
                if not t.get("strBadge"):
                    continue
                if country_en and t.get("strCountry") and not _same_country(country_en, t["strCountry"]):
                    continue
                cand = {_norm(t.get("strTeam", ""))} | {_norm(x) for x in (t.get("strTeamAlternate") or "").split(",")}
                if not (cand & wanted):
                    continue
                if national != ("national" in (t.get("strLeague") or "").lower() or
                                "world cup" in (t.get("strLeague") or "").lower() or
                                "international" in (t.get("strLeague") or "").lower()):
                    continue
                found = {"badge": t["strBadge"], "formed": int(t["intFormedYear"]) if (t.get("intFormedYear") or
                         "").isdigit() else None, "team": t.get("strTeam"), "stadium": t.get("strStadium")}
                break
            if found:
                break
        self.map[qid] = found
        return found
