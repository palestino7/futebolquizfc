"""Fichas checadas de estadios e clubes (duas fontes precisam bater) + tabela das Copas do Mundo."""

from __future__ import annotations

import re

from fqfc import wiki

STADIUMS = {  # titulo na Wikipedia em ingles -> nome como o brasileiro chama
    "Maracanã Stadium": "Maracanã", "Morumbis": "Morumbis", "Mineirão": "Mineirão",
    "Neo Química Arena": "Neo Química Arena", "Allianz Parque": "Allianz Parque", "Estádio Beira-Rio": "Beira-Rio",
    "Arena do Grêmio": "Arena do Grêmio", "Estádio Urbano Caldeira": "Vila Belmiro",
    "Estádio São Januário": "São Januário", "Estádio Nilton Santos": "Nilton Santos",
    "Arena da Baixada": "Arena da Baixada", "Castelão (Ceará)": "Castelão", "Arena Fonte Nova": "Fonte Nova",
    "Estádio do Pacaembu": "Pacaembu", "Camp Nou": "Camp Nou", "Santiago Bernabéu Stadium": "Santiago Bernabéu",
    "San Siro": "San Siro", "Old Trafford": "Old Trafford", "Anfield": "Anfield", "Wembley Stadium": "Wembley",
    "Allianz Arena": "Allianz Arena", "Westfalenstadion": "Signal Iduna Park", "Parc des Princes": "Parc des Princes",
    "La Bombonera": "La Bombonera", "Estadio Monumental (Buenos Aires)": "Monumental de Núñez",
    "Estadio Azteca": "Estádio Azteca", "Juventus Stadium": "Allianz Stadium", "Stamford Bridge": "Stamford Bridge",
    "Emirates Stadium": "Emirates Stadium", "Metropolitano Stadium": "Metropolitano", "Estádio da Luz": "Estádio da Luz",
    "Estádio do Dragão": "Estádio do Dragão", "Estadio Centenario": "Estádio Centenário",
    "Stadio Olimpico": "Estádio Olímpico de Roma", "Mané Garrincha Stadium": "Mané Garrincha",
}
COMMON = {  # nome oficial (Wikidata) -> nome popular, para as pistas
    "Estádio Jornalista Mário Filho": "Maracanã", "Estádio Cícero Pompeu de Toledo": "Morumbis",
    "Estádio Governador Magalhães Pinto": "Mineirão", "Estádio Urbano Caldeira": "Vila Belmiro",
    "Estádio Municipal Paulo Machado de Carvalho": "Pacaembu", "Estádio Olímpico Nilton Santos": "Nilton Santos",
    "Estádio Vasco da Gama": "São Januário", "Estádio José Pinheiro Borda": "Beira-Rio",
    "Estádio Governador Plácido Castelo": "Castelão", "Estádio Joaquim Américo Guimarães": "Arena da Baixada",
    "Estádio Alberto J. Armando": "La Bombonera", "Estádio Santiago Bernabéu": "Santiago Bernabéu",
    "Estádio Giuseppe Meazza": "San Siro", "Westfalenstadion": "Signal Iduna Park",
}


def common_name(label: str | None) -> str | None:
    if not label:
        return None
    return COMMON.get(label, label)


def _variants(names: set[str]) -> set[str]:
    out = set()
    for n in names:
        n = n.strip()
        if not n:
            continue
        out.add(n)
        for pre in ("Estádio ", "Estadio ", "Stadio ", "Stade "):
            if n.startswith(pre) and len(n) - len(pre) >= 4:
                out.add(n[len(pre):])
        if n.endswith(" Stadium"):
            out.add(n[: -len(" Stadium")])
    return out


def _num(s: str) -> int | None:
    s = re.sub(r"<ref[^>]*>.*?</ref>|<ref[^>]*/>|\{\{[^}]*\}\}|\[\[[^\]]*\]\]|<[^>]+>", " ", s)
    m = re.search(r"(\d{1,3}(?:[,.]\d{3})+|\d{4,6})", s)
    return int(re.sub(r"[,.]", "", m.group(1))) if m else None


def _year(s: str) -> int | None:
    m = re.search(r"\b(18\d\d|19\d\d|20\d\d)\b", s)
    return int(m.group(1)) if m else None


def venue_box(text: str) -> dict[str, str]:
    m = re.search(r"\{\{\s*Infobox (?:venue|stadium)", text, re.IGNORECASE)
    if not m:
        return {}
    fake = "{{Infobox football biography" + text[m.end():]
    return wiki.infobox(fake)


def build_stadium(title: str) -> dict | None:
    qids = wiki.link_qids([title])
    q = qids.get(title)
    if not q:
        return None
    e = wiki.entities([q], props="claims|labels|sitelinks|aliases")[q]
    box = venue_box(wiki.wikitext(title))
    cap_box, cap_wd = _num(box.get("capacity", "")), wiki.claim_amount(e, "P1083")
    open_box = _year(box.get("opened", "") or box.get("built", ""))
    open_wd = wiki.claim_year(e, "P1619") or wiki.claim_year(e, "P571")
    capacity = cap_box if cap_box and cap_wd and abs(cap_box - cap_wd) / max(cap_box, cap_wd) <= 0.15 else None
    opened = open_box if open_box and open_wd and open_box == open_wd else None
    img = wiki.claim_value(e, "P18")
    photo = wiki.photo_info(img, 1600) if isinstance(img, str) else None
    if not photo or photo.width < 700:
        return None
    city = None
    loc = wiki.claim_ids(e, "P131")
    if loc:
        le = wiki.entities(loc[:1], props="labels|claims")[loc[0]]
        city = wiki.label(le)
    country = wiki.claim_ids(e, "P17")
    cname = wiki.label(wiki.entities(country[:1], props="labels")[country[0]]) if country else None
    names = {wiki.label(e), title.split(" (")[0], STADIUMS.get(title, "")}
    for lang in ("pt", "en"):
        names |= {a["value"] for a in e.get("aliases", {}).get(lang, [])}
        names |= {e.get("labels", {}).get(lang, {}).get("value", "")}
    aliases = _variants(names)
    return {"qid": q, "name": STADIUMS.get(title) or wiki.label(e), "title": title, "fame": len(e.get("sitelinks", {})), "capacity": capacity, "opened": opened, "city": city,
            "country": cname, "photo": {"url": photo.url, "credit": photo.credit, "w": photo.width, "h": photo.height},
            "aliases": sorted(a for a in aliases if a)}


def build_club(qid: str, crest: dict) -> dict | None:
    """Clube com escudo: fundacao precisa bater entre Wikidata e TheSportsDB."""
    e = wiki.entities([qid], props="claims|labels|sitelinks|aliases")[qid]
    founded_wd = wiki.claim_year(e, "P571")
    if not founded_wd or not crest.get("formed") or founded_wd != crest["formed"]:
        return None
    city = None
    loc = (wiki.claim_ids(e, "P159") or wiki.claim_ids(e, "P131"))[:1]
    if loc:
        city = wiki.label(wiki.entities(loc, props="labels")[loc[0]])
    venue = wiki.claim_ids(e, "P115")[:1]
    stadium = common_name(wiki.label(wiki.entities(venue, props="labels")[venue[0]])) if venue else None
    country = wiki.claim_ids(e, "P17")[:1]
    cname = wiki.label(wiki.entities(country, props="labels")[country[0]]) if country else None
    return {"qid": qid, "name": wiki.label(e), "founded": founded_wd, "city": city, "stadium": stadium,
            "stadium_qid": venue[0] if venue else None,
            "country": cname, "crest": crest["badge"], "fame": len(e.get("sitelinks", {})),
            "aliases": sorted({wiki.label(e), crest.get("team") or ""} - {""}
                              | {a["value"] for lg in ("pt", "en") for a in e.get("aliases", {}).get(lg, [])
                                 if len(a["value"]) >= 4})}


# Copas do Mundo (fatos historicos conferidos; o artilheiro so aparece quando nao houve empate)
WORLD_CUPS = [
    {"year": 1930, "host": "Uruguai", "champion": "Uruguai", "final": "Estadio Centenario", "final_pt": "Estádio Centenário", "scorer": ("Guillermo Stábile", 8), "scorer_title": "Guillermo Stábile"},
    {"year": 1934, "host": "Itália", "champion": "Itália", "final": "Stadio Nazionale PNF", "final_pt": "Estádio Nacional de Roma", "scorer": ("Oldřich Nejedlý", 5), "scorer_title": "Oldřich Nejedlý"},
    {"year": 1938, "host": "França", "champion": "Itália", "final": "Stade Olympique Yves-du-Manoir", "final_pt": "Estádio de Colombes", "scorer": ("Leônidas", 7), "scorer_title": "Leônidas"},
    {"year": 1950, "host": "Brasil", "champion": "Uruguai", "final": "Maracanã Stadium", "final_pt": "Maracanã", "scorer": ("Ademir", 8), "scorer_title": "Ademir (footballer, born 1922)"},
    {"year": 1954, "host": "Suíça", "champion": "Alemanha Ocidental", "final": "Wankdorf Stadium", "final_pt": "Estádio Wankdorf", "scorer": ("Sándor Kocsis", 11), "scorer_title": "Sándor Kocsis"},
    {"year": 1958, "host": "Suécia", "champion": "Brasil", "final": "Råsunda Stadium", "final_pt": "Estádio Råsunda", "scorer": ("Just Fontaine", 13), "scorer_title": "Just Fontaine"},
    {"year": 1962, "host": "Chile", "champion": "Brasil", "final": "Estadio Nacional Julio Martínez Prádanos", "final_pt": "Estádio Nacional de Santiago", "scorer": None},
    {"year": 1966, "host": "Inglaterra", "champion": "Inglaterra", "final": "Wembley Stadium (1923)", "final_pt": "Estádio de Wembley", "scorer": ("Eusébio", 9), "scorer_title": "Eusébio"},
    {"year": 1970, "host": "México", "champion": "Brasil", "final": "Estadio Azteca", "final_pt": "Estádio Azteca", "scorer": ("Gerd Müller", 10), "scorer_title": "Gerd Müller"},
    {"year": 1974, "host": "Alemanha Ocidental", "champion": "Alemanha Ocidental", "final": "Olympiastadion (Munich)", "final_pt": "Estádio Olímpico de Munique", "scorer": ("Grzegorz Lato", 7), "scorer_title": "Grzegorz Lato"},
    {"year": 1978, "host": "Argentina", "champion": "Argentina", "final": "Estadio Monumental (Buenos Aires)", "final_pt": "Estádio Monumental de Núñez", "scorer": ("Mario Kempes", 6), "scorer_title": "Mario Kempes"},
    {"year": 1982, "host": "Espanha", "champion": "Itália", "final": "Santiago Bernabéu Stadium", "final_pt": "Santiago Bernabéu", "scorer": ("Paolo Rossi", 6), "scorer_title": "Paolo Rossi"},
    {"year": 1986, "host": "México", "champion": "Argentina", "final": "Estadio Azteca", "final_pt": "Estádio Azteca", "scorer": ("Gary Lineker", 6), "scorer_title": "Gary Lineker"},
    {"year": 1990, "host": "Itália", "champion": "Alemanha Ocidental", "final": "Stadio Olimpico", "final_pt": "Estádio Olímpico de Roma", "scorer": ("Salvatore Schillaci", 6), "scorer_title": "Salvatore Schillaci"},
    {"year": 1994, "host": "Estados Unidos", "champion": "Brasil", "final": "Rose Bowl (stadium)", "final_pt": "Rose Bowl", "scorer": None},
    {"year": 1998, "host": "França", "champion": "França", "final": "Stade de France", "final_pt": "Stade de France", "scorer": ("Davor Šuker", 6), "scorer_title": "Davor Šuker"},
    {"year": 2002, "host": "Coreia do Sul e Japão", "champion": "Brasil", "final": "International Stadium Yokohama", "final_pt": "Estádio de Yokohama", "scorer": ("Ronaldo", 8), "scorer_title": "Ronaldo (Brazilian footballer)"},
    {"year": 2006, "host": "Alemanha", "champion": "Itália", "final": "Olympiastadion (Berlin)", "final_pt": "Estádio Olímpico de Berlim", "scorer": ("Miroslav Klose", 5), "scorer_title": "Miroslav Klose"},
    {"year": 2010, "host": "África do Sul", "champion": "Espanha", "final": "FNB Stadium", "final_pt": "Soccer City", "scorer": None},
    {"year": 2014, "host": "Brasil", "champion": "Alemanha", "final": "Maracanã Stadium", "final_pt": "Maracanã", "scorer": ("James Rodríguez", 6), "scorer_title": "James Rodríguez"},
    {"year": 2018, "host": "Rússia", "champion": "França", "final": "Luzhniki Stadium", "final_pt": "Estádio Luzhniki", "scorer": ("Harry Kane", 6), "scorer_title": "Harry Kane"},
    {"year": 2022, "host": "Catar", "champion": "Argentina", "final": "Lusail Stadium", "final_pt": "Estádio de Lusail", "scorer": ("Kylian Mbappé", 8), "scorer_title": "Kylian Mbappé"},
]
FLAG_FILE = {
    "Uruguai": "Flag of Uruguay.svg", "Itália": "Flag of Italy.svg", "França": "Flag of France.svg",
    "Brasil": "Flag of Brazil.svg", "Suíça": "Flag of Switzerland.svg", "Suécia": "Flag of Sweden.svg",
    "Chile": "Flag of Chile.svg", "Inglaterra": "Flag of England.svg", "México": "Flag of Mexico.svg",
    "Alemanha Ocidental": "Flag of Germany.svg", "Alemanha": "Flag of Germany.svg",
    "Argentina": "Flag of Argentina.svg", "Espanha": "Flag of Spain.svg",
    "Estados Unidos": "Flag of the United States.svg", "Coreia do Sul": "Flag of South Korea.svg", "Japão": "Flag of Japan.svg",
    "África do Sul": "Flag of South Africa.svg", "Rússia": "Flag of Russia.svg", "Catar": "Flag of Qatar.svg",
}
