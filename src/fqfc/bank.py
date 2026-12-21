"""Banco de perguntas: dezenas de modelos cruzados com toda a base conferida (jogadores, titulos, finais,
estadios, clubes, premios). Cada pergunta sabe gerar 4 opcoes, a afirmacao verdadeira e uma falsa
(para o 'verdade ou mentira'). A base cresce, o banco cresce junto.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Callable

from fqfc.awards import AWARD_NAMES
from fqfc.data import BASE, T_ART, T_NAMES
from fqfc.places import WORLD_CUPS
from fqfc.themes import kit

NOW = 2026


@dataclass
class Opt:
    label: str
    kind: str | None = None      # crest | photo | flag | None
    url: str | None = None

    def __hash__(self) -> int:
        return hash(self.label)


@dataclass
class Question:
    key: str
    cat: str
    prompt: str                                   # falado e escrito
    answer: Opt
    distractors: list[Opt]
    visuals: list[tuple[str, str]] = field(default_factory=list)   # (tipo, url) do cabecalho
    context: str = ""                             # frase de contexto (verdade ou mentira)
    claim: Callable[[Opt], str] | None = None     # afirmacao com a opcao x
    short: Callable[[Opt], str] | None = None     # resumo curto na tela
    extra_accepts: list[str] = field(default_factory=list)
    credits: list[str] = field(default_factory=list)

    def options(self, rng: random.Random) -> list[Opt]:
        opts = [self.answer] + self.distractors[:3]
        rng.shuffle(opts)
        return opts


# ------------------------------------------------------------------ pecas de texto
def de(t: str) -> str:
    return "do" if T_ART[t] == "o" else "da"


def art(name: str) -> str:
    return "a" if kit.fem(name) else "o"


def Art(name: str) -> str:
    return art(name).upper()


def pname(p: dict) -> str:
    from fqfc.themes.jogador import short

    return short(p)


def club_opt(c: dict) -> Opt:
    return Opt(c["name"], "crest" if c.get("crest") else None, c.get("crest"))


def nat_opt(c: dict) -> Opt:
    return Opt(c["name"], "flag" if BASE.flag(c["name"]) else None, BASE.flag(c["name"]))


def team_opt(t: str, c: dict) -> Opt:
    return nat_opt(c) if t == "copa_do_mundo" else club_opt(c)


def years_near(y: int, rng: random.Random, lo: int = 1850, hi: int = NOW, spread: int = 9) -> list[Opt]:
    pool = [y + d for d in range(-spread, spread + 1) if d and lo <= y + d <= hi]
    rng.shuffle(pool)
    return [Opt(str(v)) for v in pool[:3]]


def nums_near(n: int, rng: random.Random, fmt: Callable[[int], str] = str) -> list[Opt]:
    step = max(1, round(n * 0.12))
    pool = sorted({max(0, n + k * step) for k in (-3, -2, -1, 1, 2, 3)} - {n})
    rng.shuffle(pool)
    return [Opt(fmt(v)) for v in pool[:3]]


def trophy_vis(t: str) -> list[tuple[str, str]]:
    tr = BASE.trophy(t)
    return [("trophy", tr["url"])] if tr else []


def trophy_credit(t: str) -> list[str]:
    tr = BASE.trophy(t)
    return [f"📷 Taça: {tr['credit']}"] if tr else []


def photo_vis(p: dict) -> list[tuple[str, str]]:
    return [("photo", p["photo"]["url"])] if p.get("photo") else []


def photo_credit(p: dict) -> list[str]:
    return [f"📷 {pname(p)}: {p['photo']['credit']}"] if p.get("photo") else []


def other_teams(t: str, exclude: set[str], rng: random.Random, near: int | None = None) -> list[Opt]:
    eds = BASE.of(t)
    if near:
        eds = sorted(eds, key=lambda e: abs(e["year"] - near))[:25]
    seen, out = set(exclude), []
    teams = [e["champion"] for e in eds] + [e["runner_up"] for e in eds if e.get("runner_up")]
    rng.shuffle(teams)
    for c in teams:
        if c["qid"] not in seen and (t == "copa_do_mundo" or c.get("crest")):
            seen.add(c["qid"])
            out.append(team_opt(t, c))
    return out


# ------------------------------------------------------------------ modelos: titulos e finais
def q_campeao(rng: random.Random) -> Question | None:
    e = rng.choice(BASE.editions) if BASE.editions else None
    if not e:
        return None
    t, y, c = e["t"], e["year"], e["champion"]
    ds = other_teams(t, {c["qid"]}, rng, near=y)
    if len(ds) < 3:
        return None
    T = T_NAMES[t]
    return Question(
        f"campeao:{t}:{y}", t, f"Quem foi o campeão {de(t)} {T} de {y}?", team_opt(t, c), ds, trophy_vis(t),
        context=f"{T} de {y}.",
        claim=lambda x: f"O título ficou com {'a seleção d' + art(x.label) if t == 'copa_do_mundo' else art(x.label)} "
                        f"{x.label}.",
        short=lambda x: f"CAMPEÃO: {x.label.upper()}", credits=trophy_credit(t))


def q_vice(rng: random.Random) -> Question | None:
    eds = [e for e in BASE.editions if e.get("runner_up") and e["t"] != "brasileirao"]
    if not eds:
        return None
    e = rng.choice(eds)
    t, y, r = e["t"], e["year"], e["runner_up"]
    ds = other_teams(t, {r["qid"], e["champion"]["qid"]}, rng, near=y)
    if len(ds) < 3:
        return None
    T = T_NAMES[t]
    return Question(f"vice:{t}:{y}", t, f"Quem foi o vice-campeão {de(t)} {T} de {y}?", team_opt(t, r), ds,
                    trophy_vis(t), context=f"{T} de {y}. O campeão foi {art(e['champion']['name'])} "
                                           f"{e['champion']['name']}.",
                    claim=lambda x: f"E quem perdeu a final foi {art(x.label)} {x.label}.",
                    short=lambda x: f"VICE: {x.label.upper()}", credits=trophy_credit(t))


def q_adversario(rng: random.Random) -> Question | None:
    eds = [e for e in BASE.editions if e.get("final") and e.get("runner_up") and e["t"] != "copa_do_mundo"]
    if not eds:
        return None
    e = rng.choice(eds)
    t, y, c, r = e["t"], e["year"], e["champion"], e["runner_up"]
    ds = other_teams(t, {c["qid"], r["qid"]}, rng, near=y)
    if len(ds) < 3 or not c.get("crest"):
        return None
    T = T_NAMES[t]
    return Question(
        f"adversario:{t}:{y}", t, f"Contra quem {art(c['name'])} {c['name']} decidiu {T_ART[t]} {T} de {y}?",
        club_opt(r), ds, trophy_vis(t) + [("crest", c["crest"])],
        context=f"{T} de {y}. {Art(c['name'])} {c['name']} foi campeão.",
        claim=lambda x: f"Na grande final, o adversário foi {art(x.label)} {x.label}.",
        short=lambda x: f"{c['name'].upper()} x {x.label.upper()}", credits=trophy_credit(t))


def _score(e: dict, a: int, b: int) -> str:
    f = e["final"]
    return f"{f['team1']['name']} {a} x {b} {f['team2']['name']}"


def q_placar(rng: random.Random) -> Question | None:
    eds = [e for e in BASE.editions if (e.get("final") or {}).get("single") and not e["final"].get("penalties")]
    if not eds:
        return None
    e = rng.choice(eds)
    f, t, y = e["final"], e["t"], e["year"]
    s1, s2 = f["score1"], f["score2"]
    alts = {(s1 + 1, s2), (s1, s2 + 1), (s2, s1), (s1 + 1, s2 + 1), (max(0, s1 - 1), s2), (s1 + 2, s2)} - {(s1, s2)}
    alts = [a for a in alts if a[0] != a[1]]
    rng.shuffle(alts)
    T = T_NAMES[t]
    vis = trophy_vis(t) + ([("crest", f["team1"]["crest"])] if f["team1"].get("crest") else [])
    return Question(
        f"placar:{t}:{y}", t, f"Qual foi o placar da final {de(t)} {T} de {y}?", Opt(_score(e, s1, s2)),
        [Opt(_score(e, a, b)) for a, b in alts[:3]], vis,
        context=f"Final {de(t)} {T} de {y}: {f['team1']['name']} contra {f['team2']['name']}.",
        claim=lambda x: f"O placar foi {x.label.replace(' x ', ' a ')}.", short=lambda x: x.label.upper(),
        credits=trophy_credit(t))


def q_estadio_final(rng: random.Random) -> Question | None:
    venues = BASE.extras.get("venues", {})
    eds = [e for e in BASE.editions if (e.get("final") or {}).get("stadium", {}).get("qid") in venues]
    if len(eds) < 4:
        return None
    e = rng.choice(eds)
    t, y = e["t"], e["year"]
    v = venues[e["final"]["stadium"]["qid"]]
    others = list({venues[x["final"]["stadium"]["qid"]]["name"] for x in eds} - {v["name"]})
    rng.shuffle(others)
    T = T_NAMES[t]
    return Question(f"estadio_final:{t}:{y}", t, f"Em que estádio foi a final {de(t)} {T} de {y}?", Opt(v["name"]),
                    [Opt(o) for o in others[:3]], trophy_vis(t),
                    context=f"Final {de(t)} {T} de {y}, vencida {'pela' if kit.fem(e['champion']['name']) else 'pelo'}"
                            f" {e['champion']['name']}.",
                    claim=lambda x: f"Essa final foi disputada no {x.label}.", short=lambda x: x.label.upper(),
                    credits=trophy_credit(t))


def q_primeiro_titulo(rng: random.Random) -> Question | None:
    t = rng.choice(["libertadores", "champions", "copa_do_brasil", "brasileirao"])
    if not BASE.complete(t, NOW - 1):
        return None
    champs = {}
    for e in BASE.of(t):
        champs.setdefault(e["champion"]["qid"], e)
    cands = [e for e in champs.values() if e["champion"].get("crest")]
    if not cands:
        return None
    e = rng.choice(cands)
    c, y, T = e["champion"], e["year"], T_NAMES[t]
    pr = "primeiro" if T_ART[t] == "o" else "primeira"
    return Question(
        f"primeiro:{t}:{c['qid']}", t, f"Em que ano {art(c['name'])} {c['name']} ganhou {T_ART[t]} {pr} {T}?",
        Opt(str(y)), years_near(y, rng, lo=e["year"] - 12, hi=NOW), trophy_vis(t) + [("crest", c["crest"])],
        context=f"{Art(c['name'])} {c['name']} e {T_ART[t]} {T}.",
        claim=lambda x: f"O {pr} título veio em {x.label}.", short=lambda x: f"{pr.upper()} {T.upper()}: {x.label}",
        credits=trophy_credit(t))


def q_quantos_titulos(rng: random.Random) -> Question | None:
    t = rng.choice(["libertadores", "champions", "copa_do_brasil", "copa_do_mundo"])
    if not BASE.complete(t, NOW - 1):
        return None
    counts: dict[str, tuple[dict, int]] = {}
    for e in BASE.of(t):
        q = e["champion"]["qid"]
        counts[q] = (e["champion"], counts.get(q, (None, 0))[1] + 1)
    cands = [v for v in counts.values() if v[1] >= 2 and (v[0].get("crest") or t == "copa_do_mundo")]
    if not cands:
        return None
    c, n = rng.choice(cands)
    T = T_NAMES[t]
    who = f"a seleção d{art(c['name'])} {c['name']}" if t == "copa_do_mundo" else f"{art(c['name'])} {c['name']}"
    vis = trophy_vis(t) + ([("flag", BASE.flag(c["name"]))] if t == "copa_do_mundo" and BASE.flag(c["name"])
                           else [("crest", c["crest"])] if c.get("crest") else [])
    return Question(f"quantos:{t}:{c['qid']}:{NOW}", t, f"Quantos títulos {de(t)} {T} {who} tem?", Opt(str(n)),
                    nums_near(n, rng), vis, context=f"{who[0].upper() + who[1:]} e {T_ART[t]} {T}.",
                    claim=lambda x: f"São {x.label} títulos até hoje.", short=lambda x: f"{x.label} TÍTULOS",
                    credits=trophy_credit(t))


def q_artilheiro(rng: random.Random) -> Question | None:
    eds = [e for e in BASE.editions if len(e.get("scorers", [])) == 1 and e.get("scorer_goals")]
    if len(eds) < 4:
        return None
    e = rng.choice(eds)
    t, y, s = e["t"], e["year"], e["scorers"][0]
    others = list({x["scorers"][0]["name"] for x in eds if x["t"] == t and abs(x["year"] - y) <= 12} - {s["name"]})
    if len(others) < 3:
        return None
    rng.shuffle(others)
    T = T_NAMES[t]
    p = BASE.players.get(s["qid"])
    return Question(f"artilheiro:{t}:{y}", t, f"Quem foi o artilheiro {de(t)} {T} de {y}?",
                    Opt(s["name"], "photo" if p and p.get("photo") else None,
                        p["photo"]["url"] if p and p.get("photo") else None),
                    [Opt(o) for o in others[:3]], trophy_vis(t),
                    context=f"{T} de {y}.",
                    claim=lambda x: f"O artilheiro foi {x.label}, com {e['scorer_goals']} gols.",
                    short=lambda x: f"ARTILHEIRO: {x.label.upper()}", credits=trophy_credit(t))


def q_sede_copa(rng: random.Random) -> Question | None:
    c = rng.choice([c for c in WORLD_CUPS if c["year"] <= NOW])
    hosts = sorted({w["host"] for w in WORLD_CUPS} - {c["host"]})
    rng.shuffle(hosts)
    T = "Copa do Mundo"
    return Question(f"sede:{c['year']}", "copa_do_mundo", f"Qual país sediou a Copa do Mundo de {c['year']}?",
                    Opt(c["host"], "flag" if BASE.flag(c["host"]) else None, BASE.flag(c["host"])),
                    [Opt(h, "flag" if BASE.flag(h) else None, BASE.flag(h)) for h in hosts[:3]],
                    trophy_vis("copa_do_mundo"), context=f"{T} de {c['year']}.",
                    claim=lambda x: f"Ela foi disputada {_em(x.label)}.", short=lambda x: f"SEDE: {x.label.upper()}",
                    credits=trophy_credit("copa_do_mundo"))


def _em(pais: str) -> str:
    from fqfc.themes.lugares import em

    return em(pais)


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
    return Question(f"nunca_ganhou:{t}:{n['qid']}", t, f"Qual desses clubes nunca ganhou {T_ART[t]} {T}?",
                    Opt(n.get("short") or n["name"], "crest", n["crest"]), [club_opt(c) for c in ds], trophy_vis(t),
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
    return Question(f"gols_selecao:{p['qid']}", "jogador", f"Quantos gols {nm} fez pela {nat}?", Opt(str(n)),
                    nums_near(n, rng), photo_vis(p) + ([("crest", p["national"]["crest"])] if p["national"].get(
                        "crest") else []), context=f"{nm} e a {nat}.",
                    claim=lambda x: f"Pela {nat}, ele marcou {x.label} gols em {p['national'].get('caps') or 'vários'} "
                                    "jogos." if p["national"].get("caps") else f"Pela {nat}, ele marcou {x.label} gols.",
                    short=lambda x: f"{x.label} GOLS PELA SELEÇÃO", credits=photo_credit(p))


def q_jogos_selecao(rng: random.Random) -> Question | None:
    ps = _players(rng, lambda p: (p.get("national") or {}).get("caps") is not None and p["national"]["caps"] >= 20)
    if not ps:
        return None
    p = ps[rng.randrange(min(len(ps), 60))]
    n, nat = p["national"]["caps"], p["national"]["name"]
    nm = pname(p)
    return Question(f"jogos_selecao:{p['qid']}", "jogador", f"Quantos jogos {nm} fez pela {nat}?", Opt(str(n)),
                    nums_near(n, rng), photo_vis(p), context=f"{nm} vestiu a camisa da {nat} por anos.",
                    claim=lambda x: f"No total, foram {x.label} jogos pela seleção.",
                    short=lambda x: f"{x.label} JOGOS PELA SELEÇÃO", credits=photo_credit(p))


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
                    claim=lambda x: f"Ele estreou como profissional {kit.no(x.label)}, em {first['start']}.",
                    short=lambda x: f"COMEÇOU {kit.no(x.label).upper()}", credits=photo_credit(p))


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
        return Question(f"depois:{p['qid']}:{a['qid']}", "jogador",
                        f"Depois de sair {kit.no(a['name']).replace('no ', 'do ').replace('na ', 'da ')}, "
                        f"para onde {nm} foi?", club_opt(b), _club_pool(played, rng, 3), photo_vis(p),
                        context=f"{nm} deixou {art(a['name'])} {a['name']}.",
                        claim=lambda x: f"Em {b['start']}, ele foi jogar {kit.no(x.label)}.",
                        short=lambda x: f"FOI {kit.pro(x.label).upper()}", credits=photo_credit(p))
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
    clubs_then = [c for c in p["clubs"] if c["start"] and c["start"] <= y and (c["end"] or NOW) >= y]
    ctx = f"{nm} foi eleito {('o ' + A) if award == 'fifa' else 'para a ' + A}."
    return Question(f"premio_ano:{award}:{q}", "premio", f"Em que ano {nm} ganhou a {A}?" if award == "ballon"
                    else f"Em que ano {nm} foi eleito o {A}?", Opt(str(y)), years_near(y, rng, spread=4),
                    photo_vis(p), context=ctx,
                    claim=lambda x: f"Isso aconteceu em {x.label}" + (
                        f", quando ele jogava {kit.no(clubs_then[0]['name'])}." if len(clubs_then) == 1 else "."),
                    short=lambda x: f"{A.upper()}: {x.label}", credits=photo_credit(p))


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
                    context=f"{A[0].upper() + A[1:]} de {y}.", claim=lambda x: f"O vencedor foi {x.label}.",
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
                    claim=lambda x: f"{x.label} já vestiu a camisa {'da' if kit.fem(cn) else 'do'} {cn}.",
                    short=lambda x: f"{x.label.upper()} JOGOU {kit.no(cn).upper()}",
                    credits=[f"📷 {pname(x)}: {x['photo']['credit']}" for x in [ans] + ds])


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
                    claim=lambda x: f"Cabem cerca de {x.label} torcedores.", short=lambda x: f"{x.label.upper()} LUGARES",
                    credits=[f"📷 {s['name']}: {s['photo']['credit']}"])


def q_inauguracao(rng: random.Random) -> Question | None:
    sts = [s for s in BASE.stadiums.values() if s.get("opened")]
    if not sts:
        return None
    s = rng.choice(sts)
    y = s["opened"]
    return Question(f"inauguracao:{s['qid']}", "estadio", f"Em que ano o {s['name']} foi inaugurado?", Opt(str(y)),
                    years_near(y, rng, spread=12), [("stadium", s["photo"]["url"])], context=f"{s['name']}.",
                    claim=lambda x: f"Ele foi inaugurado em {x.label}.", short=lambda x: f"INAUGURADO EM {x.label}",
                    credits=[f"📷 {s['name']}: {s['photo']['credit']}"])


def q_fundacao(rng: random.Random) -> Question | None:
    cs = [c for c in BASE.clubs.values() if c.get("founded") and c.get("crest")]
    if not cs:
        return None
    c = rng.choice(cs)
    nm = c.get("short") or c["name"]
    return Question(f"fundacao:{c['qid']}", "clube", f"Em que ano {art(nm)} {nm} foi fundado?", Opt(str(c["founded"])),
                    years_near(c["founded"], rng, spread=10), [("crest", c["crest"])], context=f"{Art(nm)} {nm}.",
                    claim=lambda x: f"Foi fundado em {x.label}.", short=lambda x: f"FUNDADO EM {x.label}")


def q_estadio_do_clube(rng: random.Random) -> Question | None:
    cs = [c for c in BASE.clubs.values() if c.get("stadium") and c.get("crest")]
    if len(cs) < 4:
        return None
    c = rng.choice(cs)
    others = list({x["stadium"] for x in cs} - {c["stadium"]})
    rng.shuffle(others)
    nm = c.get("short") or c["name"]
    return Question(f"estadio_do_clube:{c['qid']}", "clube", f"Qual é a casa {'da' if kit.fem(nm) else 'do'} {nm}?",
                    Opt(c["stadium"]), [Opt(o) for o in others[:3]], [("crest", c["crest"])],
                    context=f"{Art(nm)} {nm} e sua torcida.", claim=lambda x: f"O time manda seus jogos no {x.label}.",
                    short=lambda x: f"CASA: {x.label.upper()}")


TEMPLATES = [q_campeao, q_vice, q_adversario, q_placar, q_estadio_final, q_primeiro_titulo, q_quantos_titulos,
             q_artilheiro, q_sede_copa, q_nunca_ganhou, q_gols_selecao, q_jogos_selecao, q_primeiro_clube,
             q_depois_de, q_premio_ano, q_premio_quem, q_nunca_jogou_no, q_capacidade, q_inauguracao, q_fundacao,
             q_estadio_do_clube]


def pick(rng: random.Random, fresh: Callable[[str], bool], need_claim: bool = False, tries: int = 200) -> Question | None:
    """Sorteia um modelo e uma entidade, ate achar uma pergunta inedita e completa."""
    for _ in range(tries):
        try:
            q = rng.choice(TEMPLATES)(rng)
        except (KeyError, IndexError, ValueError, TypeError):
            continue
        if q and len(q.distractors) >= 3 and fresh(q.key) and (q.claim or not need_claim) \
                and len({o.label for o in [q.answer] + q.distractors[:3]}) == 4:
            return q
    return None
