"""Exemplos dos temas novos para aprovacao. uso: exemplos2.py tema [tema...]  (usa so a base ja montada)"""
import random
import sys
from datetime import date
from pathlib import Path

from fqfc.audio import TTS
from fqfc.config import ROOT, need
from fqfc.pick import Picker
from fqfc.render import Renderer

OUT = Path.home() / "OneDrive" / "Desktop" / "Futebol Quiz FC - exemplos"
r = Renderer(TTS(need("GEMINI_API_KEY"), ROOT / ".cache" / "tts"), ROOT / ".cache" / "work")
seed = int(sys.argv[-1]) if sys.argv[-1].isdigit() else 7
for theme in [a for a in sys.argv[1:] if not a.isdigit()]:
    pk = Picker({}, date(2026, 12, 21), seed=seed)
    pk.rng = random.Random(seed)
    quiz = pk.make(theme)
    if not quiz:
        print(theme, "-> sem conteudo na base ainda", flush=True)
        continue
    info = r.render(quiz.reel, OUT / f"{theme}.mp4", previews=ROOT / ".cache" / "previews")
    print(theme, info, "| resposta:", quiz.answer, "|", quiz.question, flush=True)
