"""Banco de perguntas: dezenas de modelos cruzados com toda a base conferida (jogadores, titulos, finais,
estadios, clubes, premios). Cada pergunta sabe gerar 4 opcoes, fatos verdadeiros de contexto e uma afirmacao
verdadeira ou falsa (para o 'verdade ou mentira'). A base cresce, o banco cresce junto.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Callable

from fqfc.awards import AWARD_NAMES
from fqfc.data import BASE, T_ART, T_FIRST, T_NAMES
from fqfc.places import WORLD_CUPS
from fqfc.themes import kit

NOW = 2026
Vis = tuple[str, str]  # (tipo, url): crest | photo | flag | trophy | stadium


@dataclass
class Opt:
    label: str
    kind: str | None = None
    url: str | None = None

    def __hash__(self) -> int:
        return hash(self.label)


@dataclass
class Fx:
    """Fato verdadeiro de contexto: frase narrada, imagens e legenda."""
    say: str
    vis: list[Vis]
    caption: str
    sub: str = ""
    big: str = ""   # texto grande no lugar da imagem, quando nao ha foto (ex.: '10 GOLS')
    sep: str | None = None  # 'x' entre dois escudos/bandeiras de um confronto


@dataclass
class Question:
    key: str
    cat: str
    prompt: str                                   # falado e escrito
    answer: Opt
    distractors: list[Opt]
    visuals: list[Vis] = field(default_factory=list)   # imagens do cabecalho
    context: str = ""                             # frase de abertura (verdade ou mentira)
    claim: Callable[[Opt], str] | None = None     # afirmacao com a opcao x
    short: Callable[[Opt], str] | None = None     # resumo curto na tela
    extra_accepts: list[str] = field(default_factory=list)
    credits: list[str] = field(default_factory=list)
    facts: list[Fx] = field(default_factory=list)  # fatos verdadeiros que nao entregam a resposta

    def options(self, rng: random.Random) -> list[Opt]:
        opts = [self.answer] + self.distractors[:3]
        rng.shuffle(opts)
        return opts


# ------------------------------------------------------------------ pecas de texto
def tn(t: str, y: int | None = None) -> str:
    """Nome do torneio na epoca: ate 1992 a Champions se chamava Copa dos Campeoes da Europa."""
    if t == "champions" and y and y <= 1992:
        return "Copa dos Campeões"
    return T_NAMES[t]


def de(t: str) -> str:
    return "do" if T_ART[t] == "o" else "da"


def art(name: str) -> str:
    return "a" if kit.fem(name) else "o"


def Art(name: str) -> str:
    return art(name).upper()


def country_art(n: str) -> str:
    from fqfc.themes.lugares import artigo

    return artigo(n)


def who(t: str, name: str) -> str:
    """'o Flamengo', 'a Juventus', 'a seleção do Brasil', 'a seleção da Itália'."""
    if t == "copa_do_mundo":
        return "a seleção " + {"o": "do", "os": "dos", "a": "da"}[country_art(name)] + " " + name
    return f"{art(name)} {name}"


def Who(t: str, name: str) -> str:
    w = who(t, name)
    return w[0].upper() + w[1:]


def pelo(t: str, name: str) -> str:
    w = who(t, name)
    return ("pela " if w.startswith("a ") else "pelo ") + w.split(" ", 1)[1]


CITY_NO = {"Rio de Janeiro", "Porto", "Recife", "Rio Grande", "Cairo", "Crato"}


def em_cidade(city: str) -> str:
    """'em Lima', 'no Rio de Janeiro', 'na Cidade do Mexico'."""
    if city in CITY_NO:
        return "no " + city
    return ("na " if city.startswith("Cidade") else "em ") + city


def do_(name: str) -> str:
    return ("da " if kit.fem(name) else "do ") + name


def pname(p: dict) -> str:
    from fqfc.themes.jogador import short

    return short(p)


def club_opt(c: dict) -> Opt:
    return Opt(c["name"], "crest" if c.get("crest") else None, c.get("crest"))


def nat_opt(c: dict) -> Opt:
    return Opt(c["name"], "flag" if BASE.flag(c["name"]) else None, BASE.flag(c["name"]))


def team_opt(t: str, c: dict) -> Opt:
    return nat_opt(c) if t == "copa_do_mundo" else club_opt(c)


def team_vis(t: str, c: dict) -> list[Vis]:
    if t == "copa_do_mundo":
        return [("flag", BASE.flag(c["name"]))] if BASE.flag(c["name"]) else []
    return [("crest", c["crest"])] if c.get("crest") else []


def years_near(y: int, rng: random.Random, lo: int = 1850, hi: int = NOW, spread: int = 9) -> list[Opt]:
    pool = [y + d for d in range(-spread, spread + 1) if d and lo <= y + d <= hi]
    rng.shuffle(pool)
    return [Opt(str(v)) for v in pool[:3]]


def nums_near(n: int, rng: random.Random, fmt: Callable[[int], str] = str) -> list[Opt]:
    step = max(1, round(n * 0.12))
    pool = sorted({max(0, n + k * step) for k in (-3, -2, -1, 1, 2, 3)} - {n})
    rng.shuffle(pool)
    return [Opt(fmt(v)) for v in pool[:3]]


def trophy_vis(t: str) -> list[Vis]:
    tr = BASE.trophy(t)
    return [("trophy", tr["url"])] if tr else []


def trophy_credit(t: str) -> list[str]:
    tr = BASE.trophy(t)
    return [f"📷 Taça ({T_NAMES[t]}): {tr['credit']}"] if tr else []


def photo_vis(p: dict) -> list[Vis]:
    return [("photo", p["photo"]["url"])] if p.get("photo") else []


def photo_credit(p: dict) -> list[str]:
    return [f"📷 {pname(p)}: {p['photo']['credit']}"] if p.get("photo") else []


def other_teams(t: str, exclude: set[str], rng: random.Random, near: int | None = None) -> list[Opt]:
    """Outros campeoes/vices do torneio (de preferencia da mesma epoca), sem repetir o mesmo nome."""
    eds = BASE.of(t)
    if near:
        eds = sorted(eds, key=lambda e: abs(e["year"] - near))[:25]
    names = {c["name"] for e in BASE.of(t) for c in [e["champion"], e.get("runner_up")] if c and c["qid"] in exclude}
    seen, out = set(exclude), []
    teams = [e["champion"] for e in eds] + [e["runner_up"] for e in eds if e.get("runner_up")]
    rng.shuffle(teams)
    for c in teams:
        if c["qid"] not in seen and c["name"] not in names and (t == "copa_do_mundo" or c.get("crest")):
            seen.add(c["qid"])
            names.add(c["name"])
            out.append(team_opt(t, c))
    return out


# ------------------------------------------------------------------ fatos verdadeiros de contexto
def ed_facts(e: dict, allow: set[str]) -> tuple[list[Fx], list[str]]:
    """Fatos de uma edicao, na ordem da narrativa. 'allow' diz quais nao entregam a resposta da pergunta."""
    t, y, c = e["t"], e["year"], e["champion"]
    f, r = e.get("final") or {}, e.get("runner_up")
    out: list[Fx] = []
    credits: list[str] = []
    cup = next((w for w in WORLD_CUPS if w["year"] == y), None) if t == "copa_do_mundo" else None
    if "sede" in allow and cup:
        hosts = cup["host"].split(" e ")  # 2002: Coreia do Sul e Japao
        out.append(Fx(f"A Copa foi disputada {_em(cup['host'])}.", [("flag", BASE.flag(h)) for h in hosts
                                                                    if BASE.flag(h)], f"SEDE: {cup['host'].upper()}"))
    if "campeao" in allow:
        out.append(Fx(f"O título ficou com {who(t, c['name'])}.", team_vis(t, c), f"CAMPEÃO: {c['name'].upper()}"))
    if "final" in allow and r and not f.get("single"):
        out.append(Fx(f"Na final, {who(t, c['name'])} passou {pelo(t, r['name'])}.", team_vis(t, c) + team_vis(t, r),
                      f"{c['name']} x {r['name']}".upper(), "A FINAL", sep="x"))
    if "placar" in allow and f.get("single") and f.get("score1") is not None:
        a, b = f["team1"]["name"], f["team2"]["name"]
        pen = f", e {who(t, c['name'])} venceu nos pênaltis" if f.get("penalties") else ""
        pro = " na prorrogação" if f.get("extra_time") and not f.get("penalties") else ""
        out.append(Fx(f"A final terminou {a} {f['score1']}, {b} {f['score2']}{pro}{pen}.",
                      team_vis(t, f["team1"]) + team_vis(t, f["team2"]),
                      f"{a} {f['score1']} x {f['score2']} {b}".upper(),
                      f"PÊNALTIS: {f['penalties'].replace('–', ' x ')}" if f.get("penalties") else
                      ("NA PRORROGAÇÃO" if pro else ""), sep="x"))
    v = BASE.extras.get("venues", {}).get((f.get("stadium") or {}).get("qid", ""))
    if "estadio" in allow and v:
        where = f", {em_cidade(v['city'])}" if v.get("city") else ""
        out.append(Fx(f"A decisão foi no {v['name']}{where}.", [("stadium", v["photo"]["url"])] if v.get("photo")
                      else [], v["name"].upper(), (v.get("city") or "").upper()))
        if v.get("photo"):
            credits.append(f"📷 {v['name']}: {v['photo']['credit']}")
    sc = e.get("scorers") or []
    if "artilheiro" in allow and len(sc) == 1 and e.get("scorer_goals"):
        p = BASE.players.get(sc[0]["qid"])
        out.append(Fx(f"O artilheiro foi {sc[0]['name']}, com {e['scorer_goals']} gols.", photo_vis(p) if p else [],
                      sc[0]["name"].upper(), "ARTILHEIRO " + ("DA COPA" if t == "copa_do_mundo" else "DO TORNEIO")
                      + ("" if not (p and p.get("photo")) else f" · {e['scorer_goals']} GOLS"),
                      big=f"{e['scorer_goals']} GOLS"))
        if p:
            credits += photo_credit(p)
    return out, credits


def player_facts(p: dict, allow: set[str], rng: random.Random) -> list[Fx]:
    out: list[Fx] = []
    cl = [c for c in p["clubs"] if c.get("start")]
    if "inicio" in allow and cl and cl[0].get("crest"):
        out.append(Fx(f"Ele começou a carreira {kit.no(cl[0]['name'])}, em {cl[0]['start']}.",
                      [("crest", cl[0]["crest"])], f"COMEÇOU {kit.no(cl[0]['name']).upper()}", str(cl[0]["start"])))
    big = list({c["qid"]: c for c in p["clubs"] if c.get("crest") and not c.get("loan")}.values())
    if "clubes" in allow and len(big) >= 2:
        a, b = rng.sample(big, 2)
        out.append(Fx(f"Vestiu as camisas {do_(a['name'])} e {do_(b['name'])}.",
                      [("crest", a["crest"]), ("crest", b["crest"])], f"{a['name']} E {b['name']}".upper(),
                      "CLUBES DA CARREIRA"))
    nat = p.get("national") or {}
    if "selecao" in allow and nat.get("caps") and nat.get("goals") is not None:
        out.append(Fx(f"Pela {nat['name']}, foram {nat['caps']} jogos e {nat['goals']} gols.",
                      [("crest", nat["crest"])] if nat.get("crest") else [],
                      f"{nat['caps']} JOGOS E {nat['goals']} GOLS", nat["name"].upper()))
    if "premio" in allow:
        for award in ("ballon", "fifa"):
            ys = BASE.awards_of(p["qid"], award)
            if ys:
                A = AWARD_NAMES[award]
                out.append(Fx(f"{'Ganhou a' if award == 'ballon' else 'Foi eleito o'} {A} em {_and(ys)}.", [],
                              A.upper(), big=" · ".join(map(str, ys)) if len(ys) <= 3 else f"{len(ys)}x"))
                break
    return out


def club_facts(c: dict, allow: set[str]) -> list[Fx]:
    nm = c.get("short") or c["name"]
    out: list[Fx] = []
    if "fundacao" in allow and c.get("founded"):
        out.append(Fx(f"{Art(nm)} {nm} foi fundado em {c['founded']}.", [("crest", c["crest"])] if c.get("crest")
                      else [], f"FUNDADO EM {c['founded']}"))
    if "cidade" in allow and c.get("city") and kit.norm(c["city"]) not in kit.norm(nm):
        out.append(Fx(f"A sede fica {em_cidade(c['city'])}.", [("flag", BASE.flag(c.get("country")))]
                      if BASE.flag(c.get("country")) else [], c["city"].upper(), (c.get("country") or "").upper()))
    if "estadio" in allow and c.get("stadium"):
        st = BASE.stadiums.get(c.get("stadium_qid") or "")
        out.append(Fx(f"Manda seus jogos no {c['stadium']}.", [("stadium", st["photo"]["url"])] if st else [],
                      c["stadium"].upper(), "ESTÁDIO"))
    if "titulos" in allow:
        for t in ("libertadores", "champions", "copa_do_brasil"):
            ys = BASE.titles_of(c["qid"], t)
            if ys and BASE.complete(t, NOW - 1):
                T = T_NAMES[t]
                out.append(Fx(f"Já ganhou {T_ART[t]} {T} {len(ys)} {'vez' if len(ys) == 1 else 'vezes'}.",
                              trophy_vis(t), f"{len(ys)}x {T}".upper(), f"ÚLTIMO: {ys[-1]}"))
                break
    return out


def stadium_facts(s: dict, allow: set[str]) -> list[Fx]:
    out: list[Fx] = []
    if "inauguracao" in allow and s.get("opened"):
        out.append(Fx(f"Foi inaugurado em {s['opened']}.", [], "INAUGURAÇÃO", big=str(s["opened"])))
    if "capacidade" in allow and s.get("capacity"):
        out.append(Fx(f"Cabem cerca de {round(s['capacity'] / 1000)} mil torcedores.", [], "CAPACIDADE",
                      big=f"{round(s['capacity'] / 1000)} MIL"))
    if "cidade" in allow and s.get("city"):
        out.append(Fx(f"Fica {em_cidade(s['city'])}.", [("flag", BASE.flag(s.get("country")))]
                      if BASE.flag(s.get("country")) else [], s["city"].upper(), (s.get("country") or "").upper()))
    home = [c for c in BASE.clubs.values() if c.get("stadium_qid") == s["qid"] and c.get("crest")]
    if "casa" in allow and home:
        h = home[0].get("short") or home[0]["name"]
        out.append(Fx(f"É a casa {do_(h)}.", [("crest", home[0]["crest"])], f"CASA {do_(h).upper()}"))
    return out


def _and(xs: list) -> str:
    xs = [str(x) for x in xs]
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " e " + xs[-1]


def _em(pais: str) -> str:
    from fqfc.themes.lugares import em

    return em(pais)


# ------------------------------------------------------------------ modelos: titulos e finais
def q_campeao(rng: random.Random) -> Question | None:
    e = rng.choice(BASE.editions) if BASE.editions else None
    if not e:
        return None
    t, y, c = e["t"], e["year"], e["champion"]
    ds = other_teams(t, {c["qid"]}, rng, near=y)
    if len(ds) < 3:
        return None
    T = tn(t, y)
    facts, cr = ed_facts(e, {"sede", "estadio", "artilheiro"})
    return Question(
        f"campeao:{t}:{y}", t, f"Quem foi o campeão {de(t)} {T} de {y}?", team_opt(t, c), ds, trophy_vis(t),
        context=f"{T} de {y}.", claim=lambda x: f"E o título ficou com {who(t, x.label)}.",
        short=lambda x: f"CAMPEÃO: {x.label.upper()}", credits=trophy_credit(t) + cr, facts=facts)


def q_vice(rng: random.Random) -> Question | None:
    eds = [e for e in BASE.editions if e.get("runner_up") and e["t"] != "brasileirao"]
    if not eds:
        return None
    e = rng.choice(eds)
    t, y, r = e["t"], e["year"], e["runner_up"]
    ds = other_teams(t, {r["qid"], e["champion"]["qid"]}, rng, near=y)
    if len(ds) < 3:
        return None
    T = tn(t, y)
    facts, cr = ed_facts(e, {"sede", "campeao", "estadio", "artilheiro"})
    return Question(f"vice:{t}:{y}", t, f"Quem foi o vice-campeão {de(t)} {T} de {y}?", team_opt(t, r), ds,
                    trophy_vis(t), context=f"{T} de {y}.",
                    claim=lambda x: f"E quem perdeu a final foi {who(t, x.label)}.",
                    short=lambda x: f"VICE: {x.label.upper()}", credits=trophy_credit(t) + cr, facts=facts)


def q_adversario(rng: random.Random) -> Question | None:
    eds = [e for e in BASE.editions if e.get("final") and e.get("runner_up") and e["t"] != "copa_do_mundo"]
    if not eds:
        return None
    e = rng.choice(eds)
    t, y, c, r = e["t"], e["year"], e["champion"], e["runner_up"]
    ds = other_teams(t, {c["qid"], r["qid"]}, rng, near=y)
    if len(ds) < 3 or not c.get("crest"):
        return None
    T = tn(t, y)
    facts, cr = ed_facts(e, {"estadio", "artilheiro"})
    return Question(
        f"adversario:{t}:{y}", t, f"Contra quem {who(t, c['name'])} decidiu {T_ART[t]} {T} de {y}?",
        club_opt(r), ds, trophy_vis(t) + [("crest", c["crest"])],
        context=f"{T} de {y}: {who(t, c['name'])} foi campeão.",
        claim=lambda x: f"E na grande final, o adversário foi {who(t, x.label)}.",
        short=lambda x: f"{c['name'].upper()} x {x.label.upper()}", credits=trophy_credit(t) + cr, facts=facts)


def _score(e: dict, a: int, b: int) -> str:
    f = e["final"]
    return f"{f['team1']['name']} {a} x {b} {f['team2']['name']}"


def q_placar(rng: random.Random) -> Question | None:
    eds = [e for e in BASE.editions if (e.get("final") or {}).get("single") and not e["final"].get("penalties")
           and e["final"].get("score1") is not None]
    if not eds:
        return None
    e = rng.choice(eds)
    f, t, y = e["final"], e["t"], e["year"]
    s1, s2 = f["score1"], f["score2"]
    alts = {(s1 + 1, s2), (s1, s2 + 1), (s2, s1), (s1 + 1, s2 + 1), (max(0, s1 - 1), s2), (s1 + 2, s2)} - {(s1, s2)}
    alts = [a for a in alts if a[0] != a[1]]
    rng.shuffle(alts)
    T = tn(t, y)
    facts, cr = ed_facts(e, {"sede", "estadio", "artilheiro"})
    return Question(
        f"placar:{t}:{y}", t, f"Qual foi o placar da final {de(t)} {T} de {y}?", Opt(_score(e, s1, s2)),
        [Opt(_score(e, a, b)) for a, b in alts[:3]], trophy_vis(t) + team_vis(t, f["team1"]) + team_vis(t, f["team2"]),
        context=f"Final {de(t)} {T} de {y}: {f['team1']['name']} contra {f['team2']['name']}.",
        claim=lambda x: "E o placar foi " + x.label.replace(" x ", " a ") + ".", short=lambda x: x.label.upper(),
        credits=trophy_credit(t) + cr, facts=facts)


def q_estadio_final(rng: random.Random) -> Question | None:
    venues = BASE.extras.get("venues", {})
    eds = [e for e in BASE.editions if ((e.get("final") or {}).get("stadium") or {}).get("qid") in venues]
    if len(eds) < 4:
        return None
    e = rng.choice(eds)
    t, y = e["t"], e["year"]
    v = venues[e["final"]["stadium"]["qid"]]
    others = list({venues[x["final"]["stadium"]["qid"]]["name"] for x in eds} - {v["name"]})
    rng.shuffle(others)
    T = tn(t, y)
    facts, cr = ed_facts(e, {"campeao", "placar", "artilheiro"})
    return Question(f"estadio_final:{t}:{y}", t, f"Em que estádio foi a final {de(t)} {T} de {y}?", Opt(v["name"]),
                    [Opt(o) for o in others[:3]], trophy_vis(t), context=f"Final {de(t)} {T} de {y}.",
                    claim=lambda x: f"E essa final foi disputada no {x.label}.", short=lambda x: x.label.upper(),
                    credits=trophy_credit(t) + cr, facts=facts)


def q_primeiro_titulo(rng: random.Random) -> Question | None:
    t = rng.choice(["libertadores", "champions", "copa_do_brasil"])  # Brasileirao fica fora: unificacao de 2010
    if not BASE.complete(t, NOW - 1):
        return None
    champs: dict[str, dict] = {}
    for e in sorted(BASE.of(t), key=lambda e: e["year"]):
        champs.setdefault(e["champion"]["qid"], e)
    cands = [e for e in champs.values() if e["champion"].get("crest")]
    if not cands:
        return None
    e = rng.choice(cands)
    c, y, T = e["champion"], e["year"], T_NAMES[t]
    pr = "primeiro" if T_ART[t] == "o" else "primeira"
    club = BASE.clubs.get(c["qid"])
    facts = club_facts(club, {"fundacao", "cidade", "estadio"}) if club else []
    n = len(BASE.titles_of(c["qid"], t))
    if n > 1:
        facts.append(Fx(f"Hoje, já são {n} títulos {de(t)} {T}.", trophy_vis(t), f"{n} TÍTULOS"))
    return Question(
        f"primeiro:{t}:{c['qid']}", t, f"Em que ano {who(t, c['name'])} ganhou {T_ART[t]} {pr} {T}?",
        Opt(str(y)), years_near(y, rng, lo=T_FIRST[t], hi=NOW), trophy_vis(t) + [("crest", c["crest"])],
        context=f"{Who(t, c['name'])} e {T_ART[t]} {T}.",
        claim=lambda x: f"E o primeiro título veio em {x.label}.", short=lambda x: f"{pr.upper()} {T.upper()}: {x.label}",
        credits=trophy_credit(t), facts=facts)


def q_quantos_titulos(rng: random.Random) -> Question | None:
    t = rng.choice(["libertadores", "champions", "copa_do_brasil", "copa_do_mundo"])
    last = max((e["year"] for e in BASE.of(t)), default=0)
    if not BASE.complete(t, last):
        return None
    counts: dict[str, tuple[dict, list[int]]] = {}
    for e in BASE.of(t):
        counts.setdefault(e["champion"]["qid"], (e["champion"], []))[1].append(e["year"])
    cands = [v for v in counts.values() if len(v[1]) >= 2 and team_vis(t, v[0])]
    if not cands:
        return None
    c, ys = rng.choice(cands)
    n, T = len(ys), T_NAMES[t]
    facts = [Fx(f"O primeiro título veio em {min(ys)}.", trophy_vis(t), f"PRIMEIRO TÍTULO: {min(ys)}")]
    club = BASE.clubs.get(c["qid"])
    if club:
        facts += club_facts(club, {"fundacao", "estadio"})
    return Question(f"quantos:{t}:{c['qid']}:{last}", t, f"Quantos títulos {de(t)} {T} {who(t, c['name'])} tem?",
                    Opt(str(n)), nums_near(n, rng), trophy_vis(t) + team_vis(t, c),
                    context=f"{Who(t, c['name'])} e {T_ART[t]} {T}.",
                    claim=lambda x: f"E até hoje, são {x.label} títulos.", short=lambda x: f"{x.label} TÍTULOS",
                    credits=trophy_credit(t), facts=facts)


def q_artilheiro(rng: random.Random) -> Question | None:
    eds = [e for e in BASE.editions if len(e.get("scorers") or []) == 1 and e.get("scorer_goals")]
    if len(eds) < 4:
        return None
    e = rng.choice(eds)
    t, y, s = e["t"], e["year"], e["scorers"][0]
    others = list({x["scorers"][0]["name"] for x in eds if x["t"] == t and abs(x["year"] - y) <= 12} - {s["name"]})
    if len(others) < 3:
        return None
    rng.shuffle(others)
    T = tn(t, y)
    p = BASE.players.get(s["qid"]) or {}
    facts, cr = ed_facts(e, {"sede", "campeao", "placar", "estadio"})
    return Question(f"artilheiro:{t}:{y}", t, f"Quem foi o artilheiro {de(t)} {T} de {y}?",
                    Opt(s["name"], "photo" if p.get("photo") else None, (p.get("photo") or {}).get("url")),
                    [Opt(o) for o in others[:3]], trophy_vis(t), context=f"{T} de {y}.",
                    claim=lambda x: f"E o artilheiro foi {x.label}, com {e['scorer_goals']} gols.",
                    short=lambda x: f"ARTILHEIRO: {x.label.upper()}", credits=trophy_credit(t) + cr, facts=facts)


def q_sede_copa(rng: random.Random) -> Question | None:
    c = rng.choice([c for c in WORLD_CUPS if c["year"] <= NOW])
    hosts = sorted({w["host"] for w in WORLD_CUPS} - {c["host"]})
    rng.shuffle(hosts)
    e = BASE.ed("copa_do_mundo", c["year"])
    facts, cr = ed_facts(e, {"campeao", "placar", "artilheiro"}) if e else ([], [])
    return Question(f"sede:{c['year']}", "copa_do_mundo", f"Qual país sediou a Copa do Mundo de {c['year']}?",
                    Opt(c["host"], "flag" if BASE.flag(c["host"]) else None, BASE.flag(c["host"])),
                    [Opt(h, "flag" if BASE.flag(h) else None, BASE.flag(h)) for h in hosts[:3]],
                    trophy_vis("copa_do_mundo"), context=f"Copa do Mundo de {c['year']}.",
                    claim=lambda x: f"E ela foi disputada {_em(x.label)}.", short=lambda x: f"SEDE: {x.label.upper()}",
                    credits=trophy_credit("copa_do_mundo") + cr, facts=facts)


def q_nunca_ganhou(rng: random.Random) -> Question | None:
    t = rng.choice(["libertadores", "champions"])
    if not BASE.complete(t, NOW - 1):
        return None
    champs = {e["champion"]["qid"]: e["champion"] for e in BASE.of(t) if e["champion"].get("crest")}
    region = {"libertadores": {"Brasil", "Argentina", "Uruguai", "Chile", "Colômbia", "Paraguai", "Equador", "Peru"},
              "champions": {"Espanha", "Itália", "Inglaterra", "Alemanha", "França", "Portugal", "Países Baixos"}}[t]
    never = [c for q, c in BASE.clubs.items() if q not in champs and c.get("country") in region and c.get("crest")
             and c.get("fame", 0) >= 60]
    if not never or len(champs) < 3:
        return None
    n = rng.choice(never)
    ds = rng.sample(list(champs.values()), 3)
    T = T_NAMES[t]
    nm = n.get("short") or n["name"]
    return Question(f"nunca_ganhou:{t}:{n['qid']}", t, f"Qual desses clubes nunca ganhou {T_ART[t]} {T}?",
                    Opt(nm, "crest", n["crest"]), [club_opt(c) for c in ds], trophy_vis(t),
                    context=f"{T}: a taça mais desejada.",
                    claim=lambda x: f"{Art(x.label)} {x.label} nunca foi campeão {de(t)} {T}.",
                    short=lambda x: f"{x.label.upper()} NUNCA GANHOU", credits=trophy_credit(t))


# ------------------------------------------------------------------ modelos: jogadores
def _players(rng: random.Random, cond) -> list[dict]:
    ps = [p for p in BASE.players.values() if cond(p)]
    ps.sort(key=lambda p: -(p.get("fame", 0) + rng.random() * 40))
    return ps


def q_gols_selecao(rng: random.Random) -> Question | None:
    ps = _players(rng, lambda p: (p.get("national") or {}).get("goals") is not None and p["national"]["goals"] >= 5)
    if not ps:
        return None
    p = ps[rng.randrange(min(len(ps), 60))]
    n, nat = p["national"]["goals"], p["national"]["name"]
    nm = pname(p)
    caps = p["national"].get("caps")
    facts = player_facts(p, {"inicio", "clubes", "premio"}, rng)
    if caps:
        facts.append(Fx(f"Pela {nat}, ele disputou {caps} jogos.", [("crest", p["national"]["crest"])]
                        if p["national"].get("crest") else [], f"{caps} JOGOS PELA SELEÇÃO"))
    return Question(f"gols_selecao:{p['qid']}", "jogador", f"Quantos gols {nm} fez pela {nat}?", Opt(str(n)),
                    nums_near(n, rng), photo_vis(p) + ([("crest", p["national"]["crest"])]
                                                       if p["national"].get("crest") else []),
                    context=f"{nm} e a {nat}.", claim=lambda x: f"E ele marcou {x.label} gols pela seleção.",
                    short=lambda x: f"{x.label} GOLS PELA SELEÇÃO", credits=photo_credit(p), facts=facts)


def q_jogos_selecao(rng: random.Random) -> Question | None:
    ps = _players(rng, lambda p: (p.get("national") or {}).get("caps") is not None and p["national"]["caps"] >= 20)
    if not ps:
        return None
    p = ps[rng.randrange(min(len(ps), 60))]
    n, nat = p["national"]["caps"], p["national"]["name"]
    nm = pname(p)
    return Question(f"jogos_selecao:{p['qid']}", "jogador", f"Quantos jogos {nm} fez pela {nat}?", Opt(str(n)),
                    nums_near(n, rng), photo_vis(p), context=f"{nm} e a {nat}.",
                    claim=lambda x: f"E no total, foram {x.label} jogos pela seleção.",
                    short=lambda x: f"{x.label} JOGOS PELA SELEÇÃO", credits=photo_credit(p),
                    facts=player_facts(p, {"inicio", "clubes", "premio"}, rng))


def _club_pool(exclude: set[str], rng: random.Random, n: int = 3) -> list[Opt]:
    cs = [c for c in BASE.clubs.values() if c["qid"] not in exclude and c.get("crest") and c.get("fame", 0) >= 50]
    rng.shuffle(cs)
    return [Opt(c.get("short") or c["name"], "crest", c["crest"]) for c in cs[:n]]


def q_primeiro_clube(rng: random.Random) -> Question | None:
    ps = _players(rng, lambda p: len(p["clubs"]) >= 3 and p["clubs"][0].get("crest") and p["clubs"][0]["start"])
    if not ps:
        return None
    p = ps[rng.randrange(min(len(ps), 80))]
    first = p["clubs"][0]
    played = {c["qid"] for c in p["clubs"]} | set(p.get("p54") or [])
    later = [club_opt(c) for c in p["clubs"][1:] if c["qid"] != first["qid"] and c.get("crest")]
    ds = list({o.label: o for o in later}.values())[:2] + _club_pool(played, rng, 3)
    nm = pname(p)
    return Question(f"primeiro_clube:{p['qid']}", "jogador", f"Em que clube {nm} começou a carreira profissional?",
                    club_opt(first), ds[:3], photo_vis(p), context=f"A carreira de {nm}.",
                    claim=lambda x: f"E ele estreou como profissional {kit.no(x.label)}, em {first['start']}.",
                    short=lambda x: f"COMEÇOU {kit.no(x.label).upper()}", credits=photo_credit(p),
                    facts=player_facts(p, {"selecao", "premio"}, rng))


def q_depois_de(rng: random.Random) -> Question | None:
    ps = _players(rng, lambda p: len(p["clubs"]) >= 3)
    for p in ps[:80]:
        cl = p["clubs"]
        pairs = [(a, b) for a, b in zip(cl, cl[1:]) if a["qid"] != b["qid"] and b.get("crest") and not b["loan"]
                 and b.get("start")]
        if not pairs:
            continue
        a, b = rng.choice(pairs)
        played = {c["qid"] for c in cl} | set(p.get("p54") or [])
        nm = pname(p)
        return Question(f"depois:{p['qid']}:{a['qid']}", "jogador", f"Depois de sair {do_(a['name'])}, para onde "
                        f"{nm} foi?", club_opt(b), _club_pool(played, rng, 3), photo_vis(p) + (
                            [("crest", a["crest"])] if a.get("crest") else []),
                        context=f"{nm} deixou {art(a['name'])} {a['name']} em {b['start']}.",
                        claim=lambda x: f"E o destino foi {art(x.label)} {x.label}.",
                        short=lambda x: f"FOI {kit.pro(x.label).upper()}", credits=photo_credit(p),
                        facts=player_facts(p, {"selecao", "premio"}, rng))
    return None


def q_premio_ano(rng: random.Random) -> Question | None:
    award = rng.choice(["ballon", "fifa"])
    wins: dict[str, list[int]] = {}
    for y, q in BASE.award_winners(award).items():
        wins.setdefault(q, []).append(y)
    cands = [(q, ys) for q, ys in wins.items() if len(ys) == 1 and q in BASE.players]
    if not cands:
        return None
    q, ys = rng.choice(cands)
    p, y = BASE.players[q], ys[0]
    nm, A = pname(p), AWARD_NAMES[award]
    return Question(f"premio_ano:{award}:{q}", "premio", f"Em que ano {nm} ganhou a {A}?" if award == "ballon"
                    else f"Em que ano {nm} foi eleito o {A}?", Opt(str(y)), years_near(y, rng, spread=4),
                    photo_vis(p), context=f"{nm} e a {A}." if award == "ballon" else f"{nm} e o prêmio de {A}.",
                    claim=lambda x: f"E o prêmio veio em {x.label}.",
                    short=lambda x: f"{A.upper()}: {x.label}", credits=photo_credit(p),
                    facts=player_facts(p, {"inicio", "clubes", "selecao"}, rng))


def q_premio_quem(rng: random.Random) -> Question | None:
    award = rng.choice(["ballon", "fifa"])
    wins = BASE.award_winners(award)
    ys = [y for y, q in wins.items() if q in BASE.players]
    if not ys:
        return None
    y = rng.choice(ys)
    p = BASE.players[wins[y]]
    others = [BASE.players[q] for yy, q in wins.items() if q != wins[y] and q in BASE.players and abs(yy - y) <= 10]
    others = list({pname(o): o for o in others}.values())
    if len(others) < 3:
        return None
    rng.shuffle(others)
    A = AWARD_NAMES[award]

    def po(x: dict) -> Opt:
        return Opt(pname(x), "photo" if x.get("photo") else None, (x.get("photo") or {}).get("url"))

    return Question(f"premio_quem:{award}:{y}", "premio", f"Quem ganhou a {A} de {y}?" if award == "ballon"
                    else f"Quem foi eleito o {A} em {y}?", po(p), [po(o) for o in others[:3]], [],
                    context=f"{A[0].upper() + A[1:]} de {y}.", claim=lambda x: f"E o vencedor foi {x.label}.",
                    short=lambda x: f"{x.label.upper()}", credits=photo_credit(p))


def q_nunca_jogou_no(rng: random.Random) -> Question | None:
    clubs = [c for c in BASE.clubs.values() if c.get("crest") and len(BASE.players_at(c["qid"])) >= 3]
    if not clubs:
        return None
    c = rng.choice(clubs)
    there = [p for p in BASE.players_at(c["qid"]) if p.get("photo")]
    nots = [p for p in BASE.players.values() if p.get("photo") and c["qid"] not in set(p.get("p54") or [])
            and c["qid"] not in {x["qid"] for x in p["clubs"]} and p.get("fame", 0) >= 60]
    if len(there) < 3 or not nots:
        return None
    ans = rng.choice(nots)
    ds = rng.sample(there, 3)
    cn = c.get("short") or c["name"]

    def po(x: dict) -> Opt:
        return Opt(pname(x), "photo", x["photo"]["url"])

    return Question(f"nunca_jogou_no:{c['qid']}:{ans['qid']}", "clube", f"Qual desses craques nunca jogou {kit.no(cn)}?",
                    po(ans), [po(x) for x in ds], [("crest", c["crest"])], context=f"{Art(cn)} {cn} e seus craques.",
                    claim=lambda x: f"E {x.label} já vestiu a camisa {do_(cn)}.",
                    short=lambda x: f"{x.label.upper()} JOGOU {kit.no(cn).upper()}",
                    credits=[f"📷 {pname(x)}: {x['photo']['credit']}" for x in [ans] + ds],
                    facts=club_facts(c, {"fundacao", "estadio", "titulos"}))


# ------------------------------------------------------------------ modelos: estadios e clubes
def q_capacidade(rng: random.Random) -> Question | None:
    sts = [s for s in BASE.stadiums.values() if s.get("capacity")]
    if not sts:
        return None
    s = rng.choice(sts)
    mil = round(s["capacity"] / 1000)
    return Question(f"capacidade:{s['qid']}", "estadio", f"Quantos torcedores cabem no {s['name']}?",
                    Opt(f"{mil} mil"), nums_near(mil, rng, lambda v: f"{v} mil"), [("stadium", s["photo"]["url"])],
                    context=f"{s['name']}, um dos estádios mais famosos do mundo.",
                    claim=lambda x: f"E nele cabem cerca de {x.label} torcedores.",
                    short=lambda x: f"{x.label.upper()} LUGARES", credits=[f"📷 {s['name']}: {s['photo']['credit']}"],
                    facts=stadium_facts(s, {"inauguracao", "cidade", "casa"}))


def q_inauguracao(rng: random.Random) -> Question | None:
    sts = [s for s in BASE.stadiums.values() if s.get("opened")]
    if not sts:
        return None
    s = rng.choice(sts)
    y = s["opened"]
    return Question(f"inauguracao:{s['qid']}", "estadio", f"Em que ano o {s['name']} foi inaugurado?", Opt(str(y)),
                    years_near(y, rng, spread=12), [("stadium", s["photo"]["url"])], context=f"{s['name']}.",
                    claim=lambda x: f"E ele foi inaugurado em {x.label}.", short=lambda x: f"INAUGURADO EM {x.label}",
                    credits=[f"📷 {s['name']}: {s['photo']['credit']}"],
                    facts=stadium_facts(s, {"capacidade", "cidade", "casa"}))


def q_fundacao(rng: random.Random) -> Question | None:
    cs = [c for c in BASE.clubs.values() if c.get("founded") and c.get("crest")]
    if not cs:
        return None
    c = rng.choice(cs)
    nm = c.get("short") or c["name"]
    return Question(f"fundacao:{c['qid']}", "clube", f"Em que ano {art(nm)} {nm} foi fundado?", Opt(str(c["founded"])),
                    years_near(c["founded"], rng, spread=10), [("crest", c["crest"])], context=f"{Art(nm)} {nm}.",
                    claim=lambda x: f"E o clube foi fundado em {x.label}.", short=lambda x: f"FUNDADO EM {x.label}",
                    facts=club_facts(c, {"cidade", "estadio", "titulos"}))


def q_estadio_do_clube(rng: random.Random) -> Question | None:
    cs = [c for c in BASE.clubs.values() if c.get("stadium") and c.get("crest")]
    if len(cs) < 4:
        return None
    c = rng.choice(cs)
    others = list({x["stadium"] for x in cs} - {c["stadium"]})
    rng.shuffle(others)
    nm = c.get("short") or c["name"]
    return Question(f"estadio_do_clube:{c['qid']}", "clube", f"Qual é a casa {do_(nm)}?",
                    Opt(c["stadium"]), [Opt(o) for o in others[:3]], [("crest", c["crest"])],
                    context=f"{Art(nm)} {nm} e sua torcida.", claim=lambda x: f"E o time manda seus jogos no {x.label}.",
                    short=lambda x: f"CASA: {x.label.upper()}", facts=club_facts(c, {"fundacao", "cidade", "titulos"}))


TEMPLATES = [q_campeao, q_vice, q_adversario, q_placar, q_estadio_final, q_primeiro_titulo, q_quantos_titulos,
             q_artilheiro, q_sede_copa, q_nunca_ganhou, q_gols_selecao, q_jogos_selecao, q_primeiro_clube,
             q_depois_de, q_premio_ano, q_premio_quem, q_nunca_jogou_no, q_capacidade, q_inauguracao, q_fundacao,
             q_estadio_do_clube]


def pick(rng: random.Random, fresh: Callable[[str], bool], need_claim: bool = False, tries: int = 200,
         min_facts: int = 0) -> Question | None:
    """Sorteia um modelo e uma entidade, ate achar uma pergunta inedita e completa."""
    for _ in range(tries):
        try:
            q = rng.choice(TEMPLATES)(rng)
        except (KeyError, IndexError, ValueError, TypeError):
            continue
        if q and len(q.distractors) >= 3 and fresh(q.key) and (q.claim or not need_claim) \
                and len(q.facts) >= min_facts and len({o.label for o in [q.answer] + q.distractors[:3]}) == 4:
            return q
    return None
