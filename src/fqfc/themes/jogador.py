"""Temas com jogador: trajetoria (piloto), foto pixelada, intruso, verdade ou mentira, duelo, onde nasceu."""

from __future__ import annotations

import math
import random

from PIL import Image, ImageDraw

from fqfc import wiki
from fqfc.render import (ACCENT, INK, WHITE, W, Reel, Step, Timeline, clamp01, ease, ease_back, glossy_qmark,
                         option_chip, photo_card, pixelate, put, put_text, scaled, shadowed, shine, text_img)
from fqfc.themes import kit

DEMONYM = {"Brasil": "brasileiro", "Argentina": "argentino", "Portugal": "português", "França": "francês",
           "Espanha": "espanhol", "Itália": "italiano", "Alemanha": "alemão", "Uruguai": "uruguaio",
           "Inglaterra": "inglês", "Países Baixos": "holandês", "Colômbia": "colombiano", "Bélgica": "belga",
           "Croácia": "croata", "Chile": "chileno", "Paraguai": "paraguaio", "México": "mexicano",
           "Estados Unidos": "americano", "Polónia": "polonês", "Polônia": "polonês", "Suécia": "sueco",
           "Camarões": "camaronês", "Costa do Marfim": "marfinense", "Egito": "egípcio", "Senegal": "senegalês"}
NATIONAL_NAME = {"Brazil": "Seleção Brasileira", "Argentina": "Seleção Argentina", "Portugal": "Seleção Portuguesa",
                 "France": "Seleção Francesa", "Spain": "Seleção Espanhola", "Italy": "Seleção Italiana",
                 "Germany": "Seleção Alemã", "Uruguay": "Seleção Uruguaia", "England": "Seleção Inglesa",
                 "Netherlands": "Seleção Holandesa", "Colombia": "Seleção Colombiana", "Belgium": "Seleção Belga",
                 "Croatia": "Seleção Croata", "Chile": "Seleção Chilena", "Paraguay": "Seleção Paraguaia",
                 "Mexico": "Seleção Mexicana"}
COUNTRY_OF_NATIONAL = {"Seleção Brasileira": "Brasil", "Seleção Argentina": "Argentina",
                       "Seleção Portuguesa": "Portugal", "Seleção Francesa": "França", "Seleção Espanhola": "Espanha",
                       "Seleção Italiana": "Itália", "Seleção Alemã": "Alemanha", "Seleção Uruguaia": "Uruguai",
                       "Seleção Inglesa": "Inglaterra", "Seleção Holandesa": "Países Baixos",
                       "Seleção Colombiana": "Colômbia", "Seleção Belga": "Bélgica", "Seleção Croata": "Croácia",
                       "Seleção Chilena": "Chile", "Seleção Paraguaia": "Paraguai", "Seleção Mexicana": "México"}
HASHTAGS = ["#futebol", "#quizdefutebol", "#futebolbrasileiro", "#quemeessejogador", "#desafio"]


def national_name(p: dict) -> str | None:
    n = (p.get("national") or {}).get("name")
    if not n:
        return None
    return n if n.startswith("Seleção") else NATIONAL_NAME.get(n)


def short(p: dict) -> str:
    """Nome curto para a voz e a tela ('Ronaldinho Gaucho' -> 'Ronaldinho', se 'Ronaldinho' for apelido dele)."""
    first = p["name"].split()[0]
    if " " in p["name"] and first in p.get("aliases", []) and len(first) >= 4:
        return first
    return p["name"]


def punch(t: float) -> float:
    """Escala de entrada com 'soco' de zoom (mesmo efeito aprovado no piloto); visivel desde o quadro 0."""
    return 1.06 - 0.06 * ease_back(t / 0.5)


def player_photo(p: dict) -> Image.Image | None:
    if not p.get("photo"):
        return None
    return kit.image(p["photo"]["url"])


def difficulty(p: dict) -> str:
    return "facil" if p["fame"] >= 80 else ("medio" if p["fame"] >= 45 else "dificil")


def appear(lt: float, delay: float = 0.12, dur: float = 0.35) -> float:
    return ease((lt - delay) / dur)


# ================================================================== 1. QUEM E ESSE JOGADOR? (trajetoria) - piloto
def trajetoria(p: dict, seed: int) -> kit.Quiz | None:
    spells = []
    for c in p["clubs"]:
        if spells and spells[-1]["qid"] == c["qid"]:
            continue
        spells.append(c)
    if len(spells) > 7:  # tira emprestimos primeiro, depois corta
        spells = [c for c in spells if not c["loan"]] or spells
        spells = spells[:7]
    if any(not c.get("crest") for c in spells) or len(spells) < 3:
        return None
    nat = p.get("national")
    nat_name = national_name(p)
    clues = []
    seen = set()
    for i, c in enumerate(spells):
        y = c["start"]
        if y is None:
            return None
        if i == 0:
            say = f"Começou {kit.no(c['name'])}, em {y}."
        elif c["qid"] in seen:
            say = f"Em {y}, voltou {kit.pro(c['name'])}."
        elif c["loan"]:
            say = f"Em {y}, foi emprestado {kit.ao(c['name'])}."
        else:
            say = f"Em {y}, foi {kit.pro(c['name'])}."
        if i == len(spells) - 1 and c["end"] is None:
            say = say[:-1] + ", onde joga até hoje."
        seen.add(c["qid"])
        clues.append((c["crest"], c["name"].upper(), str(y), say))
    if nat and nat_name and nat.get("crest") and nat.get("start"):
        a, b = nat["start"], nat["end"]
        if b is None:
            say = f"E defende a {nat_name} desde {a}."
            yr = f"desde {a}"
        else:
            say = f"E ainda vestiu a camisa da {nat_name}, de {a} a {b}." if a != b else \
                f"E ainda vestiu a camisa da {nat_name}, em {a}."
            yr = f"{a} – {b}" if a != b else str(a)
        clues.append((nat["crest"], nat_name.upper(), yr, say))
    n = len(clues)
    gap = 116 if n <= 8 else 104
    hero_c, hero_d, slot_y, slot_d = (W // 2, 920), 620, 560, 84
    heroes = [shadowed(kit.crest(c[0], hero_d)) for c in clues]
    slots = [kit.crest(c[0], slot_d) for c in clues]

    def slot_x(i: int) -> float:
        return W / 2 - (n - 1) * gap / 2 + i * gap

    def overlay(img: Image.Image, t: float, tl: Timeline) -> None:
        shown = n if t >= tl.t_climax else tl.index(t)
        d = ImageDraw.Draw(img)
        for k in range(shown, n):
            x = slot_x(k)
            d.ellipse((x - 7, slot_y - 7, x + 7, slot_y + 7), fill=(150, 190, 170, 255))
        for k in range(shown):
            start = tl.step_t[k + 1] if k + 1 < n else tl.t_climax
            pr = ease((t - start) / 0.45)
            if pr >= 1:
                put(img, slots[k], slot_x(k), slot_y)
            else:
                s = (hero_d + (slot_d - hero_d) * pr) / hero_d
                put(img, scaled(heroes[k], s), hero_c[0] + (slot_x(k) - hero_c[0]) * pr,
                    hero_c[1] + (slot_y - hero_c[1]) * pr)

    def make_draw(i: int):
        def draw(img: Image.Image, lt: float, dur: float) -> None:
            delay = 0.0 if i == 0 else 0.12
            e = (lt - delay) / 0.5
            s = (1.16 - 0.16 * ease_back(e)) * (1 + 0.045 * max(0.0, lt) / max(0.5, dur))
            hero = heroes[i]
            if 0.35 <= lt - delay <= 1.15:
                hero = shine(hero, (lt - delay - 0.35) / 0.8)
            put(img, scaled(hero, s), hero_c[0], hero_c[1], alpha=1.0 if i == 0 else clamp01((lt - delay) / 0.18))
            q = ease((lt - delay - 0.15) / 0.35)
            put_text(img, clues[i][1], 1310 + (1 - q) * 30, "Black", 84, WHITE, alpha=q)
            put_text(img, clues[i][2], 1405 + (1 - q) * 30, "SemiBold", 50, WHITE, alpha=0.72 * q)
        return draw

    reel = Reel(title=("QUEM É ESSE", "JOGADOR?"), intro_say="Quem é esse jogador?",
                steps=[Step(c[3], make_draw(i)) for i, c in enumerate(clues)],
                climax_say="E aí... já sabe quem é?", climax_text="JÁ SABE QUEM É?", seed=seed, overlay=overlay)
    return kit.Quiz("trajetoria", reel, "Quem é esse jogador? 🤔 A carreira inteira está no vídeo.",
                    p["name"], p["aliases"], f"jogador:{p['qid']}", [], HASHTAGS, difficulty(p))


# ================================================================== 2. FOTO PIXELADA
def pixelado(p: dict, seed: int) -> kit.Quiz | None:
    photo = player_photo(p)
    if photo is None:
        return None
    clues: list[tuple[str, str, str | None]] = []  # (fala, texto na tela, escudo)
    active = p["clubs"][-1]["end"] is None
    if p.get("birth_year"):
        clues.append((f"Nasceu em {p['birth_year']}.", f"NASCEU EM {p['birth_year']}", None))
    nat = national_name(p)
    if nat and COUNTRY_OF_NATIONAL.get(nat) in DEMONYM:
        dem = DEMONYM[COUNTRY_OF_NATIONAL[nat]]
        clues.append((f"É {dem}.", dem.upper(), (p.get("national") or {}).get("crest")))
    if p.get("position"):
        clues.append((f"{'Joga' if active else 'Jogava'} de {p['position']}.", p["position"].upper(), None))
    longest = max(p["clubs"], key=lambda c: ((c["end"] or 2026) - (c["start"] or 2026)))
    if longest.get("crest"):
        clues.append((f"E fez história {kit.no(longest['name'])}.", longest["name"].upper(), longest["crest"]))
    if len(clues) < 3:
        return None
    blocks = [96, 70, 50, 36, 26][: len(clues)]
    cw, ch = 600, 760
    base = photo_card(photo, cw, ch)
    cache: dict[int, Image.Image] = {}

    def card(block: int) -> Image.Image:
        if block not in cache:
            from fqfc.render import cover_crop, rounded
            inner = pixelate(cover_crop(photo, cw, ch), block)
            cache[block] = shadowed(rounded(inner, 40), strength=0.45, offset=18, blur=22)
        return cache[block]

    def make_draw(i: int):
        def draw(img: Image.Image, lt: float, dur: float) -> None:
            prev = blocks[i - 1] if i else 140
            pr = ease((lt - 0.1) / 0.6)
            blk = int(round(prev + (blocks[i] - prev) * pr))
            s = (1.06 - 0.06 * ease_back((lt - 0.0) / 0.5)) if i == 0 else 1 + 0.02 * pr
            put(img, scaled(card(max(2, blk)), s), W / 2, 905)
            q = appear(lt)
            txt, crest_url = clues[i][1], clues[i][2]
            if crest_url:
                ti = text_img(txt, "Black", 72, WHITE)
                cr = kit.crest(crest_url, 92)
                total = cr.width + 24 + ti.width
                x0 = W / 2 - total / 2
                put(img, cr, x0 + cr.width / 2, 1370 + (1 - q) * 30, alpha=q)
                put(img, ti, x0 + cr.width + 24 + ti.width / 2, 1370 + (1 - q) * 30, alpha=q)
            else:
                put_text(img, txt, 1370 + (1 - q) * 30, "Black", 72, WHITE, alpha=q)
        return draw

    def climax(img: Image.Image, tc: float) -> None:
        pr = ease(tc / 0.6)
        put(img, scaled(card(blocks[-1]), 1 + 0.02 * pr + 0.012 * math.sin(tc * 5)), W / 2, 905)
        a = ease((tc - 0.4) / 0.35)
        put_text(img, "JÁ SABE QUEM É?", 1370 + (1 - a) * 14, "Black", 84, ACCENT, alpha=a)

    reel = Reel(title=("QUEM É ESSE", "CRAQUE?"), intro_say="Quem é esse craque?",
                steps=[Step(c[0], make_draw(i)) for i, c in enumerate(clues)],
                climax_say="E aí... já sabe quem é?", climax_text="JÁ SABE QUEM É?", seed=seed, climax_draw=climax)
    del base
    return kit.Quiz("pixelado", reel, "Quem é esse craque? 🔍 A foto vai ficando mais nítida a cada pista.",
                    p["name"], p["aliases"], f"jogador:{p['qid']}", [f"📷 {p['photo']['credit']}"], HASHTAGS,
                    difficulty(p))


# ------------------------------------------------------------------ clube que ele NUNCA defendeu
BIG_CLUBS = {  # QID -> nome (todos com escudo no cache)
    "Q17479": "Flamengo", "Q38568": "São Paulo", "Q221695": "Grêmio", "Q270995": "Atlético-MG", "Q80987": "Fluminense",
    "Q8682": "Real Madrid", "Q7156": "Barcelona", "Q1543": "Milan", "Q483020": "PSG",
}


BIG_CLUB_DATA: dict[str, dict] = {}  # clubes da base (data/clubs.json), preenchido pelo Picker


def never_played(p: dict, rng: random.Random, crests: dict[str, dict | None]) -> dict | None:
    """Clube grande (com escudo) que o jogador nunca defendeu, checado no Wikidata E na ficha da Wikipedia."""
    if p.get("p54") is not None:  # guardado na base: todos os clubes do Wikidata (P54) + os da ficha
        played = set(p["p54"]) | {c["qid"] for c in p["clubs"]}
    else:
        e = wiki.entities([p["qid"]], props="claims")[p["qid"]]
        played = set(wiki.claim_ids(e, "P54")) | {c["qid"] for c in p["clubs"]}
        car = wiki.career_from_infobox(wiki.infobox(wiki.wikitext(p["enwiki"])))
        played |= set(wiki.link_qids([s.club_title for s in car.clubs]).values())
    pool = dict(BIG_CLUBS)
    pool.update({q: c.get("short") or c["name"] for q, c in BIG_CLUB_DATA.items()})
    options = []
    for q, n in pool.items():
        url = (BIG_CLUB_DATA.get(q) or {}).get("crest") or (crests.get(q) or {}).get("badge")
        if q not in played and url:
            options.append((q, n, url))
    if not options:
        return None
    q, n, url = rng.choice(sorted(options))
    return {"qid": q, "name": n, "crest": url}


# ================================================================== 3. O INTRUSO
def intruso(p: dict, seed: int, crests: dict[str, dict | None]) -> kit.Quiz | None:
    photo = player_photo(p)
    real = []
    for c in p["clubs"]:
        if c.get("crest") and c["qid"] not in {r["qid"] for r in real}:
            real.append(c)
    rng = random.Random(seed)
    if photo is None or len(real) < 3:
        return None
    fake = never_played(p, rng, crests)
    if not fake:
        return None
    opts = rng.sample(real, 3) + [fake]
    rng.shuffle(opts)
    letters = "ABCD"
    ans = letters[opts.index(fake)]
    card = photo_card(photo, 480, 600)
    crest_imgs = [shadowed(kit.crest(o["crest"], 190), strength=0.3, offset=8, blur=10) for o in opts]
    xs = [W / 2 + (k - 1.5) * 245 for k in range(4)]
    nm = short(p)

    def scene(img: Image.Image, t: float, t_crests: float, tc: float = -1) -> None:
        put(img, scaled(card, punch(t)), W / 2, 820)
        na = 1.0 if tc < 0 else 1 - ease(tc / 0.3)
        put_text(img, nm.upper(), 1182, "Black", 64, WHITE, alpha=na)
        if tc >= 0:
            q = ease((tc - 0.3) / 0.35)
            put_text(img, "A, B, C OU D?", 1182 + (1 - q) * 14, "Black", 72, ACCENT, alpha=q)
        for k in range(4):
            ak = ease((t_crests - k * 0.3) / 0.35)
            s_ = 1.25 - 0.25 * ease_back((t_crests - k * 0.3) / 0.5)
            if tc >= 0:
                s_ *= 1 + 0.05 * math.sin(tc * 6 + k * 1.4)
            put(img, scaled(crest_imgs[k], s_), xs[k], 1310, alpha=ak)
            put_text(img, letters[k], 1440, "Black", 54, ACCENT, alpha=ak, cx=xs[k])

    reel = Reel(
        title=("EM QUE TIME ELE", "NUNCA JOGOU?"), intro_say="Em que time ele nunca jogou?", seed=seed,
        steps=[Step(f"Esse é o {nm}.", lambda img, lt, d: scene(img, lt, -9)),
               Step("Ele jogou em três desses quatro clubes.", lambda img, lt, d: scene(img, 9, lt)),
               Step("Mas em um deles, ele nunca jogou.", lambda img, lt, d: scene(img, 9, 9))],
        climax_say="Em qual desses ele nunca jogou?", climax_text="A, B, C OU D?",
        climax_draw=lambda img, tc: scene(img, 9, 9, tc))
    return kit.Quiz("nunca_jogou", reel, f"Em qual desses clubes o {nm} NUNCA jogou? 🕵️", f"{ans} ({fake['name']})",
                    [ans, fake["name"]], f"intruso:{p['qid']}", [f"📷 {p['photo']['credit']}"], HASHTAGS,
                    difficulty(p), rejects=[letters[k] for k in range(4) if opts[k] is not fake]
                    + [o["name"] for o in opts if o is not fake])


# ================================================================== 4. VERDADE OU MENTIRA
def verdade_mentira(p: dict, seed: int, crests: dict[str, dict | None]) -> kit.Quiz | None:
    photo = player_photo(p)
    rng = random.Random(seed * 7 + 1)
    if photo is None:
        return None
    truth = rng.random() < 0.5
    if truth:
        cands = [c for c in p["clubs"] if c.get("crest")]
        if not cands:
            return None
        club = rng.choice(cands[1:] or cands)
    else:
        club = never_played(p, rng, crests)
        if not club:
            return None
    nm = short(p)
    card = photo_card(photo, 500, 620)
    cr = kit.crest(club["crest"], 110)
    ti = text_img(f"JÁ JOGOU {kit.no(club['name']).upper()}", "Black", 56, INK, max_w=700)
    box = Image.new("RGBA", (ti.width + cr.width + 100, 150), (0, 0, 0, 0))
    ImageDraw.Draw(box).rounded_rectangle((0, 0, box.width - 1, 149), radius=40, fill=(255, 255, 255, 245))
    box.alpha_composite(cr, (34, 75 - cr.height // 2))
    box.alpha_composite(ti, (cr.width + 64, 75 - ti.height // 2))
    stmt = shadowed(box, 0.3, 8, 12)
    chip_v, chip_m = option_chip("V", "VERDADE", 400, 104), option_chip("M", "MENTIRA", 400, 104)

    def scene(img: Image.Image, t: float, t2: float, tc: float = -1) -> None:
        put(img, scaled(card, punch(t)), W / 2, 790)
        put_text(img, nm.upper(), 1162, "Black", 64, WHITE)
        b = ease(t2 / 0.4)
        put(img, scaled(stmt, 1.15 - 0.15 * ease_back(t2 / 0.5)), W / 2, 1285, alpha=b)
        if tc >= 0:
            a = ease((tc - 0.3) / 0.35)
            pul = 1 + 0.03 * math.sin(tc * 6)
            put(img, scaled(chip_v, pul), W / 2 - 215, 1440 - 30 * (1 - a), alpha=a)
            put(img, scaled(chip_m, 2 - pul), W / 2 + 215, 1440 - 30 * (1 - a), alpha=a)

    reel = Reel(title=("VERDADE OU", "MENTIRA?"), intro_say="Verdade ou mentira?", seed=seed,
                steps=[Step(f"Esse é o {nm}.", lambda img, lt, d: scene(img, lt, -9)),
                       Step(f"Ele já jogou {kit.no(club['name'])}.", lambda img, lt, d: scene(img, 9, lt))],
                climax_say="E aí: verdade ou mentira?", climax_text="",
                climax_draw=lambda img, tc: scene(img, 9, 9, tc))
    ans = "VERDADE" if truth else "MENTIRA"
    return kit.Quiz("verdade_mentira", reel, f"O {nm} já jogou {kit.no(club['name'])}? Verdade ou mentira? 🤔",
                    ans, [ans, ans.lower(), "V" if truth else "M"], f"vm:{p['qid']}:{club['qid']}",
                    [f"📷 {p['photo']['credit']}"], HASHTAGS, difficulty(p),
                    rejects=["MENTIRA", "M"] if truth else ["VERDADE", "V"])


# ================================================================== 5. DUELO (altura / idade)
def duelo(a: dict, b: dict, seed: int, metric: str) -> kit.Quiz | None:
    pa, pb = player_photo(a), player_photo(b)
    if pa is None or pb is None:
        return None
    if metric == "altura":
        if not a.get("height_cm") or not b.get("height_cm") or abs(a["height_cm"] - b["height_cm"]) < 3:
            return None
        win = a if a["height_cm"] > b["height_cm"] else b
        q_say, q_txt = "Quem é mais alto?", "QUEM É MAIS ALTO?"
    else:
        if not a.get("birth_year") or not b.get("birth_year") or abs(a["birth_year"] - b["birth_year"]) < 2:
            return None
        win = a if a["birth_year"] < b["birth_year"] else b
        q_say, q_txt = "Quem é mais velho?", "QUEM É MAIS VELHO?"
    na, nb = short(a), short(b)
    ca, cb = photo_card(pa, 410, 540), photo_card(pb, 410, 540)
    vs = text_img("VS", "Black", 80, ACCENT)
    qm = glossy_qmark(190)

    def scene(img: Image.Image, t: float, t2: float, tc: float = -1) -> None:
        put(img, scaled(ca, punch(t)), 275, 880)
        put_text(img, na.upper(), 1215, "Black", 56, WHITE, cx=275, max_w=440)
        e2 = ease(t2 / 0.45)
        put(img, cb, 805 + 320 * (1 - e2), 880, alpha=e2)
        put_text(img, nb.upper(), 1215, "Black", 56, WHITE, alpha=e2, cx=805, max_w=440)
        if tc < 0:
            put(img, scaled(vs, (1.5 - 0.5 * ease_back(t2 / 0.5)) * (1 + 0.05 * math.sin(max(0, t2) * 6))),
                W / 2, 880, alpha=e2)
        else:
            s_ = (1.4 - 0.4 * ease_back((tc - 0.2) / 0.5)) * (1 + 0.03 * math.sin(tc * 7))
            put(img, scaled(qm, s_), W / 2, 880, alpha=clamp01((tc - 0.2) / 0.2))
            q = ease((tc - 0.5) / 0.35)
            put_text(img, q_txt, 1370 + (1 - q) * 14, "Black", 78, ACCENT, alpha=q)

    reel = Reel(title=("DUELO", q_txt), intro_say=q_say, seed=seed,
                steps=[Step(f"De um lado, {na}.", lambda img, lt, d: scene(img, lt, -9)),
                       Step(f"Do outro, {nb}.", lambda img, lt, d: scene(img, 9, lt))],
                climax_say=f"E aí... {q_say[0].lower() + q_say[1:]}", climax_text=q_txt,
                climax_draw=lambda img, tc: scene(img, 9, 9, tc))
    credits = [f"📷 {na}: {a['photo']['credit']}", f"📷 {nb}: {b['photo']['credit']}"]
    return kit.Quiz("duelo", reel, f"{na} ou {nb}: {q_say.lower()} 🤔", win["name"], win["aliases"],
                    f"duelo:{metric}:{min(a['qid'], b['qid'])}:{max(a['qid'], b['qid'])}", credits, HASHTAGS,
                    "medio", rejects=(b if win is a else a)["aliases"] + [nb if win is a else na])


# ================================================================== 6. ONDE ELE NASCEU?
OTHER_COUNTRIES = ["Brasil", "Argentina", "Portugal", "Espanha", "Itália", "França", "Uruguai", "Alemanha",
                   "Países Baixos", "Bélgica", "Colômbia", "Paraguai"]


def onde_nasceu(p: dict, seed: int) -> kit.Quiz | None:
    photo = player_photo(p)
    nat = national_name(p)
    bc = (p.get("birth_country") or {}).get("name")
    if photo is None or not nat or not bc:
        return None
    nat_country = COUNTRY_OF_NATIONAL.get(nat)
    if not nat_country or nat_country == bc:  # so vale quando ha pegadinha (nasceu num pais, jogou por outro)
        return None
    rng = random.Random(seed)
    third = rng.choice([c for c in OTHER_COUNTRIES if c not in (bc, nat_country)])
    opts = [bc, nat_country, third]
    rng.shuffle(opts)
    letters = "ABC"
    ans = letters[opts.index(bc)]
    nm = short(p)
    card = photo_card(photo, 470, 580)
    chips = [option_chip(letters[k], opts[k].upper(), 760, 100) for k in range(3)]

    def scene(img: Image.Image, t: float, t3: float, tc: float = -1) -> None:
        put(img, scaled(card, punch(t)), W / 2, 790)
        put_text(img, nm.upper(), 1150, "Black", 62, WHITE)
        for k in range(3):
            ak = ease((t3 - k * 0.25) / 0.35)
            s_ = 1 + (0.03 * math.sin(tc * 6 + k * 1.3) if tc >= 0 else 0)
            put(img, scaled(chips[k], s_), W / 2 + 60 * (1 - ak), 1235 + k * 112, alpha=ak)

    reel = Reel(title=("ONDE ELE", "NASCEU?"), intro_say="Onde ele nasceu?", seed=seed,
                steps=[Step(f"Esse é o {nm}.", lambda img, lt, d: scene(img, lt, -9)),
                       Step(f"Ele jogou pela {nat}.", lambda img, lt, d: scene(img, 9, -9)),
                       Step("Mas em que país ele nasceu?", lambda img, lt, d: scene(img, 9, lt))],
                climax_say=f"{opts[0]}, {opts[1]} ou {opts[2]}?", climax_text="A, B OU C?",
                climax_draw=lambda img, tc: scene(img, 9, 9, tc))
    return kit.Quiz("onde_nasceu", reel, f"O {nm} jogou pela {nat}. Mas em que país ele nasceu? 🌎",
                    f"{ans} ({bc})", [ans, bc], f"nasceu:{p['qid']}", [f"📷 {p['photo']['credit']}"], HASHTAGS,
                    difficulty(p), rejects=[letters[k] for k in range(3) if opts[k] != bc] + [o for o in opts if o != bc])
