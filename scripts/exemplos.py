"""Exemplos dos temas para aprovacao (todos). uso: sample2.py tema [tema...]"""
import sys
from pathlib import Path

from fqfc import places, wiki
from fqfc.audio import TTS
from fqfc.config import ROOT, need
from fqfc.crests import Crests
from fqfc.players import build_player
from fqfc.render import Renderer
from fqfc.themes import jogador, kit, lugares

OUT = Path.home() / "OneDrive" / "Desktop" / "Futebol Quiz FC - exemplos"
cr = Crests()
r = Renderer(TTS(need("GEMINI_API_KEY"), ROOT / ".cache" / "tts"), ROOT / ".cache" / "work")


def title_photo(title: str):
    q = wiki.link_qids([title]).get(title)
    e = wiki.entities([q], props="claims")[q]
    f = wiki.claim_value(e, "P18")
    ph = wiki.photo_info(f, 1400) if isinstance(f, str) else None
    return (kit.image(ph.url), ph.credit) if ph else None


def player(title: str):
    import json
    pool = ROOT / "data" / "players.json"
    if pool.exists():  # usa a base ja conferida, se o jogador estiver nela (sem consultar a internet)
        for p in json.loads(pool.read_text(encoding="utf-8"))["players"].values():
            if p.get("enwiki") == title:
                return p
    return build_player(wiki.link_qids([title])[title], cr)


for theme in sys.argv[1:]:
    if theme == "trajetoria":
        quiz = jogador.trajetoria(player("Kaká"), 3)
    elif theme == "intruso":
        quiz = jogador.intruso(player("Kaká"), 4, cr.map)
    elif theme == "verdade_mentira":
        quiz = jogador.verdade_mentira(player("Ronaldinho"), 5, cr.map)
    elif theme == "duelo":
        quiz = jogador.duelo(player("Kaká"), player("Ronaldinho"), 6, "altura")
    elif theme == "onde_nasceu":
        quiz = jogador.onde_nasceu(player("Deco"), 7)
    elif theme == "estadio":
        quiz = lugares.estadio(places.build_stadium("Maracanã Stadium"), 8)
    elif theme in ("escudo_escondido", "fundacao"):
        club = places.build_club("Q17479", cr.map["Q17479"])
        print("clube:", club)
        quiz = getattr(lugares, theme)(club, 9)
    elif theme == "copa":
        cup = next(c for c in places.WORLD_CUPS if c["year"] == 2002)
        quiz = lugares.copa(cup, 10, title_photo(cup["final"]), title_photo("Ronaldo (Brazilian footballer)"))
    cr.save()
    assert quiz, f"{theme}: nao se aplica"
    info = r.render(quiz.reel, OUT / f"{theme}.mp4", previews=ROOT / ".cache" / "previews")
    print(theme, info, "| resposta:", quiz.answer, "|", quiz.question, quiz.credits, flush=True)
