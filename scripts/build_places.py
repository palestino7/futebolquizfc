"""Monta data/stadiums.json e data/clubs.json (fatos conferidos em duas fontes) e confere as fotos das Copas."""
import json
import sys
from pathlib import Path

from fqfc import places, wiki
from fqfc.crests import Crests
from fqfc.pick import title_photo_info as title_photo
from fqfc.players import NAME_FIX, _country_en, _short_name

ROOT = Path(__file__).resolve().parents[1]
CLUB_TITLES = [
    "CR Flamengo", "São Paulo FC", "Grêmio Foot-Ball Porto Alegrense", "Clube Atlético Mineiro", "Fluminense FC",
    "Sport Club Corinthians Paulista", "Sociedade Esportiva Palmeiras", "Santos FC", "Sport Club Internacional",
    "Cruzeiro Esporte Clube", "Botafogo de Futebol e Regatas", "CR Vasco da Gama", "Esporte Clube Bahia",
    "Club Athletico Paranaense", "Fortaleza Esporte Clube", "Sport Club do Recife", "Esporte Clube Vitória",
    "Coritiba Foot Ball Club", "Goiás Esporte Clube", "Ceará Sporting Club", "Red Bull Bragantino",
    "Real Madrid CF", "FC Barcelona", "AC Milan", "Paris Saint-Germain F.C.", "Juventus FC", "Inter Milan", "AS Roma",
    "SS Lazio", "SSC Napoli", "Manchester United F.C.", "Liverpool F.C.", "Chelsea F.C.", "Arsenal F.C.",
    "Manchester City F.C.", "Tottenham Hotspur F.C.", "FC Bayern Munich", "Borussia Dortmund", "Atlético Madrid",
    "Sevilla FC", "Valencia CF", "Olympique de Marseille", "Olympique Lyonnais", "S.L. Benfica", "FC Porto",
    "Sporting CP", "AFC Ajax", "PSV Eindhoven", "Boca Juniors", "Club Atlético River Plate", "Club Nacional de Football",
    "Peñarol", "Celtic F.C.", "Galatasaray S.K.", "Fenerbahçe S.K.", "Al Hilal SFC", "Al Nassr FC", "Inter Miami CF",
    "Bayer 04 Leverkusen", "AS Monaco FC", "Athletic Bilbao", "Villarreal CF", "ACF Fiorentina", "Atalanta BC",
    "Newcastle United F.C.", "Aston Villa F.C.", "Club América", "Santos Laguna", "Independiente", "Racing Club",
]


def save(name: str, key: str, data: dict) -> None:
    (ROOT / "data" / name).write_text(json.dumps({key: data}, ensure_ascii=False, indent=1), encoding="utf-8")


def main(what: str) -> None:
    if what in ("all", "estadios"):
        out = {}
        for title in places.STADIUMS:
            try:
                st = places.build_stadium(title)
            except Exception as exc:  # noqa: BLE001
                print("ERRO", title, exc, flush=True)
                continue
            ok = st and (st["capacity"] or st["opened"])
            print("ok " if ok else "-- ", title, st and {k: st[k] for k in ("name", "capacity", "opened", "country")},
                  flush=True)
            if ok:
                out[st["qid"]] = st
        save("stadiums.json", "stadiums", out)
        print(f"{len(out)} estadios", flush=True)
    if what in ("all", "clubes"):
        cr = Crests()
        qmap = wiki.link_qids(CLUB_TITLES)
        ents = wiki.entities(list(qmap.values()), props="claims|labels")
        ents.update(wiki.entities([c for e in ents.values() for c in wiki.claim_ids(e, "P17")], props="labels"))
        out = {}
        for title, q in qmap.items():
            e = ents[q]
            crest = cr.lookup(q, [title.split(" (")[0], wiki.label(e), e.get("labels", {}).get("en", {}).get("value", "")],
                              _country_en(ents, q))
            c = places.build_club(q, crest) if crest else None
            if c:
                c["short"] = NAME_FIX.get(title, _short_name(e, c["name"]))
                out[q] = c
            print("ok " if c else "-- ", title, c and (c["short"], c["founded"], c["city"], c["stadium"]),
                  "" if crest else "(sem escudo)", flush=True)
            cr.save()
        save("clubs.json", "clubs", out)
        print(f"{len(out)} clubes", flush=True)
    if what in ("all", "copas"):
        for c in places.WORLD_CUPS:
            f = title_photo(c["final"])
            s = title_photo(c["scorer_title"]) if c.get("scorer_title") else None
            print(c["year"], "final:", "ok" if f else "SEM FOTO", "| artilheiro:",
                  "ok" if s else ("SEM FOTO" if c.get("scorer_title") else "(empate)"), flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "all")
