"""Agenda da semana + analista darwiniano de domingo.

Todo domingo a noite: mede o desempenho de cada tema (so posts com 72h de vida), atualiza os pesos e monta a
semana seguinte (segunda a domingo) com a quantidade de Reels daquela fase (1, 2 ou 3 por dia).
Os temas que bombaram aparecem mais; os fracos aparecem menos, mas nunca somem (sempre ha um pouco de teste).
"""

from __future__ import annotations

import math
import random
from datetime import date, datetime, timedelta

from fqfc import state

MIN_SHARE = 0.04   # nenhum tema some de vez: continua sendo testado de vez em quando
MAX_SHARE = 0.30   # nenhum tema domina a semana (o perfil fica repetitivo)


def _metric_rows(slots: list[dict]) -> list[dict]:
    rows = []
    for s in slots:
        m = (s.get("metrics") or {}).get("72h")
        if s.get("status") == "published" and m:
            rows.append({"theme": s["theme"], "m": m, "dur": s.get("duration") or 25})
    return rows


def score_posts(rows: list[dict]) -> list[float]:
    """Nota de 0 a 1 por post: posicao relativa (percentil) em cada sinal oficial da Meta, com pesos."""
    if not rows:
        return []

    def pct(vals: list[float]) -> list[float]:
        order = sorted(vals)
        return [(sum(v2 < v for v2 in order) + 0.5 * (order.count(v) - 1)) / max(1, len(vals) - 1) if len(vals) > 1
                else 0.5 for v in vals]

    def g(r: dict, k: str) -> float:
        return float(r["m"].get(k, 0) or 0)

    views = [max(g(r, "views"), g(r, "reach")) for r in rows]
    reach = [max(1.0, g(r, "reach")) for r in rows]
    watch = [g(r, "ig_reels_avg_watch_time") / 1000 / max(5.0, r["dur"]) for r in rows]  # fracao assistida
    sends = [(g(r, "shares") + g(r, "saved")) / rc for r, rc in zip(rows, reach)]
    talk = [(g(r, "comments") + g(r, "likes") * 0.3) / rc for r, rc in zip(rows, reach)]
    p_v, p_w, p_s, p_t = pct(views), pct(watch), pct(sends), pct(talk)
    return [0.35 * a + 0.30 * b + 0.20 * c + 0.15 * d for a, b, c, d in zip(p_v, p_w, p_s, p_t)]


def analyze(posts: dict, learn: dict, today: date) -> dict:
    rows = _metric_rows(posts["slots"])
    scores = score_posts(rows)
    by_theme: dict[str, list[float]] = {}
    for r, sc in zip(rows, scores):
        by_theme.setdefault(r["theme"], []).append(sc)
    raw = {}
    for t in state.THEMES:
        vals = by_theme.get(t, [])
        n = len(vals)
        mean = (sum(vals) + 0.5 * 2) / (n + 2)        # media 'encolhida' para 0,5 quando ha poucos dados
        bonus = 0.25 / math.sqrt(n + 1)                # pouco testado ganha bonus de curiosidade
        raw[t] = math.exp(4 * (mean + bonus))
    total = sum(raw.values())
    w = {t: raw[t] / total for t in state.THEMES}
    for _ in range(20):                                # aplica piso e teto e renormaliza
        w = {t: min(MAX_SHARE, max(MIN_SHARE, v)) for t, v in w.items()}
        s = sum(w.values())
        w = {t: v / s for t, v in w.items()}
    learn["weights"] = {t: round(v, 4) for t, v in w.items()}
    learn["history"].append({
        "date": today.isoformat(), "posts_measured": len(rows),
        "theme_scores": {t: round(sum(v) / len(v), 3) for t, v in by_theme.items()},
        "theme_posts": {t: len(v) for t, v in by_theme.items()}, "weights": learn["weights"],
    })
    return learn


def plan_days(posts: dict, learn: dict, days: list[date], seed: int) -> int:
    """Cria os horarios dos dias pedidos (que ainda nao tem agenda). Retorna quantos foram criados."""
    rng = random.Random(seed)
    existing = {s["id"] for s in posts["slots"]}
    weights = learn["weights"]
    plan: list[tuple[date, str]] = []
    for d in days:
        for hhmm in state.SLOT_TIMES[state.reels_per_day(d)]:
            plan.append((d, hhmm))
    n = len(plan)
    # cota por tema (arredondamento justo) e sorteio sem repetir tema no mesmo dia nem em seguida
    quota = {t: weights.get(t, 0) * n for t in state.THEMES}
    counts = {t: int(q) for t, q in quota.items()}
    rest = sorted(state.THEMES, key=lambda t: -(quota[t] - counts[t]) + rng.random() * 1e-6)
    for t in rest[: n - sum(counts.values())]:
        counts[t] += 1
    bag = [t for t, c in counts.items() for _ in range(c)]

    def bad(seq: list[str]) -> int:  # tema repetido no mesmo dia ou logo em seguida
        n_bad = sum(a == b for a, b in zip(seq, seq[1:]))
        days: dict[date, list[str]] = {}
        for (d, _), t in zip(plan, seq):
            days.setdefault(d, []).append(t)
        return n_bad + sum(len(v) - len(set(v)) for v in days.values())

    best = bag[:]
    for _ in range(3000):
        rng.shuffle(bag)
        if bad(bag) < bad(best):
            best = bag[:]
        if bad(best) == 0:
            break
    made = 0
    for (d, hhmm), pick in zip(plan, best):
        sid = f"{d.isoformat()}T{hhmm}"
        if sid in existing:
            continue
        posts["slots"].append({"id": sid, "at": state.slot_at(d, hhmm).isoformat(), "theme": pick,
                               "status": "pending"})
        made += 1
    posts["slots"].sort(key=lambda s: s["at"])
    return made


def next_week(today: date) -> list[date]:
    monday = today + timedelta(days=(7 - today.weekday()) % 7 or 7)
    return [monday + timedelta(days=k) for k in range(7)]


def initial_plan(posts: dict, learn: dict) -> int:
    """Primeira agenda (antes de existir qualquer dado): 24/12 ate o domingo 03/01, todos os temas em rodizio."""
    days = [state.START + timedelta(days=k) for k in range((date(2027, 1, 3) - state.START).days + 1)]
    made = plan_days(posts, learn, days, seed=2412)
    first_debut(posts)
    return made


def first_debut(posts: dict) -> None:
    """A estreia e sempre o formato aprovado no piloto: 'Quem e esse jogador?' (trajetoria)."""
    slots = posts["slots"]
    k = next((i for i, s in enumerate(slots) if s["theme"] == "trajetoria"), None)
    if slots and k is not None and k != 0:
        slots[0]["theme"], slots[k]["theme"] = slots[k]["theme"], slots[0]["theme"]


def sunday_due(posts: dict, now_brt: datetime) -> bool:
    """Domingo a partir das 20h: se a semana seguinte ainda nao tem agenda, e hora do analista."""
    if now_brt.weekday() != 6 or now_brt.hour < 20:
        return False
    nxt = next_week(now_brt.date())
    return not any(s["id"].startswith(nxt[0].isoformat()) for s in posts["slots"])
