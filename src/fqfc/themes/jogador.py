"""Temas com jogador: trajetoria (piloto), foto pixelada, intruso, verdade ou mentira, duelo, onde nasceu."""

from __future__ import annotations

import math
import random

from PIL import Image, ImageDraw

from fqfc import wiki
from fqfc.render import (ACCENT, WHITE, W, Reel, Step, Timeline, clamp01, ease, ease_back, photo_card, put, put_text, scaled, shadowed, shine)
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
        steps=[Step(f"Esse é o {nm}. Ele jogou em três desses quatro clubes.", lambda img, lt, d: scene(img, lt, -9)),
               # le as opcoes; cada escudo aparece quando o nome dele e falado
               Step(" ".join(f"{letters[k]}: {o['name']}." for k, o in enumerate(opts)),
                    lambda img, lt, d: scene(img, 9, 0.3 * lt / max(d / 4, 0.3))),
               Step("Mas em um deles, ele nunca jogou.", lambda img, lt, d: scene(img, 9, 9))],
        climax_say="Em qual desses ele nunca jogou?", climax_text="A, B, C OU D?",
        climax_draw=lambda img, tc: scene(img, 9, 9, tc))
    return kit.Quiz("nunca_jogou", reel, f"Em qual desses clubes o {nm} NUNCA jogou? 🕵️", f"{ans} ({fake['name']})",
                    [ans, fake["name"]], f"intruso:{p['qid']}", [f"📷 {p['photo']['credit']}"], HASHTAGS,
                    difficulty(p), rejects=[letters[k] for k in range(4) if opts[k] is not fake]
                    + [o["name"] for o in opts if o is not fake])
