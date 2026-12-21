"""Temas de estadio, clube e Copa: que estadio e esse, escudo escondido, ano de fundacao, que Copa foi essa."""

from __future__ import annotations

import math
import random

from PIL import Image, ImageDraw

from fqfc import places
from fqfc.render import (ACCENT, WHITE, W, Reel, Step, clamp01, ease, ease_back, glossy_qmark, option_chip, put,
                         put_text, rounded, scaled, shadowed, shine)
from fqfc.themes import kit

FLAGS: dict[str, str] = {}  # pais -> url da bandeira (preenchido a partir de data/cups.json)
HASHTAGS = ["#futebol", "#quizdefutebol", "#futebolbrasileiro", "#desafio", "#futebolraiz"]
ART = {"Brasil": "o", "Uruguai": "o", "Chile": "o", "México": "o", "Catar": "o", "Japão": "o",
       "Estados Unidos": "os"}  # o resto e feminino (a Italia, a Franca...)


def artigo(pais: str) -> str:
    return ART.get(pais, "a")


def em(pais: str) -> str:
    if pais == "Coreia do Sul e Japão":
        return "na Coreia do Sul e no Japão"
    a = artigo(pais)
    return {"o": "no", "os": "nos", "a": "na"}[a] + " " + pais


def punch(t: float) -> float:
    return 1.12 - 0.12 * ease_back(t / 0.5)


def zoomed(photo: Image.Image, w: int, h: int, zoom: float, fx: float = 0.5, fy: float = 0.5) -> Image.Image:
    """Recorte w:h com zoom (zoom=1: foto inteira enquadrada) centrado em (fx, fy) da foto."""
    pw, ph = photo.size
    r = w / h
    cw, ch = (pw, pw / r) if pw / ph < r else (ph * r, ph)
    cw, ch = cw / zoom, ch / zoom
    cx = min(max(fx * pw, cw / 2), pw - cw / 2)
    cy = min(max(fy * ph, ch / 2), ph - ch / 2)
    box = (int(cx - cw / 2), int(cy - ch / 2), int(cx + cw / 2), int(cy + ch / 2))
    return photo.crop(box).resize((w, h), Image.BILINEAR)


# ================================================================== 7. QUE ESTADIO E ESSE?
def estadio(st: dict, seed: int) -> kit.Quiz | None:
    got = kit.image(st["photo"]["url"], 1600)
    clues = []
    if st.get("opened"):
        clues.append((f"Foi inaugurado em {st['opened']}.", f"INAUGURADO EM {st['opened']}"))
    if st.get("capacity"):
        mil = round(st["capacity"] / 1000)
        clues.append((f"Cabem cerca de {mil} mil torcedores.", f"{mil} MIL LUGARES"))
    if st.get("country"):
        clues.append((f"Fica {em(st['country'])}.", st["country"].upper()))
    if len(clues) < 2:
        return None
    photo = got.convert("RGB")
    rng = random.Random(seed)
    fx, fy = rng.uniform(0.35, 0.65), rng.uniform(0.4, 0.6)
    zooms = [3.2, 2.2, 1.5, 1.0][-len(clues) - 1:]
    cw, ch = 960, 680

    def card(z: float) -> Image.Image:
        return shadowed(rounded(zoomed(photo, cw, ch, z, fx, fy), 40), 0.45, 18, 22)

    def make_draw(i: int):
        def draw(img: Image.Image, lt: float, dur: float) -> None:
            z0 = zooms[i - 1] if i else zooms[0] * 1.15
            z = z0 + (zooms[i] - z0) * ease((lt - 0.05) / 0.9)
            put(img, card(z), W / 2, 880)
            q = ease((lt - 0.15) / 0.35)
            put_text(img, clues[i][1], 1345 + (1 - q) * 30, "Black", 76, WHITE, alpha=q)
        return draw

    def climax(img: Image.Image, tc: float) -> None:
        z = zooms[-2] + (1.0 - zooms[-2]) * ease(tc / 0.8)
        put(img, card(z), W / 2, 880)
        a = ease((tc - 0.5) / 0.35)
        put_text(img, "QUE ESTÁDIO É ESSE?", 1345 + (1 - a) * 14, "Black", 78, ACCENT, alpha=a)

    reel = Reel(title=("QUE ESTÁDIO", "É ESSE?"), intro_say="Que estádio é esse?", seed=seed,
                steps=[Step(c[0], make_draw(i)) for i, c in enumerate(clues)],
                climax_say="E aí... que estádio é esse?", climax_text="QUE ESTÁDIO É ESSE?", climax_draw=climax)
    return kit.Quiz("estadio", reel, "Que estádio é esse? 🏟️ A câmera vai se afastando a cada pista.", st["name"],
                    st["aliases"], f"estadio:{st['qid']}", [f"📷 {st['photo']['credit']}"], HASHTAGS, "medio")


# ================================================================== 8. ESCUDO ESCONDIDO
def escudo_escondido(club: dict, seed: int) -> kit.Quiz | None:
    clues = [(f"Foi fundado em {club['founded']}.", f"FUNDADO EM {club['founded']}")]
    if club.get("country"):
        clues.append((f"É {'do' if artigo(club['country']) == 'o' else 'da'} {club['country']}.",
                      club["country"].upper()))
    names = " | ".join(kit.norm(n) for n in [club["name"], *club["aliases"]])

    def gives_away(x: str) -> bool:  # pista que ja contem o nome do time (ex.: Sao Paulo, cidade de Sao Paulo)
        return kit.norm(x) in names or any(kit.norm(n) in kit.norm(x) for n in club["aliases"] if len(n) >= 4)

    if club.get("city") and "(" not in club["city"] and not gives_away(club["city"]):
        clues.append((f"A sede fica em {club['city']}.", club["city"].upper()))
    st = club.get("stadium")
    if st and "(" not in st and len(st) <= 24 and not gives_away(st):
        clues.append((f"Manda seus jogos no {st}.", st.upper()))
    clues = clues[:3]
    if len(clues) < 2:
        return None
    cr = kit.crest(club["crest"], 560)
    hero = shadowed(cr)
    n = 4
    tw, th = cr.width / n, cr.height / n
    order = list(range(n * n))
    random.Random(seed).shuffle(order)
    per = [4, 4, 3][: len(clues)]
    removed_at = []  # (passo, indice do quadrado)
    k = 0
    for i, cnt in enumerate(per):
        for _ in range(cnt):
            removed_at.append((i, order[k]))
            k += 1

    def tiles(img: Image.Image, step: int, lt: float, cx: float, cy: float, s: float) -> None:
        d = ImageDraw.Draw(img)
        gone = {idx: (st, j) for j, (st, idx) in enumerate(removed_at)}
        x0 = cx - (cr.width / 2) * s
        y0 = cy - (cr.height / 2) * s
        for idx in range(n * n):
            a = 1.0
            if idx in gone:
                st_, j = gone[idx]
                if st_ < step:
                    continue
                if st_ == step:
                    jj = [jx for jx, (sx, _) in enumerate(removed_at) if sx == step].index(j)
                    a = 1 - ease((lt - 0.3 - jj * 0.18) / 0.3)
                    if a <= 0:
                        continue
            r_, c_ = divmod(idx, n)
            x, y = x0 + c_ * tw * s, y0 + r_ * th * s
            col = (18, 92, 60, int(255 * a))
            ov = Image.new("RGBA", (int(tw * s) + 2, int(th * s) + 2), col)
            ImageDraw.Draw(ov).rectangle((0, 0, ov.width - 1, ov.height - 1), outline=(255, 255, 255, int(60 * a)),
                                         width=3)
            img.alpha_composite(ov, (int(x), int(y)))
        del d

    def make_draw(i: int):
        def draw(img: Image.Image, lt: float, dur: float) -> None:
            s = punch(lt) if i == 0 else 1.0
            put(img, scaled(hero, s), W / 2, 880)
            tiles(img, i, lt, W / 2, 880, s)
            q = ease((lt - 0.15) / 0.35)
            put_text(img, clues[i][1], 1345 + (1 - q) * 30, "Black", 74, WHITE, alpha=q)
        return draw

    def climax(img: Image.Image, tc: float) -> None:
        put(img, scaled(hero, 1 + 0.015 * math.sin(tc * 5)), W / 2, 880)
        tiles(img, len(clues), 0, W / 2, 880, 1 + 0.015 * math.sin(tc * 5))
        a = ease((tc - 0.4) / 0.35)
        put_text(img, "QUE TIME É ESSE?", 1345 + (1 - a) * 14, "Black", 84, ACCENT, alpha=a)

    reel = Reel(title=("QUE TIME", "É ESSE?"), intro_say="Que time é esse?", seed=seed,
                steps=[Step(c[0], make_draw(i)) for i, c in enumerate(clues)],
                climax_say="E aí... que time é esse?", climax_text="QUE TIME É ESSE?", climax_draw=climax)
    return kit.Quiz("escudo_escondido", reel, "Que time é esse? 🛡️ O escudo vai aparecendo a cada pista.",
                    club["name"], club["aliases"], f"escudo:{club['qid']}", [], HASHTAGS, "medio")


# ================================================================== 9. ANO DE FUNDACAO
def fundacao(club: dict, seed: int) -> kit.Quiz | None:
    rng = random.Random(seed)
    y = club["founded"]
    opts = {y}
    while len(opts) < 3:
        cand = y + rng.choice([-1, 1]) * rng.randint(4, 22)
        if 1857 <= cand <= 2010:
            opts.add(cand)
    opts = sorted(opts)
    letters = "ABC"
    ans = letters[opts.index(y)]
    name = club.get("short") or (min(club["aliases"], key=len) if club["aliases"] else club["name"])
    hero = shadowed(kit.crest(club["crest"], 420))
    chips = [option_chip(letters[k], str(opts[k]), 620, 100) for k in range(3)]

    def scene(img: Image.Image, t: float, t2: float, tc: float = -1) -> None:
        hs = punch(t)
        if 0.35 <= t <= 1.15:
            put(img, scaled(shine(hero, (t - 0.35) / 0.8), hs), W / 2, 760)
        else:
            put(img, scaled(hero, hs), W / 2, 760)
        put_text(img, name.upper(), 1040, "Black", 70, WHITE)
        for k in range(3):
            ak = ease((t2 - k * 0.25) / 0.35)
            s_ = 1 + (0.03 * math.sin(tc * 6 + k * 1.3) if tc >= 0 else 0)
            put(img, scaled(chips[k], s_), W / 2 + 60 * (1 - ak), 1170 + k * 112, alpha=ak)

    sayy = [kit.year_words(o) for o in opts]
    reel = Reel(title=("EM QUE ANO FOI", "FUNDADO?"), intro_say="Em que ano ele foi fundado?", seed=seed,
                steps=[Step(f"Esse é o {name}.", lambda img, lt, d: scene(img, lt, -9)),
                       Step("Foi fundado em qual desses anos?", lambda img, lt, d: scene(img, 9, lt))],
                climax_say=f"{sayy[0]}, {sayy[1]} ou {sayy[2]}?", climax_text="",
                climax_draw=lambda img, tc: scene(img, 9, 9, tc))
    return kit.Quiz("fundacao", reel, f"Em que ano o {name} foi fundado? 📅", f"{ans} ({y})", [ans, str(y)],
                    f"fundacao:{club['qid']}", [], HASHTAGS, "medio",
                    rejects=[letters[k] for k in range(3) if opts[k] != y] + [str(o) for o in opts if o != y])


# ================================================================== 10. QUE COPA FOI ESSA?
def copa(cup: dict, seed: int, stadium_photo: tuple[Image.Image, str] | None,
         scorer_photo: tuple[Image.Image, str] | None) -> kit.Quiz | None:
    def flag(country: str) -> Image.Image | None:
        parts = country.split(" e ")
        ims = []
        for c in parts:
            f = places.FLAG_FILE.get(c)
            url = FLAGS.get(c)
            got = (kit.image(url, 900), "") if url else (kit.commons(f, 900) if f else None)
            if not got:
                return None
            w_ = 560 if len(parts) == 1 else 400
            ims.append(shadowed(rounded(got[0].convert("RGB").resize((w_, int(w_ / 1.5))), 28), 0.4, 14, 18))
        if len(ims) == 1:
            return ims[0]
        out = Image.new("RGBA", (sum(i.width for i in ims) - 40, max(i.height for i in ims)), (0, 0, 0, 0))
        x = 0
        for i in ims:
            out.alpha_composite(i, (x, 0))
            x += i.width - 40
        return out

    flags = {c: flag(c) for c in {cup["host"], cup["champion"]}}
    if not all(flags.values()):
        return None
    steps_data: list[tuple[str, str, Image.Image | None]] = []
    credits = []
    if cup.get("scorer"):  # da pista mais dificil para a mais facil
        nm, g = cup["scorer"]
        card = None
        if scorer_photo:
            from fqfc.render import photo_card
            card = photo_card(scorer_photo[0], 460, 580)
            credits.append(f"📷 {nm}: {scorer_photo[1]}")
        steps_data.append((f"O artilheiro foi {nm}, com {g} gols.", f"ARTILHEIRO: {nm.upper()}", card))
    if stadium_photo:
        im = stadium_photo[0].convert("RGB")
        card = shadowed(rounded(zoomed(im, 900, 600, 1.0), 40), 0.45, 18, 22)
        steps_data.append((f"A final foi no {cup['final_pt']}.", cup["final_pt"].upper(), card))
        credits.append(f"📷 {cup['final_pt']}: {stadium_photo[1]}")
    champ = cup["champion"]
    if artigo(champ) == "o":
        steps_data.append((f"O campeão foi o {champ}.", f"CAMPEÃO: {champ.upper()}", flags[champ]))
    else:
        steps_data.append((f"A campeã foi a {champ}.", f"CAMPEÃ: {champ.upper()}", flags[champ]))
    steps_data.append((f"E a Copa foi disputada {em(cup['host'])}.", f"SEDE: {cup['host'].upper()}",
                       flags[cup["host"]]))
    if len(steps_data) < 3:
        return None

    def make_draw(i: int):
        def draw(img: Image.Image, lt: float, dur: float) -> None:
            im = steps_data[i][2]
            if im is not None:
                s = punch(lt) * (1 + 0.03 * clamp01(lt / max(dur, 0.5)))
                put(img, scaled(im, s), W / 2, 850)
            q = ease((lt - 0.15) / 0.35)
            put_text(img, steps_data[i][1], 1345 + (1 - q) * 30, "Black", 66, WHITE, alpha=q)
        return draw

    reel = Reel(title=("QUE COPA", "FOI ESSA?"), intro_say="Que Copa foi essa?", seed=seed,
                steps=[Step(d[0], make_draw(i)) for i, d in enumerate(steps_data)],
                climax_say="E aí... que Copa foi essa?", climax_text="QUE COPA FOI ESSA?")
    y = str(cup["year"])
    return kit.Quiz("copa", reel, "Que Copa do Mundo foi essa? 🏆", y, [y, f"copa de {y}"],
                    f"copa:{y}", credits, HASHTAGS + ["#copadomundo"], "medio",
                    rejects=[str(c["year"]) for c in places.WORLD_CUPS if c["year"] != cup["year"]])


del glossy_qmark  # (reservado para variacoes)
