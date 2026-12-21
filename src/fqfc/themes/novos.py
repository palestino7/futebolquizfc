"""Temas novos (pedido de 21/12): que final foi essa, que ano foi esse, quem jogou mais, que time e esse,
que estadio e esse, em que time ele nunca jogou, verdade ou mentira, em que time eles jogaram juntos e
pergunta de craque (banco de perguntas). Todos ilustrados com imagens reais (tacas, escudos, bandeiras, fotos).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from PIL import Image, ImageDraw

from fqfc import art
from fqfc.awards import AWARD_NAMES
from fqfc.bank import NOW, Opt, Question, de, pname
from fqfc.data import BASE, T_ART, T_NAMES
from fqfc.render import (ACCENT, INK, WHITE, W, Reel, Step, clamp01, ease, ease_back, font, glossy_qmark, put,
                         put_text, scaled, shadowed, text_img)
from fqfc.themes import kit

HASHTAGS = ["#futebol", "#quizdefutebol", "#futebolbrasileiro", "#desafio", "#futebolraiz"]
ORD = {1: "primeiro", 2: "segundo", 3: "terceiro", 4: "quarto", 5: "quinto", 6: "sexto", 7: "sétimo", 8: "oitavo",
       9: "nono", 10: "décimo", 11: "décimo primeiro", 12: "décimo segundo", 13: "décimo terceiro",
       14: "décimo quarto", 15: "décimo quinto"}


def a_(name: str) -> str:
    return "a" if kit.fem(name) else "o"


# ------------------------------------------------------------------ imagens
def vis(kind: str, url: str, w: int, h: int) -> Image.Image:
    if kind == "crest":
        return art.logo(kit.image(url, 512), min(w, h))
    if kind == "flag":
        return art.flag_card(kit.image(url, 900), min(w, int(h * 1.5)))
    if kind == "stadium":
        return art.card(kit.image(url, 1600), w, h)
    return art.card(kit.image(url, 960), w, h)  # photo / trophy


def row(ims: list[Image.Image], gap: int = 40, sep: str | None = None) -> Image.Image:
    parts: list[Image.Image] = []
    for k, im in enumerate(ims):
        if k and sep:
            parts.append(text_img(sep, "Black", 90, ACCENT))
        parts.append(im)
    w = sum(p.width for p in parts) + gap * (len(parts) - 1)
    h = max(p.height for p in parts)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    x = 0
    for p in parts:
        out.alpha_composite(p, (x, (h - p.height) // 2))
        x += p.width + gap
    return out


def big_text(s: str, size: int = 230, fill=ACCENT) -> Image.Image:
    return shadowed(text_img(s, "Black", size, fill, max_w=980), 0.35, 10, 14)


def wrap(text: str, size: int, max_w: int, weight: str = "ExtraBold") -> list[str]:
    f = font(weight, size)
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if probe.textlength(t, font=f) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = word
    return lines + [cur] if cur else lines


def chip(letter: str, opt: Opt, width: int = 860, height: int = 104) -> Image.Image:
    """Alternativa: letra + (escudo/bandeira/foto) + texto."""
    im = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, width - 1, height - 1), radius=height // 2, fill=(255, 255, 255, 246))
    r = height // 2 - 11
    d.ellipse((11, 11, 11 + 2 * r, 11 + 2 * r), fill=INK + (255,))
    lt = text_img(letter, "Black", 52, WHITE)
    im.alpha_composite(lt, (11 + r - lt.width // 2, height // 2 - lt.height // 2))
    x = 11 + 2 * r + 22
    if opt.kind and opt.url:
        try:
            if opt.kind == "photo":
                ic = art.card(kit.image(opt.url), height - 18, height - 18, radius=(height - 18) // 2)
            elif opt.kind == "flag":
                ic = art.flag_card(kit.image(opt.url, 900), int((height - 26) * 1.5))
            else:
                ic = art.logo(kit.image(opt.url, 512), height - 20)
            im.alpha_composite(ic, (x - 6, (height - ic.height) // 2))
            x += ic.width + 8
        except Exception:  # noqa: BLE001 - sem a imagem, fica so o texto
            pass
    tx = text_img(opt.label, "ExtraBold", 50, INK, max_w=width - x - 34)
    im.alpha_composite(tx, (x, height // 2 - tx.height // 2))
    return shadowed(im, strength=0.3, offset=8, blur=12)


@dataclass
class F:
    """Um fato narrado: frase, imagem do fato, legenda e sublegenda."""
    say: str
    visual: Image.Image | None
    caption: str
    sub: str = ""


def pop(lt: float) -> tuple[float, float]:
    return 1.14 - 0.14 * ease_back(lt / 0.45), ease(lt / 0.28)


def facts_reel(title: tuple[str, str], intro_say: str, facts: list[F], climax_say: str, climax_text: str, seed: int,
               hero: Image.Image | None = None) -> Reel:
    """Sequencia de fatos. Com 'hero' (escudo/estadio misterioso): ele fica no alto e os fatos aparecem embaixo."""

    def draw_hero(img: Image.Image, t: float) -> None:
        put(img, scaled(hero, 1 + 0.012 * math.sin(t * 2.2)), W / 2, 700)

    def make(i: int):
        f = facts[i]

        def draw(img: Image.Image, lt: float, dur: float) -> None:
            s, a = pop(lt)
            if hero is not None:
                draw_hero(img, lt + i * 3)
                if f.visual is not None:
                    put(img, scaled(f.visual, s), W / 2, 1075, alpha=a)
                cy, sy, size = 1280, 1350, 58
            else:
                if f.visual is not None:
                    put(img, scaled(f.visual, s * (1 + 0.025 * clamp01(lt / max(dur, 0.5)))), W / 2, 820, alpha=a)
                cy, sy, size = 1265, 1342, 64
            q = ease((lt - 0.12) / 0.32)
            put_text(img, f.caption, cy + (1 - q) * 26, "Black", size, WHITE, alpha=q, max_w=980)
            if f.sub:
                put_text(img, f.sub, sy + (1 - q) * 26, "ExtraBold", 40, ACCENT, alpha=q, max_w=960)
        return draw

    climax = None
    if hero is not None:
        def climax(img: Image.Image, tc: float) -> None:
            e = ease(tc / 0.6)
            pul = 1 + 0.02 * math.sin(max(0.0, tc - 0.6) * 6)
            put(img, scaled(hero, (1 + 0.32 * e) * pul), W / 2, 700 + 150 * e)
            a = ease((tc - 0.45) / 0.35)
            put_text(img, climax_text, 1330 + (1 - a) * 14, "Black", 80, ACCENT, alpha=a)

    return Reel(title=title, intro_say=intro_say, seed=seed, steps=[Step(f.say, make(i)) for i, f in enumerate(facts)],
                climax_say=climax_say, climax_text=climax_text, climax_draw=climax)


def years_reject(y: int) -> list[str]:
    return [str(v) for v in range(y - 30, y + 31) if v != y]


# ================================================================== QUE FINAL FOI ESSA?
def que_final(e: dict, seed: int) -> kit.Quiz | None:
    t, y, f = e["t"], e["year"], e.get("final")
    tr = BASE.trophy(t)
    if not f or not tr:
        return None
    c1, c2, champ = f["team1"], f["team2"], e["champion"]
    nat = t == "copa_do_mundo"

    def emblem(c: dict, box: int) -> Image.Image | None:
        url = BASE.flag(c["name"]) if nat else c.get("crest")
        if not url:
            return None
        return vis("flag" if nat else "crest", url, box, box)

    e1, e2, ec = emblem(c1, 300), emblem(c2, 300), emblem(champ, 420)
    if not (e1 and e2 and ec):
        return None
    T = T_NAMES[t]
    sel = "a seleção d" if nat else ""
    facts = [F(f"Uma final {de(t)} {T}.", vis("trophy", tr["url"], 420, 540), T.upper(), "UMA FINAL HISTÓRICA"),
             F(f"De um lado, {sel}{a_(c1['name'])} {c1['name']}. Do outro, {sel}{a_(c2['name'])} {c2['name']}.",
               row([e1, e2], 30, "x"), f"{c1['name']} x {c2['name']}".upper())]
    if f.get("single"):
        s1, s2 = f["score1"], f["score2"]
        if f.get("penalties"):
            say, sub = f"Empate em {s1} a {s2}, e decisão nos pênaltis.", f"PÊNALTIS: {f['penalties']}"
        else:
            say = f"Terminou {s1} a {s2}" + (", na prorrogação." if f.get("extra_time") else ".")
            sub = "NA PRORROGAÇÃO" if f.get("extra_time") else ""
        facts.append(F(say, big_text(f"{s1} x {s2}"), "PLACAR DA FINAL", sub))
    v = BASE.extras.get("venues", {}).get((f.get("stadium") or {}).get("qid", ""))
    if v and v.get("photo"):
        where = f", em {v['city']}" if v.get("city") else ""
        facts.append(F(f"O jogo foi no {v['name']}{where}.", vis("stadium", v["photo"]["url"], 820, 520),
                       v["name"].upper(), (v.get("city") or "").upper()))
    n = e.get("count")
    facts.append(F(f"E {sel}{a_(champ['name'])} {champ['name']} ficou com a taça" +
                   (f": o {ORD[n]} título." if n in ORD and n > 1 else "."), ec, f"CAMPEÃO: {champ['name']}".upper(),
                   f"{n}º TÍTULO" if n and n > 1 else ""))
    reel = facts_reel(("QUE FINAL", "FOI ESSA?"), "Que final foi essa?", facts, "E aí... em que ano foi essa final?",
                      "EM QUE ANO FOI?", seed)
    credits = [f"📷 Taça: {tr['credit']}"] + ([f"📷 Estádio: {v['photo']['credit']}"] if v and v.get("photo") else [])
    return kit.Quiz("que_final", reel, f"Que final foi essa? 🏆 {T}: em que ano?", str(y), [str(y)], f"final:{t}:{y}",
                    credits, HASHTAGS, "medio", rejects=years_reject(y))


# ================================================================== QUE ANO FOI ESSE?
def que_ano(y: int, seed: int) -> kit.Quiz | None:
    events: list[F] = []
    credits: list[str] = []
    order = ["copa_do_brasil", "brasileirao", "libertadores", "champions", "copa_do_mundo"]
    for t in order:
        e = BASE.ed(t, y)
        tr = BASE.trophy(t)
        if not e or not tr:
            continue
        c = e["champion"]
        nat = t == "copa_do_mundo"
        url = BASE.flag(c["name"]) if nat else c.get("crest")
        if not url:
            continue
        im = row([vis("trophy", tr["url"], 260, 340), vis("flag" if nat else "crest", url, 300, 300)], 50)
        T = T_NAMES[t]
        who = f"a seleção d{a_(c['name'])} {c['name']}" if nat else f"{a_(c['name'])} {c['name']}"
        events.append(F(f"N{T_ART[t]} {T}, o campeão foi {who}.", im, f"{T}: {c['name']}".upper()))
        credits.append(f"📷 Taça ({T}): {tr['credit']}")
    for award in ("ballon",):
        q = BASE.award_winners(award).get(y)
        p = BASE.players.get(q or "")
        if p and p.get("photo"):
            events.append(F(f"E a {AWARD_NAMES[award]} foi para {pname(p)}.", vis("photo", p["photo"]["url"], 400, 500),
                            f"{AWARD_NAMES[award]}: {pname(p)}".upper()))
            credits.append(f"📷 {pname(p)}: {p['photo']['credit']}")
    if len(events) < 3:
        return None
    events = events[:4]
    reel = facts_reel(("QUE ANO", "FOI ESSE?"), "Que ano foi esse?", events, "E aí... que ano foi esse?",
                      "QUE ANO FOI ESSE?", seed)
    return kit.Quiz("que_ano", reel, "Que ano foi esse? 📅 Todos esses títulos aconteceram no mesmo ano.", str(y),
                    [str(y)], f"ano:{y}", credits, HASHTAGS, "medio", rejects=years_reject(y))


# ================================================================== QUEM JOGOU MAIS?
def stats_of(p: dict) -> dict[str, int | None]:
    nat = p.get("national") or {}
    clubs = {c["qid"] for c in p["clubs"]}
    return {"JOGOS PELA SELEÇÃO": nat.get("caps"), "GOLS PELA SELEÇÃO": nat.get("goals"),
            "BOLAS DE OURO": len(BASE.awards_of(p["qid"], "ballon")),
            "MELHOR DO MUNDO FIFA": len(BASE.awards_of(p["qid"], "fifa")), "CLUBES NA CARREIRA": len(clubs)}


def quem_jogou_mais(a: dict, b: dict, seed: int) -> kit.Quiz | None:
    if not (a.get("photo") and b.get("photo")):
        return None
    sa, sb = stats_of(a), stats_of(b)
    rows = [(k, sa[k], sb[k]) for k in sa if sa[k] is not None and sb[k] is not None]
    rows = [r for r in rows if not (r[0] in ("BOLAS DE OURO", "MELHOR DO MUNDO FIFA") and r[1] == r[2] == 0)]
    if len(rows) < 3:
        return None
    rows = rows[:4]
    na, nb = pname(a), pname(b)
    ca, cb = vis("photo", a["photo"]["url"], 400, 500), vis("photo", b["photo"]["url"], 400, 500)
    qm = glossy_qmark(170)
    y0 = 1120

    def scene(img: Image.Image, t_a: float, t_b: float, n_rows: int, t_row: float, tc: float = -1) -> None:
        s, al = pop(t_a)
        put(img, scaled(ca, s), 265, 700, alpha=al)
        put_text(img, na.upper(), 990, "Black", 52, WHITE, alpha=al, cx=265, max_w=460)
        s, al = pop(t_b)
        put(img, scaled(cb, s), 815, 700, alpha=al)
        put_text(img, nb.upper(), 990, "Black", 52, WHITE, alpha=al, cx=815, max_w=460)
        for k in range(n_rows):
            lab, va, vb = rows[k]
            q = 1.0 if k < n_rows - 1 else ease(t_row / 0.35)
            yy = y0 + k * 92
            put_text(img, lab, yy - 30, "ExtraBold", 30, (200, 230, 212), alpha=q)
            ga, gb = va > vb, vb > va
            put_text(img, str(va), yy + 14, "Black", 62, ACCENT if ga else WHITE, alpha=q, cx=265)
            put_text(img, str(vb), yy + 14, "Black", 62, ACCENT if gb else WHITE, alpha=q, cx=815)
        if tc >= 0:
            s2 = (1.4 - 0.4 * ease_back((tc - 0.1) / 0.5)) * (1 + 0.03 * math.sin(tc * 6))
            put(img, scaled(qm, s2), W / 2, 700, alpha=clamp01((tc - 0.1) / 0.2))

    def say_row(lab: str, va: int, vb: int) -> str:
        nome = lab.lower().replace("seleção", "seleção")
        return f"{nome[0].upper() + nome[1:]}: {na}, {va}. {nb}, {vb}."

    steps = [Step(f"De um lado, {na}.", lambda img, lt, d: scene(img, lt, -9, 0, 0)),
             Step(f"Do outro, {nb}.", lambda img, lt, d: scene(img, 9, lt, 0, 0))]
    for k, (lab, va, vb) in enumerate(rows):
        steps.append(Step(say_row(lab, va, vb), lambda img, lt, d, k=k: scene(img, 9, 9, k + 1, lt)))
    reel = Reel(title=("QUEM JOGOU", "MAIS?"), intro_say="Quem jogou mais?", seed=seed, steps=steps,
                climax_say="E aí... quem jogou mais?", climax_text="",
                climax_draw=lambda img, tc: scene(img, 9, 9, len(rows), 9, tc))
    credits = [f"📷 {na}: {a['photo']['credit']}", f"📷 {nb}: {b['photo']['credit']}"]
    return kit.Quiz("quem_jogou_mais", reel, f"{na} ou {nb}: quem jogou mais? ⚖️", "", [],
                    f"duelo:{min(a['qid'], b['qid'])}:{max(a['qid'], b['qid'])}", credits, HASHTAGS, "debate")


# ================================================================== QUE TIME E ESSE?
def que_time(club: dict, seed: int) -> kit.Quiz | None:
    q = club["qid"]
    nm = club.get("short") or club["name"]
    facts: list[F] = []
    credits: list[str] = []
    if club.get("founded"):
        facts.append(F(f"Foi fundado em {club['founded']}.", big_text(str(club["founded"]), 150), "ANO DE FUNDAÇÃO"))
    if club.get("country") and BASE.flag(club["country"]):
        facts.append(F(f"É um clube {_do(club['country'])}.", vis("flag", BASE.flag(club["country"]), 300, 200),
                       club["country"].upper()))
    names = " ".join(kit.norm(x) for x in [nm, club["name"], *club.get("aliases", [])])
    if club.get("city") and kit.norm(club["city"]) not in names:
        facts.append(F(f"A sede fica em {club['city']}.", None, club["city"].upper(), "CIDADE"))
    for t in ("libertadores", "champions", "copa_do_brasil", "brasileirao"):
        ys = BASE.titles_of(q, t)
        tr = BASE.trophy(t)
        if not ys or not tr:
            continue
        T = T_NAMES[t]
        if BASE.complete(t, NOW - 1) and t != "brasileirao":
            say = f"Já ganhou {T_ART[t]} {T} {len(ys)} {'vez' if len(ys) == 1 else 'vezes'}."
            cap = f"{len(ys)}x {T}".upper()
        else:
            say = f"Foi campeão {de(t)} {T} em {ys[-1]}."
            cap = f"{T}: {ys[-1]}".upper()
        sub = ", ".join(map(str, ys[-4:])) if len(ys) <= 4 else f"ÚLTIMO: {ys[-1]}"
        facts.append(F(say, vis("trophy", tr["url"], 240, 300), cap, sub))
        credits.append(f"📷 Taça ({T}): {tr['credit']}")
    st = club.get("stadium")
    if st and not any(kit.norm(x) in kit.norm(st) for x in [nm] if len(x) >= 4):
        facts.append(F(f"Manda seus jogos no {st}.", None, st.upper(), "ESTÁDIO"))
    idols = sorted((p for p in BASE.players_at(q) if p.get("photo")), key=lambda p: -p.get("fame", 0))[:2]
    if len(idols) == 2:
        facts.append(F(f"E já teve craques como {pname(idols[0])} e {pname(idols[1])}.",
                       row([vis("photo", p["photo"]["url"], 230, 290) for p in idols], 30),
                       f"{pname(idols[0])} E {pname(idols[1])}".upper(), "JÁ JOGARAM LÁ"))
        credits += [f"📷 {pname(p)}: {p['photo']['credit']}" for p in idols]
    if len(facts) < 4:
        return None
    facts = facts[:6]
    reel = facts_reel(("QUE TIME", "É ESSE?"), "Que time é esse?", facts, "E aí... que time é esse?",
                      "QUE TIME É ESSE?", seed, hero=art.mystery_shield(400))
    accepts = sorted({nm, club["name"], *club.get("aliases", [])})
    return kit.Quiz("que_time", reel, "Que time é esse? 🛡️ As pistas vão aparecendo no vídeo.", nm, accepts,
                    f"time:{q}", credits, HASHTAGS, "medio")


def _do(country: str) -> str:
    from fqfc.themes.lugares import artigo

    return {"o": "do", "os": "dos", "a": "da"}[artigo(country)] + " " + country


# ================================================================== QUE ESTADIO E ESSE?
def que_estadio(st: dict, seed: int) -> kit.Quiz | None:
    q = st["qid"]
    facts: list[F] = []
    credits: list[str] = []
    if st.get("opened"):
        facts.append(F(f"Foi inaugurado em {st['opened']}.", big_text(str(st["opened"]), 150), "INAUGURAÇÃO"))
    if st.get("capacity"):
        mil = round(st["capacity"] / 1000)
        facts.append(F(f"Cabem cerca de {mil} mil torcedores.", big_text(f"{mil} MIL", 130), "CAPACIDADE"))
    if st.get("country") and BASE.flag(st["country"]):
        facts.append(F(f"Fica {_em(st['country'])}.", vis("flag", BASE.flag(st["country"]), 300, 200),
                       st["country"].upper()))
    if st.get("city") and kit.norm(st["city"]) not in " ".join(kit.norm(a) for a in st.get("aliases", [])):
        facts.append(F(f"Na cidade de {st['city']}.", None, st["city"].upper(), "CIDADE"))
    homes = [c for c in BASE.clubs.values() if c.get("stadium_qid") == q and c.get("crest")]
    if homes:
        facts.append(F(f"É a casa {'da' if kit.fem(homes[0].get('short') or homes[0]['name']) else 'do'} "
                       f"{homes[0].get('short') or homes[0]['name']}.", vis("crest", homes[0]["crest"], 260, 260),
                       f"CASA {'DA' if kit.fem(homes[0].get('short') or '') else 'DO'} "
                       f"{(homes[0].get('short') or homes[0]['name']).upper()}"))
    finals = [e for e in BASE.editions if ((e.get("final") or {}).get("stadium") or {}).get("qid") == q]
    if finals:
        e = finals[-1]
        tr = BASE.trophy(e["t"])
        T = T_NAMES[e["t"]]
        facts.append(F(f"Já recebeu {len(finals)} {'final' if len(finals) == 1 else 'finais'}, como a {de(e['t'])} {T} "
                       f"de {e['year']}.", vis("trophy", tr["url"], 240, 300) if tr else None,
                       f"FINAL {de(e['t']).upper()} {T.upper()} {e['year']}"))
        if tr:
            credits.append(f"📷 Taça ({T}): {tr['credit']}")
    if len(facts) < 4:
        return None
    reel = facts_reel(("QUE ESTÁDIO", "É ESSE?"), "Que estádio é esse?", facts[:6], "E aí... que estádio é esse?",
                      "QUE ESTÁDIO É ESSE?", seed, hero=art.mystery_stadium(720))
    return kit.Quiz("que_estadio", reel, "Que estádio é esse? 🏟️ As pistas vão aparecendo no vídeo.", st["name"],
                    st.get("aliases", [st["name"]]), f"estadio:{q}", credits, HASHTAGS, "medio")


def _em(country: str) -> str:
    from fqfc.themes.lugares import em

    return em(country)


# ================================================================== PERGUNTA DE CRAQUE (banco)
def quiz(qn: Question, seed: int) -> kit.Quiz | None:
    rng = random.Random(seed)
    opts = qn.options(rng)
    letters = "ABCD"
    ans = letters[opts.index(qn.answer)]
    header = None
    ims = []
    for kind, url in qn.visuals[:2]:
        try:
            ims.append(vis(kind, url, 300 if len(qn.visuals) > 1 else 420, 300 if len(qn.visuals) > 1 else 360))
        except Exception:  # noqa: BLE001
            pass
    if ims:
        header = row(ims, 40)
    lines = wrap(qn.prompt.upper(), 54, 940, "Black")
    if len(lines) > 3:
        return None
    chips = [chip(letters[k], o, 880, 100) for k, o in enumerate(opts)]
    top = 640 if header is not None else 560
    q_y = (top + header.height // 2 + 70) if header is not None else 640

    def scene(img: Image.Image, t1: float, t2: float, tc: float = -1) -> None:
        s, a = pop(t1)
        if header is not None:
            put(img, scaled(header, s), W / 2, top, alpha=a)
        for k, ln in enumerate(lines):
            qa = ease((t1 - 0.15 - k * 0.08) / 0.3)
            put_text(img, ln, q_y + k * 66 + (1 - qa) * 20, "Black", 54, WHITE, alpha=qa, max_w=980)
        cy0 = max(1160, q_y + len(lines) * 66 + 70)
        for k, c in enumerate(chips):
            ck = ease((t2 - k * 0.18) / 0.32)
            sc = 1 + (0.025 * math.sin(tc * 6 + k * 1.3) if tc >= 0 else 0)
            put(img, scaled(c, sc), W / 2 + 70 * (1 - ck), cy0 + k * 108, alpha=ck)

    spoken = ", ".join(o.label for o in opts[:-1]) + f" ou {opts[-1].label}?"
    reel = Reel(title=("PERGUNTA", "DE CRAQUE"), intro_say="Pergunta de craque!", seed=seed,
                steps=[Step(qn.prompt, lambda img, lt, d: scene(img, lt, -9)),
                       Step(spoken, lambda img, lt, d: scene(img, 9, lt))],
                climax_say="E aí... qual é a resposta?", climax_text="",
                climax_draw=lambda img, tc: scene(img, 9, 9, tc))
    rejects = [letters[k] for k in range(4) if opts[k] is not qn.answer] + [o.label for o in opts if o is not qn.answer]
    return kit.Quiz("quiz", reel, f"{qn.prompt} 🤔", f"{ans} ({qn.answer.label})",
                    [ans, qn.answer.label] + qn.extra_accepts, f"quiz:{qn.key}", qn.credits, HASHTAGS, "medio",
                    rejects=rejects)


# ================================================================== VERDADE OU MENTIRA (banco)
def verdade_mentira(qn: Question, seed: int) -> kit.Quiz | None:
    if not (qn.claim and qn.short):
        return None
    rng = random.Random(seed * 13 + 5)
    truth = rng.random() < 0.5
    used = qn.answer if truth else rng.choice(qn.distractors[:3])
    ims = []
    for kind, url in qn.visuals[:2]:
        try:
            ims.append(vis(kind, url, 340, 420))
        except Exception:  # noqa: BLE001
            pass
    head = row(ims, 40) if ims else big_text("?", 200)
    opt_im = None
    if used.kind and used.url:
        try:
            opt_im = vis(used.kind, used.url, 380, 380)
        except Exception:  # noqa: BLE001
            opt_im = None
    summary = qn.short(used)
    lines = wrap(summary, 50, 880, "Black")[:2]
    card_h = 70 + 62 * len(lines)
    box = Image.new("RGBA", (960, card_h), (0, 0, 0, 0))
    ImageDraw.Draw(box).rounded_rectangle((0, 0, 959, card_h - 1), radius=36, fill=(255, 255, 255, 246))
    for k, ln in enumerate(lines):
        ti = text_img(ln, "Black", 50, INK, max_w=900)
        box.alpha_composite(ti, ((960 - ti.width) // 2, 35 + k * 62))
    stmt = shadowed(box, 0.3, 8, 12)
    from fqfc.render import option_chip

    cv, cm = option_chip("V", "VERDADE", 400, 104), option_chip("M", "MENTIRA", 400, 104)

    def scene(img: Image.Image, t1: float, t2: float, tc: float = -1) -> None:
        s, a = pop(t1)
        cur = head if t2 < 0 or opt_im is None else opt_im
        if t2 >= 0 and opt_im is not None:
            s, a = pop(t2)
        put(img, scaled(cur, s), W / 2, 800, alpha=a)
        if t2 >= 0:
            b = ease(t2 / 0.4)
            put(img, scaled(stmt, 1.1 - 0.1 * ease_back(t2 / 0.5)), W / 2, 1180, alpha=b)
        if tc >= 0:
            ca = ease((tc - 0.25) / 0.35)
            pul = 1 + 0.03 * math.sin(tc * 6)
            yy = 1180 + card_h / 2 + 90
            put(img, scaled(cv, pul), W / 2 - 215, yy + 30 * (1 - ca), alpha=ca)
            put(img, scaled(cm, 2 - pul), W / 2 + 215, yy + 30 * (1 - ca), alpha=ca)

    reel = Reel(title=("VERDADE OU", "MENTIRA?"), intro_say="Verdade ou mentira?", seed=seed,
                steps=[Step(qn.context, lambda img, lt, d: scene(img, lt, -9)),
                       Step(qn.claim(used), lambda img, lt, d: scene(img, 9, lt))],
                climax_say="E aí: verdade ou mentira?", climax_text="",
                climax_draw=lambda img, tc: scene(img, 9, 9, tc))
    ans = "VERDADE" if truth else "MENTIRA"
    return kit.Quiz("verdade_mentira", reel, f"{qn.context} {qn.claim(used)} Verdade ou mentira? 🤔", ans,
                    [ans, "V" if truth else "M"], f"vm:{qn.key}", qn.credits, HASHTAGS, "medio",
                    rejects=["MENTIRA", "M"] if truth else ["VERDADE", "V"])


# ================================================================== EM QUE TIME ELES JOGARAM JUNTOS?
def jogaram_juntos(rng: random.Random, seed: int, fresh) -> kit.Quiz | None:
    by_club: dict[str, list[tuple[dict, dict]]] = {}
    for p in BASE.players.values():
        if not p.get("photo"):
            continue
        for c in p["clubs"]:
            if c.get("crest") and c.get("start"):
                by_club.setdefault(c["qid"], []).append((p, c))
    clubs = [q for q, v in by_club.items() if len({p["qid"] for p, _ in v}) >= 3]
    rng.shuffle(clubs)
    for q in clubs:
        group = by_club[q]
        rng.shuffle(group)
        for i in range(len(group)):
            trio = [group[i]]
            for p, c in group:
                if p["qid"] in {x[0]["qid"] for x in trio}:
                    continue
                cand = trio + [(p, c)]
                lo = max(x[1]["start"] for x in cand)
                hi = min((x[1]["end"] or NOW) for x in cand)
                if hi - lo >= 1:
                    trio = cand
                if len(trio) == 3:
                    break
            if len(trio) < 3:
                continue
            ps = [x[0] for x in trio]
            key = "juntos:" + q + ":" + ":".join(sorted(p["qid"] for p in ps))
            if not fresh(key):
                continue
            common = set.intersection(*[{c["qid"] for c in p["clubs"]} | set(p.get("p54") or []) for p in ps])
            club = trio[0][1]
            # distratores: clubes de 1 ou 2 deles (pegadinha) e grandes clubes
            tricky = [c for p in ps for c in p["clubs"] if c["qid"] not in common and c.get("crest")]
            tricky = list({c["qid"]: c for c in tricky}.values())
            rng.shuffle(tricky)
            ds = [Opt(c["name"], "crest", c["crest"]) for c in tricky[:3]]
            if len(ds) < 3:
                continue
            ans = Opt(club["name"], "crest", club["crest"])
            opts = [ans] + ds
            rng.shuffle(opts)
            return _juntos_reel(ps, opts, ans, key, seed)
    return None


def _juntos_reel(ps: list[dict], opts: list[Opt], ans: Opt, key: str, seed: int) -> kit.Quiz:
    letters = "ABCD"
    cards = [vis("photo", p["photo"]["url"], 300, 380) for p in ps]
    xs = [190, 540, 890]
    crests = [art.logo(kit.image(o.url, 512), 170) for o in opts]
    cx = [W / 2 + (k - 1.5) * 245 for k in range(4)]
    names = [pname(p) for p in ps]

    def scene(img: Image.Image, tp: list[float], t_opts: float, tc: float = -1) -> None:
        for k in range(3):
            s, a = pop(tp[k])
            put(img, scaled(cards[k], s), xs[k], 700, alpha=a)
            put_text(img, names[k].upper(), 925, "Black", 40, WHITE, alpha=a, cx=xs[k], max_w=330)
        for k in range(4):
            ak = ease((t_opts - k * 0.25) / 0.35)
            sc = (1.25 - 0.25 * ease_back((t_opts - k * 0.25) / 0.5)) * (1 + (0.05 * math.sin(tc * 6 + k) if tc >= 0
                                                                              else 0))
            put(img, scaled(crests[k], sc), cx[k], 1130, alpha=ak)
            put_text(img, letters[k], 1260, "Black", 54, ACCENT, alpha=ak, cx=cx[k])
        if tc >= 0:
            a = ease((tc - 0.3) / 0.35)
            put_text(img, "A, B, C OU D?", 1360 + (1 - a) * 14, "Black", 72, ACCENT, alpha=a)

    reel = Reel(title=("EM QUE TIME ELES", "JOGARAM JUNTOS?"), intro_say="Em que time eles jogaram juntos?", seed=seed,
                steps=[Step(f"{names[0]}...", lambda img, lt, d: scene(img, [lt, -9, -9], -9)),
                       Step(f"{names[1]}...", lambda img, lt, d: scene(img, [9, lt, -9], -9)),
                       Step(f"e {names[2]}.", lambda img, lt, d: scene(img, [9, 9, lt], -9)),
                       Step("Os três já foram companheiros de time. Mas em qual clube?",
                            lambda img, lt, d: scene(img, [9, 9, 9], lt))],
                climax_say="A, B, C ou D?", climax_text="A, B, C OU D?",
                climax_draw=lambda img, tc: scene(img, [9, 9, 9], 9, tc))
    a = letters[opts.index(ans)]
    credits = [f"📷 {pname(p)}: {p['photo']['credit']}" for p in ps]
    return kit.Quiz("jogaram_juntos", reel, f"{names[0]}, {names[1]} e {names[2]} jogaram juntos. Em qual time? 🤝",
                    f"{a} ({ans.label})", [a, ans.label], key, credits, HASHTAGS, "medio",
                    rejects=[letters[k] for k in range(4) if opts[k] is not ans] + [o.label for o in opts if o is not ans])
