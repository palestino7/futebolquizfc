"""Monta data/titles.json: campeoes, vices, artilheiros e finais de Libertadores, Champions, Copa do Brasil,
Brasileirao e Copa do Mundo.

Conferencia: o campeao da ficha da temporada (Wikipedia) precisa ser o mesmo 'vencedor' (P1346) do Wikidata.
Nas finais de jogo unico, o placar vem do artigo da final e o vencedor do placar precisa bater com o campeao.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from fqfc import wiki
from fqfc.crests import Crests
from fqfc.data import nice
from fqfc.players import NAME_FIX, _country_en, _short_name
from fqfc.themes import kit

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "titles.json"
LAST = 2026


def ucl_season(y: int) -> str:
    span = f"{y - 1}–{'2000' if y == 2000 else f'{y % 100:02d}'}"
    return f"{span} European Cup" if y <= 1992 else f"{span} UEFA Champions League"


TOURNAMENTS = {
    "libertadores": {"name": "Libertadores", "years": range(1960, LAST + 1),
                     "season": lambda y: f"{y} Copa Libertadores",
                     "final": lambda y: f"{y} Copa Libertadores final" if y >= 2019 else f"{y} Copa Libertadores finals"},
    "champions": {"name": "Champions League", "years": range(1956, LAST + 1), "season": ucl_season,
                  "final": lambda y: f"{y} European Cup final" if y <= 1992 else f"{y} UEFA Champions League final"},
    "copa_do_brasil": {"name": "Copa do Brasil", "years": range(1989, LAST + 1),
                       "season": lambda y: f"{y} Copa do Brasil", "final": None},
    "brasileirao": {"name": "Brasileirão", "years": range(1971, LAST + 1),
                    "season": lambda y: f"{y} Campeonato Brasileiro Série A", "final": None},
    "copa_do_mundo": {"name": "Copa do Mundo", "years": [1930, 1934, 1938, 1950, 1954, 1958, 1962, 1966, 1970, 1974,
                                                          1978, 1982, 1986, 1990, 1994, 1998, 2002, 2006, 2010, 2014,
                                                          2018, 2022, 2026],
                      "season": lambda y: f"{y} FIFA World Cup", "final": lambda y: f"{y} FIFA World Cup final"},
}
KNOWN = {  # edicoes em que o Wikidata registra o vencedor errado (ex.: 'Macacos' em 1993); campeao conferido a mao
    ("libertadores", 1991): "Colo-Colo", ("libertadores", 1993): "São Paulo FC",
    ("libertadores", 1997): "Cruzeiro Esporte Clube", ("libertadores", 1998): "Club de Regatas Vasco da Gama",
    ("champions", 1986): "CSA Steaua București (football)",
}
LINK = re.compile(r"\[\[([^\]|#]+)(?:\|([^\]]+))?\]\]")


def box_of(text: str) -> dict[str, str]:
    m = re.search(r"\{\{\s*Infobox [^\n|}]+", text, re.I)
    return wiki.infobox("{{Infobox football biography" + text[m.end():]) if m else {}


def field(box: dict, *keys: str) -> str:
    for k in keys:
        if box.get(k, "").strip():
            return box[k]
    return ""


def first_link(raw: str) -> tuple[str, str] | None:
    m = LINK.search(re.sub(r"\{\{[^}]*\}\}", "", raw))
    return (m.group(1).strip(), (m.group(2) or m.group(1)).strip()) if m else None


FIFA_CODES = {"ARG": "Argentina", "BRA": "Brazil", "FRA": "France", "GER": "Germany", "FRG": "Germany",
              "ITA": "Italy", "ESP": "Spain", "ENG": "England", "URU": "Uruguay", "NED": "Netherlands",
              "CRO": "Croatia", "HUN": "Hungary", "TCH": "Czechoslovakia", "SWE": "Sweden", "MAR": "Morocco"}


def plain_country(raw: str) -> str | None:
    """Selecoes na ficha da Copa aparecem como texto ('Brazil'), codigo ('ARG') ou link."""
    link = first_link(raw)
    if link:
        return link[0]
    code = re.search(r"\{\{\s*(?:fb|fbw|flagicon|fbicon)\s*\|\s*([A-Z]{3})", raw)
    t = re.sub(r"\{\{[^}]*\}\}|<[^>]+>|'''?", "", raw).strip()
    if not t and code:
        t = FIFA_CODES.get(code.group(1), "")
    t = FIFA_CODES.get(t, t)
    return f"{t} national football team" if t else None


def num(raw: str) -> int | None:
    m = re.match(r"\s*(\d+)", re.sub(r"\{\{[^}]*\}\}|<[^>]+>", "", raw or ""))
    return int(m.group(1)) if m else None


def main() -> None:
    data = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"editions": []}
    have = {(e["t"], e["year"]) for e in data["editions"]}
    plan = [(t, y) for t, cfg in TOURNAMENTS.items() for y in cfg["years"] if (t, y) not in have]
    seasons = {(t, y): TOURNAMENTS[t]["season"](y) for t, y in plan}
    finals = {(t, y): TOURNAMENTS[t]["final"](y) for t, y in plan if TOURNAMENTS[t]["final"]}
    print(f"{len(plan)} edicoes para conferir", flush=True)
    wiki.prefetch_wikitext(list(seasons.values()) + list(finals.values()))
    season_q = wiki.link_qids(list(seasons.values()) + list(finals.values()))
    wiki.entities(list(season_q.values()), props="claims|labels")
    raw: dict[tuple, dict] = {}
    titles_needed: list[str] = []
    for key, st in seasons.items():
        t, y = key
        box = box_of(wiki._WT.get(st, ""))
        if t == "copa_do_mundo":
            champ = plain_country(field(box, "champions", "champion"))
            runner = plain_country(field(box, "runner_up", "runner-up", "runners-up"))
            champ = (champ, champ) if champ else None
            runner = (runner, runner) if runner else None
        else:
            champ = first_link(field(box, "champions", "champions_other", "champion", "champion_other", "winners", "winner"))
            runner = first_link(field(box, "runner_up", "runner_up_other", "runner-up", "runners-up"))
        scorer_raw = field(box, "top_scorer", "top_goal_scorer", "top_goalscorer", "top_scorers")
        scorers = [m.group(1).strip() for m in LINK.finditer(scorer_raw)]
        goals = re.search(r"(\d+)\s*goals?", scorer_raw)
        fbox = box_of(wiki._WT.get(finals.get(key, ""), "")) if key in finals else {}
        raw[key] = {"champ": champ, "runner": runner, "count": num(box.get("count", "")), "scorers": scorers,
                    "goals": int(goals.group(1)) if goals else None, "fbox": fbox}
        titles_needed += [x[0] for x in (champ, runner) if x] + scorers
        for k in ("team1", "team2", "stadium"):
            if fbox.get(k) and (lk := first_link(fbox[k])):
                titles_needed.append(lk[0])
    tq = wiki.link_qids(titles_needed)
    ents = wiki.entities(list(set(tq.values())), props="claims|labels")
    ents.update(wiki.entities([c for e in ents.values() for c in wiki.claim_ids(e, "P17")], props="labels"))
    crests = Crests()

    def team(title: str | None) -> dict | None:
        if not title or title not in tq:
            return None
        q = tq[title]
        e = ents.get(q, {})
        national = "national" in title
        nm = NAME_FIX.get(title.split(" (")[0], _short_name(e, wiki.label(e) or title))
        if national and wiki.claim_ids(e, "P17"):
            nm = wiki.label(ents.get(wiki.claim_ids(e, "P17")[0], {})) or nm  # selecao: nome do pais (Brasil)
        try:
            cr = crests.lookup(q, [title.split(" (")[0].replace(" national football team", ""), wiki.label(e)],
                               _country_en(ents, q), national=national)
        except RuntimeError:
            cr = None
        return {"qid": q, "name": nm, "crest": cr["badge"] if cr else None}

    kept = 0
    for key, r in raw.items():
        t, y = key
        if not r["champ"]:
            continue
        sq = season_q.get(seasons[key])
        se = wiki.entities([sq], "claims|labels").get(sq, {}) if sq else {}
        winners = {c["id"] for c in wiki.qualified_claims(se, "P1346")}
        champ = team(r["champ"][0])
        ok = bool(champ) and champ["qid"] in winners
        if champ and not ok:
            if not winners:
                ok = True  # Wikidata sem vencedor registrado: nada contradiz a ficha
            else:  # mesmo time cadastrado em outro item (ex.: 'Sao Paulo FC (futebol)'): confere pelo nome
                wl = [nice(wiki.label(x)) for x in wiki.entities(list(winners), "labels").values()]
                cn = kit.norm(nice(champ["name"]))
                ok = any(cn and (cn in kit.norm(n) or kit.norm(n) in cn) for n in wl if kit.norm(n))
        if not ok and KNOWN.get((t, y)) == r["champ"][0]:
            ok = True  # Wikidata errado nesta edicao (conferido a mao): vale a Wikipedia
        if not ok:  # Wikipedia x Wikidata: campeao precisa bater
            print(f"  {t} {y}: campeao nao confere, fora", flush=True)
            continue
        ed = {"t": t, "name": TOURNAMENTS[t]["name"], "year": y, "champion": champ, "runner_up": team(
            r["runner"][0]) if r["runner"] else None, "count": r["count"], "final": None, "scorers": []}
        for s in r["scorers"]:
            if s in tq:
                ed["scorers"].append({"qid": tq[s], "name": NAME_FIX.get(s, wiki.label(ents.get(tq[s], {})) or s),
                                      "enwiki": s})
        ed["scorer_goals"] = r["goals"]
        fb = r["fbox"]
        if fb:
            t1, t2 = first_link(fb.get("team1", "")), first_link(fb.get("team2", ""))
            if not t1 and fb.get("team1"):
                t1 = (plain_country(fb["team1"]),) * 2
            if not t2 and fb.get("team2"):
                t2 = (plain_country(fb["team2"]),) * 2
            a, b = team(t1[0]) if t1 else None, team(t2[0]) if t2 else None
            s1, s2 = num(fb.get("team1score", "")), num(fb.get("team2score", ""))
            details = re.sub(r"\[\[[^|\]]*\|([^\]]*)\]\]|\[\[([^\]]*)\]\]", r"\1\2", fb.get("details", ""))
            pens = re.search(r"won (\d+)\s*[–-]\s*(\d+) on penalt", details)
            et = bool(re.search(r"extra time|a\.e\.t", details, re.I))
            if a and b and {a["qid"], b["qid"]} >= {champ["qid"]}:
                # Libertadores: final em jogo unico so a partir de 2019 (antes era ida e volta: o placar e o agregado)
                one_game = not (t == "libertadores" and y < 2019)
                final = {"team1": a, "team2": b, "single": one_game and s1 is not None and s2 is not None}
                if final["single"]:
                    winner = a if s1 > s2 else b if s2 > s1 else None
                    if winner is None and pens:
                        winner = champ  # placar empatado: decidido nos penaltis (o texto diz quem venceu)
                    if winner and winner["qid"] == champ["qid"]:
                        final.update({"score1": s1, "score2": s2, "extra_time": et,
                                      "penalties": f"{pens.group(1)}–{pens.group(2)}" if pens and s1 == s2 else None})
                    else:
                        final["single"] = False
                st = first_link(fb.get("stadium", ""))
                if st and st[0] in tq:
                    final["stadium"] = {"qid": tq[st[0]], "title": st[0], "name": st[1]}
                city = first_link(fb.get("city", ""))
                final["city"] = city[1] if city else None
                other = b if a["qid"] == champ["qid"] else a
                if ed["runner_up"] and ed["runner_up"]["qid"] != other["qid"]:
                    ed["runner_up"] = None  # vice da temporada e o adversario da final nao batem: nao usa
                elif not ed["runner_up"] and t != "brasileirao":
                    ed["runner_up"] = other
                ed["final"] = final
        data["editions"].append(ed)
        kept += 1
        crests.save()
        print(f"  {t} {y}: {champ['name']}" + (f" x {ed['runner_up']['name']}" if ed["runner_up"] else ""), flush=True)
    data["editions"].sort(key=lambda e: (e["t"], e["year"]))
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"pronto: {kept} edicoes novas, {len(data['editions'])} no total", flush=True)


if __name__ == "__main__":
    main()
    sys.exit(0)
