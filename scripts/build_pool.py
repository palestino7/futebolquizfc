"""Monta/atualiza data/players.json: jogadores conhecidos pelo publico brasileiro, com ficha checada.

Candidatos = quem jogou nos grandes do Brasil, nas selecoes fortes e nos gigantes da Europa (uma consulta so ao
Wikidata), ordenados por fama (numero de Wikipedias). Os dados sao pedidos em lotes de 50 jogadores, para fazer
poucas consultas (a Wikimedia limita o ritmo). Salva a cada jogador: pode ser interrompido e retomado.

uso: uv run python scripts/build_pool.py [quantidade_maxima]
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import httpx

from fqfc import wiki
from fqfc.crests import Crests
from fqfc.players import build_player

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "players.json"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_places import CLUB_TITLES  # noqa: E402

NATIONAL_TITLES = [f"{c} national football team" for c in (
    "Brazil", "Argentina", "Portugal", "France", "Spain", "Germany", "Italy", "England", "Netherlands", "Uruguay",
    "Belgium", "Croatia", "Colombia")]
WDQS = "https://query.wikidata.org/sparql"
MIN_SITELINKS = 25


def candidates() -> list[str]:
    """Jogadores (P106 = futebolista) que passaram por algum desses clubes/selecoes, do mais famoso ao menos."""
    clubs = sorted(set(wiki.link_qids(CLUB_TITLES + NATIONAL_TITLES).values()))
    print(f"{len(clubs)} clubes e selecoes de referencia", flush=True)
    found: dict[str, int] = {}
    for k in range(0, len(clubs), 12):  # consultas menores, para nao estourar o tempo do servidor
        values = " ".join("wd:" + c for c in clubs[k:k + 12])
        query = f"""SELECT DISTINCT ?p ?sl WHERE {{
          VALUES ?club {{ {values} }}
          ?p wdt:P54 ?club ; wikibase:sitelinks ?sl .
          FILTER(?sl >= {MIN_SITELINKS})
          ?p wdt:P106 wd:Q937857 .
        }}"""
        for attempt in range(5):
            r = httpx.get(WDQS, params={"query": query, "format": "json"}, headers=wiki.UA, timeout=90)
            if r.status_code == 200:
                for b in r.json()["results"]["bindings"]:
                    q = b["p"]["value"].rsplit("/", 1)[-1]
                    found[q] = int(b["sl"]["value"])
                break
            print(f"  consulta recusada ({r.status_code}), esperando...", flush=True)
            time.sleep(float(r.headers.get("retry-after", 20 * (attempt + 1)) or 20))
        time.sleep(2)
    return sorted(found, key=lambda q: -found[q])


def prefetch(qids: list[str]) -> None:
    """Puxa em lote tudo o que build_player vai precisar para estes jogadores."""
    ents = wiki.entities(qids, props="claims|labels|sitelinks|aliases")
    titles = {q: wiki.enwiki_title(e) for q, e in ents.items()}
    wiki.prefetch_wikitext([t for t in titles.values() if t])
    club_titles = []
    for t in titles.values():
        if t:
            car = wiki.career_from_infobox(wiki.infobox(wiki.wikitext(t)))
            club_titles += [s.club_title for s in car.clubs + car.national]
    club_qids = list(wiki.link_qids(club_titles).values())
    extra = wiki.entities(club_qids, props="claims|labels")
    wiki.entities([c for e in extra.values() for c in wiki.claim_ids(e, "P17")], props="labels")
    places = [p for e in ents.values() for p in wiki.claim_ids(e, "P19")[:1]]
    pl = wiki.entities(places, props="claims|labels")
    wiki.entities([c for e in pl.values() for c in wiki.claim_ids(e, "P17")[:1]], props="claims|labels")
    wiki.prefetch_photos([f for e in ents.values() if isinstance(f := wiki.claim_value(e, "P18"), str)])


def main(limit: int) -> None:
    pool = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"players": {}, "rejected": []}
    ranked = candidates()
    print(f"{len(ranked)} candidatos com fama suficiente", flush=True)
    crests = Crests()
    done = set(pool["players"]) | set(pool["rejected"])
    todo = [q for q in ranked[:limit] if q not in done]
    for k in range(0, len(todo), 50):
        chunk = todo[k:k + 50]
        try:
            prefetch(chunk)
        except Exception as exc:  # noqa: BLE001 - sem o lote, cada jogador busca o seu (mais lento, mas anda)
            print("lote falhou:", exc, flush=True)
        for q in chunk:
            try:
                p = build_player(q, crests)
            except Exception as exc:  # noqa: BLE001 - um jogador ruim nao derruba o lote
                print("erro", q, exc, flush=True)
                continue
            if p:
                pool["players"][q] = p
            else:
                pool["rejected"].append(q)
            OUT.write_text(json.dumps(pool, ensure_ascii=False, indent=1), encoding="utf-8")
            crests.save()
            print(f"[{len(pool['players'])} ok / {len(pool['rejected'])} fora] {q} {p['name'] if p else '-'}",
                  flush=True)
    print("pronto:", len(pool["players"]), "jogadores", flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 400)
