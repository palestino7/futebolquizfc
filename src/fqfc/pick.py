"""Escolhe o assunto de cada post (jogador, estadio, clube, Copa) sem repetir e monta o quiz do tema."""

from __future__ import annotations

import json
import random
from datetime import date, timedelta

from fqfc import places, state, wiki
from fqfc.config import ROOT
from fqfc.crests import Crests
from fqfc.themes import jogador, kit, lugares

DATA = ROOT / "data"
REPEAT_AFTER_DAYS = 120


def _load(name: str) -> dict:
    p = DATA / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


class Picker:
    def __init__(self, used: dict[str, str], today: date, seed: int) -> None:
        self.used = used                     # hash da chave -> data de uso (a chave em si nao fica publica)
        self.today = today
        self.rng = random.Random(seed)
        self.crests = Crests()
        self.players = list(_load("players.json").get("players", {}).values())
        self.stadiums = list(_load("stadiums.json").get("stadiums", {}).values())
        self.clubs = list(_load("clubs.json").get("clubs", {}).values())
        cups = _load("cups.json")
        self.cups = cups.get("cups", {})
        lugares.FLAGS.update(cups.get("flags", {}))
        jogador.BIG_CLUB_DATA.update({c["qid"]: c for c in self.clubs if c.get("fame", 0) >= 70})

    def fresh(self, key: str) -> bool:
        d = self.used.get(state.h(key))
        return d is None or date.fromisoformat(d) < self.today - timedelta(days=REPEAT_AFTER_DAYS)

    def _weighted(self, items: list[dict], weight_key: str = "fame", power: float = 1.6) -> list[dict]:
        """Ordem sorteada, puxando para os mais famosos (mais gente sabe a resposta = mais comentario)."""
        keyed = [(self.rng.random() ** (1 / max(1.0, float(i.get(weight_key, 30))) ** power), i) for i in items]
        return [i for _, i in sorted(keyed, key=lambda x: -x[0])]

    def make(self, theme: str) -> kit.Quiz | None:
        seed = self.rng.randint(1, 10 ** 6)
        if theme in ("trajetoria", "pixelado", "intruso", "verdade_mentira", "onde_nasceu"):
            for p in self._weighted(self.players)[:40]:
                if not self.fresh(f"{theme}:{p['qid']}") or not p.get("photo") and theme != "trajetoria":
                    continue
                try:
                    if theme in ("intruso", "verdade_mentira"):
                        q = getattr(jogador, theme)(p, seed, self.crests.map)
                    else:
                        q = getattr(jogador, theme)(p, seed)
                except (RuntimeError, OSError, KeyError, ValueError) as exc:
                    print(f"  {theme}/{p['name']}: pulei ({exc})", flush=True)
                    continue
                if q and self.fresh(q.key):
                    return q
            return None
        if theme == "duelo":
            ps = [p for p in self._weighted(self.players)[:60] if p.get("photo")]
            for a in ps[:15]:
                for b in ps:
                    if a is b:
                        continue
                    metric = self.rng.choice(["altura", "idade"])
                    key = f"duelo:{metric}:{min(a['qid'], b['qid'])}:{max(a['qid'], b['qid'])}"
                    if not self.fresh(key):
                        continue
                    q = jogador.duelo(a, b, seed, metric)
                    if q:
                        return q
            return None
        if theme == "estadio":
            for st in self._weighted(self.stadiums):
                if self.fresh(f"estadio:{st['qid']}"):
                    q = lugares.estadio(st, seed)
                    if q:
                        return q
            return None
        if theme in ("escudo_escondido", "fundacao"):
            for c in self._weighted(self.clubs):
                if self.fresh(f"{'escudo' if theme == 'escudo_escondido' else 'fundacao'}:{c['qid']}"):
                    q = getattr(lugares, theme)(c, seed)
                    if q:
                        return q
            return None
        if theme == "copa":
            cups = [c for c in places.WORLD_CUPS if self.fresh(f"copa:{c['year']}")]
            self.rng.shuffle(cups)
            cups.sort(key=lambda c: -c["year"] if c["year"] >= 1970 else 0)  # Copas mais lembradas primeiro
            for c in cups[:6]:
                info = self.cups.get(str(c["year"]))
                if info is not None:
                    fp, sp = info.get("final_photo"), info.get("scorer_photo")
                    q = lugares.copa(c, seed, (kit.image(fp["url"], 1400), fp["credit"]) if fp else None,
                                     (kit.image(sp["url"]), sp["credit"]) if sp else None)
                else:
                    q = lugares.copa(c, seed, title_photo(c["final"]),
                                     title_photo(c["scorer_title"]) if c.get("scorer_title") else None)
                if q:
                    return q
            return None
        raise ValueError(theme)


def title_photo_info(title: str) -> dict | None:
    """Foto livre (Commons) do artigo da Wikipedia em ingles: {url, credit}; None se nao houver licenca livre."""
    q = wiki.link_qids([title]).get(title)
    if not q:
        return None
    e = wiki.entities([q], props="claims")[q]
    f = wiki.claim_value(e, "P18")
    ph = wiki.photo_info(f, 1400) if isinstance(f, str) else None
    return {"url": ph.url, "credit": ph.credit} if ph and min(ph.width, ph.height) >= 300 else None


def title_photo(title: str):
    info = title_photo_info(title)
    return (kit.image(info["url"], 1400), info["credit"]) if info else None
