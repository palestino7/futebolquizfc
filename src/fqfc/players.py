"""Ficha checada de jogador: so entra o que bate entre Wikipedia (ficha) e Wikidata.

- Clubes: aparecem na ficha da Wikipedia E no Wikidata (mesmo QID). Anos vem da ficha.
- Selecao principal: idem (times de base e olimpicos ficam de fora).
- Altura: ficha e Wikidata com diferenca de no maximo 1 cm.
- Foto: Wikimedia Commons com licenca livre (credito do autor vai na legenda).
"""

from __future__ import annotations

import re

from fqfc import wiki
from fqfc.crests import Crests

NATIONAL_TEAM = "Q6979593"


def _country_en(entities: dict, qid: str) -> str | None:
    e = entities.get(qid)
    if not e:
        return None
    c = wiki.claim_ids(e, "P17")
    if not c:
        return None
    ce = entities.get(c[0])
    return (ce or {}).get("labels", {}).get("en", {}).get("value")


def _short_name(e: dict, fallback: str) -> str:
    for c in e.get("claims", {}).get("P1813", []):
        v = c.get("mainsnak", {}).get("datavalue", {}).get("value", {})
        if v.get("language") in ("pt", "pt-br") and len(v.get("text", "")) > 3:
            return v["text"]
    return fallback


# nomes de clube como o brasileiro fala (a ficha em ingles diz "AC Milan", "Inter Milan"...)
NAME_FIX = {
    "AC Milan": "Milan", "Inter Milan": "Inter de Milão", "Bayern Munich": "Bayern de Munique",
    "Atlético Madrid": "Atlético de Madrid", "Barcelona": "Barcelona", "Paris Saint-Germain": "PSG",
    "Manchester United": "Manchester United", "Juventus": "Juventus", "Roma": "Roma", "Lazio": "Lazio",
    "Shakhtar Donetsk": "Shakhtar Donetsk", "Zenit Saint Petersburg": "Zenit", "Al-Hilal": "Al-Hilal",
    "Atlético Mineiro": "Atlético-MG", "América Mineiro": "América-MG", "Athletico Paranaense": "Athletico-PR",
    "Atlético Paranaense": "Athletico-PR", "Vasco da Gama": "Vasco", "Sporting CP": "Sporting",
    "Brazil": "Seleção Brasileira", "Argentina": "Seleção Argentina", "Portugal": "Seleção Portuguesa",
}


POSITIONS = [  # ficha em ingles -> como se fala no Brasil (ordem importa: mais especifico primeiro)
    ("goalkeeper", "goleiro"), ("centre-back", "zagueiro"), ("center-back", "zagueiro"), ("sweeper", "zagueiro"),
    ("left-back", "lateral-esquerdo"), ("right-back", "lateral-direito"), ("wing-back", "lateral"),
    ("full-back", "lateral"), ("defensive midfielder", "volante"), ("attacking midfielder", "meia"),
    ("winger", "ponta"), ("centre-forward", "centroavante"), ("striker", "atacante"), ("forward", "atacante"),
    ("midfielder", "meio-campista"), ("defender", "zagueiro"),
]


def _position(raw: str) -> str | None:
    m = wiki._LINK.search(raw)
    txt = ((m.group(2) or m.group(1)) if m else raw).lower()
    for en, pt in POSITIONS:
        if en in txt:
            return pt
    return None


def build_player(qid: str, crests: Crests, require_crests: bool = False) -> dict | None:
    ents = wiki.entities([qid], props="claims|labels|sitelinks|aliases")
    e = ents.get(qid)
    if not e or "Q937857" not in wiki.claim_ids(e, "P106"):
        return None
    title = wiki.enwiki_title(e)
    if not title:
        return None
    box = wiki.infobox(wiki.wikitext(title))
    if not box:
        return None
    car = wiki.career_from_infobox(box)
    spells = car.clubs + car.national
    title_qid = wiki.link_qids([s.club_title for s in spells])
    wd_clubs = set(wiki.claim_ids(e, "P54"))
    p54 = wiki.qualified_claims(e, "P54")
    # entidades dos clubes (pais, nome curto, tipo)
    club_ids = [title_qid[s.club_title] for s in spells if s.club_title in title_qid]
    extra = wiki.entities(club_ids, props="claims|labels")
    countries = {c for q in club_ids for c in wiki.claim_ids(extra.get(q, {}), "P17")}
    extra.update(wiki.entities(list(countries), props="labels"))

    def spell_dict(s: wiki.Spell, national: bool) -> dict | None:
        cq = title_qid.get(s.club_title)
        if not cq or cq not in wd_clubs:  # nao bate com o Wikidata: fora
            return None
        ce = extra.get(cq, {})
        name = NAME_FIX.get(s.club_name, _short_name(ce, s.club_name))
        crest = crests.lookup(cq, [s.club_name, s.club_title.split(" (")[0], wiki.label(ce)],
                              _country_en(extra, cq), national=national)
        # jogos/gols: so guarda quando a ficha da Wikipedia e o Wikidata dao o MESMO numero
        wd = [c for c in p54 if c["id"] == cq and (national or c["start"] == s.start)]
        caps = goals = None
        if len(wd) == 1:
            if s.caps is not None and wd[0]["matches"] == s.caps:
                caps = s.caps
            if s.goals is not None and wd[0]["goals"] == s.goals:
                goals = s.goals
        return {"qid": cq, "name": name, "start": s.start, "end": s.end, "loan": s.loan,
                "crest": crest["badge"] if crest else None, "caps": caps, "goals": goals}

    clubs = [d for s in car.clubs if (d := spell_dict(s, False))]
    national = [d for s in car.national if (d := spell_dict(s, True))]
    if len(clubs) < 2:
        return None
    if require_crests and any(c["crest"] is None for c in clubs):
        return None
    # altura conferida
    wd_h = wiki.claim_amount(e, "P2048")
    if wd_h and wd_h > 3:
        wd_h /= 100
    height = None
    if car.height_m and wd_h and abs(car.height_m - wd_h) <= 0.011:
        height = round(car.height_m * 100)
    # foto
    photo = None
    img = wiki.claim_value(e, "P18")
    if isinstance(img, str):
        ph = wiki.photo_info(img)
        if ph and min(ph.width, ph.height) >= 300:
            photo = {"file": ph.file, "url": ph.url, "w": ph.width, "h": ph.height, "credit": ph.credit}
    # nascimento (ano e pais), posicao
    birth_year = wiki.claim_year(e, "P569")
    box_year = re.search(r"\b(19\d\d|20\d\d)\b", box.get("birth_date", ""))
    if birth_year and box_year and int(box_year.group(1)) != birth_year:
        birth_year = None
    place = wiki.claim_ids(e, "P19")
    meta_ids = place[:1]
    meta = wiki.entities(meta_ids, props="claims|labels") if meta_ids else {}
    birth_country = None
    if place and place[0] in meta:
        bc = wiki.claim_ids(meta[place[0]], "P17")
        if bc:
            ce = wiki.entities(bc[:1], props="claims|labels")[bc[0]]
            flag = wiki.claim_value(ce, "P41")
            birth_country = {"qid": bc[0], "name": wiki.label(ce), "flag": flag if isinstance(flag, str) else None}
    position = _position(box.get("position", ""))
    aliases = {wiki.label(e), title.split(" (")[0]}
    for lang in ("pt", "en"):
        aliases.update(a["value"] for a in e.get("aliases", {}).get(lang, []))
        if lang in e.get("labels", {}):
            aliases.add(e["labels"][lang]["value"])
    awards = [{"qid": c["id"], "year": c["year"]} for c in wiki.qualified_claims(e, "P166") if c["year"]]
    return {
        "qid": qid, "name": wiki.label(e), "fame": len(e.get("sitelinks", {})), "enwiki": title,
        "awards": awards, "p54": sorted(wd_clubs),
        "birth_year": birth_year, "birth_country": birth_country, "position": position, "height_cm": height,
        "photo": photo, "clubs": clubs, "national": national[-1] if national else None,
        "aliases": sorted(a for a in aliases if a and len(a) >= 3),
    }
