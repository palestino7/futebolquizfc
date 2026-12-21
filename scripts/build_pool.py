"""Monta/atualiza data/players.json: jogadores conhecidos pelo publico brasileiro, com ficha checada.

Candidatos = quem jogou nos grandes do Brasil, na Selecao e nos gigantes da Europa (busca do Wikidata),
ordenados por fama (numero de Wikipedias). Roda devagar de proposito (respeita os limites das APIs gratuitas)
e salva a cada jogador, entao pode ser interrompido e retomado.

uso: uv run python scripts/build_pool.py [quantidade_maxima]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fqfc import wiki
from fqfc.crests import Crests
from fqfc.players import build_player

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "players.json"
CATEGORIES = [  # categorias da Wikipedia em ingles (listas oficiais de quem jogou em cada clube/selecao)
    "Brazil international footballers", "CR Flamengo footballers", "São Paulo FC players",
    "Grêmio Foot-Ball Porto Alegrense players", "Clube Atlético Mineiro players", "Fluminense FC players",
    "Sport Club Corinthians Paulista players", "Sociedade Esportiva Palmeiras players", "Santos FC players",
    "Sport Club Internacional players", "Cruzeiro Esporte Clube players", "Botafogo de Futebol e Regatas players",
    "CR Vasco da Gama players", "Real Madrid CF players", "FC Barcelona players", "AC Milan players",
    "Inter Milan players", "Juventus FC players", "Paris Saint-Germain F.C. players", "Chelsea F.C. players",
    "Manchester United F.C. players", "Liverpool F.C. players", "Manchester City F.C. players",
    "FC Bayern Munich footballers", "Argentina international footballers", "Portugal international footballers",
    "France international footballers", "Arsenal F.C. players", "Atlético Madrid footballers",
]


def category_titles(cat: str) -> list[str]:
    out, cont = [], {}
    while True:
        r = wiki.get_json(wiki.ENWIKI, action="query", list="categorymembers", cmtitle="Category:" + cat,
                          cmnamespace=0, cmlimit=500, **cont)
        out += [m["title"] for m in r.get("query", {}).get("categorymembers", [])]
        if "continue" not in r:
            return out
        cont = {"cmcontinue": r["continue"]["cmcontinue"]}


def main(limit: int) -> None:
    pool = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"players": {}, "rejected": []}
    cands: dict[str, int] = {}
    for cat in CATEGORIES:
        try:
            titles = category_titles(cat)
        except RuntimeError as exc:
            print(f"{cat}: pulei ({exc})", flush=True)
            continue
        print(f"{cat}: {len(titles)}", flush=True)
        for t, q in wiki.link_qids(titles).items():
            cands[q] = cands.get(q, 0) + 1
    ents = wiki.entities(list(cands), props="sitelinks")
    ranked = sorted(cands, key=lambda q: -len(ents.get(q, {}).get("sitelinks", {})))
    ranked = [q for q in ranked if len(ents.get(q, {}).get("sitelinks", {})) >= 20
              and "enwiki" in ents.get(q, {}).get("sitelinks", {})]
    print(f"{len(cands)} candidatos, {len(ranked)} com fama suficiente", flush=True)
    crests = Crests()
    done = set(pool["players"]) | set(pool["rejected"])
    for n, q in enumerate(ranked[:limit]):
        if q in done:
            continue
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
        print(f"[{n + 1}/{min(limit, len(ranked))}] {q} {p['name'] if p else '-'}", flush=True)
    print("pronto:", len(pool["players"]), "jogadores", flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 400)
