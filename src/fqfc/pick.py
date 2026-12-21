"""Escolhe o assunto de cada post sem repetir (por 120 dias) e monta o quiz do tema."""

from __future__ import annotations

import random
from datetime import date, timedelta

from fqfc import bank, state, wiki
from fqfc.crests import Crests
from fqfc.data import BASE
from fqfc.themes import jogador, kit, novos

REPEAT_AFTER_DAYS = 120
CLASSIC_DUELS = [  # duelos que sempre rendem discussao (titulos da Wikipedia em ingles)
    ("Ronaldo (Brazilian footballer)", "Romário"), ("Ronaldinho", "Kaká"), ("Lionel Messi", "Cristiano Ronaldo"),
    ("Neymar", "Vinícius Júnior"), ("Zico", "Romário"), ("Pelé", "Diego Maradona"), ("Rivaldo", "Ronaldinho"),
    ("Roberto Carlos", "Marcelo (footballer, born 1988)"), ("Cafu", "Dani Alves"), ("Kaká", "Neymar"),
    ("Thierry Henry", "Ronaldo (Brazilian footballer)"), ("Zinedine Zidane", "Ronaldinho"),
    ("Kylian Mbappé", "Erling Haaland"), ("Luis Suárez", "Edinson Cavani"), ("Xavi", "Andrés Iniesta"),
    ("Romário", "Bebeto"), ("Adriano (footballer, born 1982)", "Luís Fabiano"), ("Taffarel", "Dida (footballer, born 1973)"),
]


class Picker:
    def __init__(self, used: dict[str, str], today: date, seed: int) -> None:
        self.used = used                     # hash da chave -> data de uso (a chave em si nao fica publica)
        self.today = today
        self.rng = random.Random(seed)
        self.crests = Crests()
        self.players = list(BASE.players.values())
        jogador.BIG_CLUB_DATA.update({q: c for q, c in BASE.clubs.items() if c.get("fame", 0) >= 70})

    def fresh(self, key: str) -> bool:
        d = self.used.get(state.h(key))
        return d is None or date.fromisoformat(d) < self.today - timedelta(days=REPEAT_AFTER_DAYS)

    def _weighted(self, items: list[dict], weight_key: str = "fame", power: float = 1.6) -> list[dict]:
        """Ordem sorteada, puxando para os mais famosos (mais gente sabe a resposta = mais comentario)."""
        keyed = [(self.rng.random() ** (1 / max(1.0, float(i.get(weight_key, 30))) ** power), i) for i in items]
        return [i for _, i in sorted(keyed, key=lambda x: -x[0])]

    def make(self, theme: str) -> kit.Quiz | None:
        seed = self.rng.randint(1, 10 ** 6)
        if theme in ("trajetoria", "nunca_jogou"):
            for p in self._weighted(self.players)[:40]:
                if theme == "nunca_jogou" and not p.get("photo"):
                    continue
                try:
                    q = jogador.trajetoria(p, seed) if theme == "trajetoria" else jogador.intruso(p, seed,
                                                                                                  self.crests.map)
                except (RuntimeError, OSError, KeyError, ValueError) as exc:
                    print(f"  {theme}/{p['name']}: pulei ({exc})", flush=True)
                    continue
                if q and self.fresh(q.key):
                    return q
            return None
        if theme == "que_final":
            eds = [e for e in BASE.editions if e.get("final") and BASE.trophy(e["t"])]
            pref = {"libertadores": 3, "copa_do_mundo": 3, "copa_do_brasil": 2, "champions": 2}
            eds.sort(key=lambda e: -(pref.get(e["t"], 1) + self.rng.random() * 2.5))
            for e in eds:
                if self.fresh(f"final:{e['t']}:{e['year']}"):
                    q = novos.que_final(e, seed)
                    if q:
                        return q
            return None
        if theme == "que_ano":
            years = list(range(1960, NOW_YEAR))
            self.rng.shuffle(years)
            for y in years:
                if self.fresh(f"ano:{y}"):
                    q = novos.que_ano(y, seed)
                    if q:
                        return q
            return None
        if theme == "quem_jogou_mais":
            return self._duel(seed)
        if theme == "que_time":
            for c in self._weighted(list(BASE.clubs.values())):
                if self.fresh(f"time:{c['qid']}"):
                    q = novos.que_time(c, seed)
                    if q:
                        return q
            return None
        if theme == "que_estadio":
            for st in self._weighted(list(BASE.stadiums.values())):
                if self.fresh(f"estadio:{st['qid']}"):
                    q = novos.que_estadio(st, seed)
                    if q:
                        return q
            return None
        if theme in ("quiz", "verdade_mentira"):
            prefix = "quiz:" if theme == "quiz" else "vm:"
            for _ in range(10):
                vm = theme == "verdade_mentira"
                qn = bank.pick(self.rng, lambda k: self.fresh(prefix + k), need_claim=vm, min_facts=2 if vm else 0)
                if not qn:
                    return None
                q = novos.quiz(qn, seed) if theme == "quiz" else novos.verdade_mentira(qn, seed)
                if q:
                    return q
            return None
        if theme == "jogaram_juntos":
            return novos.jogaram_juntos(self.rng, seed, self.fresh)
        raise ValueError(theme)

    def _duel(self, seed: int) -> kit.Quiz | None:
        by_title = {p.get("enwiki"): p for p in self.players}
        pairs = [(by_title[a], by_title[b]) for a, b in CLASSIC_DUELS if a in by_title and b in by_title]
        self.rng.shuffle(pairs)
        famous = [p for p in self.players if p.get("fame", 0) >= 70 and (p.get("national") or {}).get("caps")
                  and p.get("photo") and p.get("birth_year")]
        auto = [(a, b) for i, a in enumerate(famous) for b in famous[i + 1:]
                if a["national"]["qid"] == b["national"]["qid"] and abs(a["birth_year"] - b["birth_year"]) <= 8]
        self.rng.shuffle(auto)
        for a, b in pairs + auto[:60]:
            key = f"duelo:{min(a['qid'], b['qid'])}:{max(a['qid'], b['qid'])}"
            if self.fresh(key):
                q = novos.quem_jogou_mais(a, b, seed)
                if q:
                    return q
        return None


NOW_YEAR = 2026


def title_photo_info(title: str) -> dict | None:
    """Foto livre (Commons) do artigo da Wikipedia em ingles: {url, credit}; None se nao houver licenca livre."""
    q = wiki.link_qids([title]).get(title)
    if not q:
        return None
    e = wiki.entities([q], props="claims")[q]
    f = wiki.claim_value(e, "P18")
    ph = wiki.photo_info(f, 1400) if isinstance(f, str) else None
    return {"url": ph.url, "credit": ph.credit} if ph and min(ph.width, ph.height) >= 300 else None
