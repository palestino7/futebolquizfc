"""Base conferida (data/*.json) carregada uma vez, com atalhos para os temas e o banco de perguntas."""

from __future__ import annotations

import json
from functools import cached_property

from fqfc.config import ROOT

DATA = ROOT / "data"
T_NAMES = {"libertadores": "Libertadores", "champions": "Champions League", "copa_do_brasil": "Copa do Brasil",
           "brasileirao": "Brasileirão", "copa_do_mundo": "Copa do Mundo"}
T_FIRST = {"libertadores": 1960, "champions": 1956, "copa_do_brasil": 1989, "brasileirao": 1971, "copa_do_mundo": 1930}
T_ART = {"libertadores": "a", "champions": "a", "copa_do_brasil": "a", "brasileirao": "o", "copa_do_mundo": "a"}


NICE = {
    "Sport Lisboa e Benfica": "Benfica", "Sporting Clube de Portugal": "Sporting", "Clube Atlético Mineiro": "Atlético-MG",
    "Club Athletico Paranaense": "Athletico-PR", "Clube Atlético Paranaense": "Athletico-PR",
    "Club de Regatas Vasco da Gama": "Vasco", "Sport Club do Recife": "Sport", "Grêmio Foot-Ball Porto Alegrense": "Grêmio",
    "Sport Club Corinthians Paulista": "Corinthians", "Liga Deportiva Universitaria de Quito": "LDU",
    "Club Universitario de Deportes": "Universitario", "Club Atlético San Lorenzo de Almagro": "San Lorenzo",
    "Club Estudiantes de La Plata": "Estudiantes", "Club Atlético Nacional": "Atlético Nacional",
    "Atlético Nacional": "Atlético Nacional", "Club Atlético Vélez Sarsfield": "Vélez Sarsfield",
    "Paris Saint-Germain Football Club": "PSG", "Paris Saint-Germain": "PSG", "AC Milan": "Milan",
    "Associazione Calcio Milan": "Milan", "Football Club Internazionale Milano": "Inter de Milão",
    "Fußball-Club Bayern München": "Bayern de Munique", "FC Bayern München": "Bayern de Munique",
    "Hamburger Sport-Verein": "Hamburgo", "Red Bull Bragantino": "Bragantino", "Club Sportivo Luqueño": "Sportivo Luqueño",
    "AFC Ajax": "Ajax", "Club Nacional de Football": "Nacional", "Club Olimpia": "Olimpia",
    "Tigres de la Universidad Autónoma de Nuevo León": "Tigres", "Corporación Deportiva Club Atlético Nacional": "Atlético Nacional",
    "Club Social y Deportivo Independiente José Terán": "Independiente del Valle", "Associação Desportiva São Caetano": "São Caetano",
    "ACF Fiorentina": "Fiorentina", "Amsterdamsche Football Club Ajax": "Ajax", "Brugge K.V.": "Club Brugge",
    "Asociación Atlética Argentinos Juniors": "Argentinos Juniors", "Association Sportive de Monaco": "Monaco",
    "Association Sportive de Saint-Étienne Loire": "Saint-Étienne", "Associazione Sportiva Roma": "Roma",
    "Borussia Verein für Leibesübungen 1900 Mönchengladbach e. V.": "Borussia Mönchengladbach",
    "Leeds United Association": "Leeds United", "Unione Calcio Sampdoria": "Sampdoria", "de Deportes Cobreloa": "Cobreloa",
    "Club de Deportes Cobreloa": "Cobreloa", "Hamburger SV": "Hamburgo", "FK Partizan": "Partizan", "Reino Unido": "Inglaterra",
    "Países Baixos": "Holanda", "Barcelona Sporting": "Barcelona de Guayaquil", "Malmö FF": "Malmö",
    "Estrela Vermelha de Belgrado": "Estrela Vermelha", "CSA Steaua București": "Steaua Bucareste", "FCSB": "Steaua Bucareste", "Stade de Reims": "Reims", "Bayer 04 Leverkusen": "Bayer Leverkusen",
}
_PRE = ("Club Atlético ", "Club Social y Deportivo ", "Club Deportivo ", "Clube de Regatas do ", "Club de Regatas ",
        "Futebol Clube do ", "Futbol Club ", "Fútbol Club ", "Associazione Calcio ", "Associação ", "Sport Club ",
        "Esporte Clube ", "Sociedade Esportiva ", "Clube ", "Club ")
_SUF = (" Futebol Clube", " Football Club", " Foot-Ball Club", " Foot Ball Club", " Esporte Clube", " Club de Fútbol",
        " de Futebol e Regatas", " Fútbol Club", " F.C.", " FC", " CF", " de Futebol", " Club", " SAD")


def nice(name: str) -> str:
    """Nome como o torcedor fala ('Club Atletico Independiente' -> 'Independiente')."""
    if name in NICE:
        return NICE[name]
    n = name
    for p in _PRE:
        if n.startswith(p) and len(n) - len(p) >= 4:
            n = n[len(p):]
            break
    for s in _SUF:
        if n.endswith(s) and len(n) - len(s) >= 4:
            n = n[: -len(s)]
            break
    return NICE.get(n, n)


def _load(name: str, default):
    p = DATA / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


class Base:
    @cached_property
    def players(self) -> dict[str, dict]:
        return _load("players.json", {}).get("players", {})

    @cached_property
    def editions(self) -> list[dict]:
        eds = _load("titles.json", {}).get("editions", [])
        for e in eds:
            teams = [e["champion"], e.get("runner_up")]
            if e.get("final"):
                teams += [e["final"]["team1"], e["final"]["team2"]]
            for c in teams:
                if c:
                    c["name"] = nice(c["name"])
            for sc in e.get("scorers") or []:  # 'Pedro (footballer, born 1997)' -> 'Pedro'
                base = (sc.get("enwiki") or "").split(" (")[0]
                if base and len(base) < len(sc["name"]):
                    sc["name"] = base
        return eds

    @cached_property
    def stadiums(self) -> dict[str, dict]:
        return _load("stadiums.json", {}).get("stadiums", {})

    @cached_property
    def clubs(self) -> dict[str, dict]:
        return _load("clubs.json", {}).get("clubs", {})

    @cached_property
    def extras(self) -> dict:
        """Fotos de tacas, bandeiras, estadios das finais e premios (montado pelo scripts/vendor.py)."""
        return _load("extras.json", {"trophies": {}, "flags": {}, "venues": {}, "awards": {}, "cities": {}})

    @cached_property
    def crests(self) -> dict[str, dict | None]:
        return _load("crests.json", {})

    # ------------------------------------------------------------------ atalhos
    def ed(self, t: str, year: int) -> dict | None:
        return next((e for e in self.editions if e["t"] == t and e["year"] == year), None)

    def of(self, t: str) -> list[dict]:
        return [e for e in self.editions if e["t"] == t]

    def complete(self, t: str, until: int) -> bool:
        """A contagem de titulos so vale se nenhuma edicao ficou de fora (todas conferidas)."""
        years = {e["year"] for e in self.of(t)}
        if t == "copa_do_mundo":
            from fqfc.places import WORLD_CUPS

            need = {c["year"] for c in WORLD_CUPS if c["year"] <= until}
        else:
            need = set(range(T_FIRST[t], until + 1))
        return need <= years

    def titles_of(self, qid: str, t: str) -> list[int]:
        return sorted(e["year"] for e in self.of(t) if e["champion"]["qid"] == qid)

    def crest_url(self, qid: str) -> str | None:
        c = self.clubs.get(qid)
        if c and c.get("crest"):
            return c["crest"]
        return (self.crests.get(qid) or {}).get("badge")

    def trophy(self, t: str) -> dict | None:
        return self.extras["trophies"].get(t)

    def flag(self, country: str | None) -> str | None:
        return self.extras["flags"].get(country or "")

    def award_winners(self, award: str) -> dict[int, str]:
        return {int(y): q for y, q in self.extras["awards"].get(award, {}).items()}

    def awards_of(self, qid: str, award: str) -> list[int]:
        return sorted(y for y, q in self.award_winners(award).items() if q == qid)

    def players_at(self, club_qid: str) -> list[dict]:
        return [p for p in self.players.values() if any(c["qid"] == club_qid for c in p["clubs"])]


BASE = Base()
