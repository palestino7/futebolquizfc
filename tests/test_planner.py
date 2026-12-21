from collections import Counter
from datetime import date, datetime

from fqfc import planner, state


def fresh():
    return {"start": "2026-12-24", "slots": []}, {"weights": {t: 0.1 for t in state.THEMES}, "history": []}


def test_ritmo_1_2_3():
    assert state.reels_per_day(date(2026, 12, 24)) == 1
    assert state.reels_per_day(date(2027, 1, 3)) == 1
    assert state.reels_per_day(date(2027, 1, 4)) == 2
    assert state.reels_per_day(date(2027, 1, 10)) == 2
    assert state.reels_per_day(date(2027, 1, 11)) == 3
    assert state.reels_per_day(date(2028, 6, 1)) == 3


def test_agenda_inicial_e_sem_tema_repetido_seguido():
    posts, learn = fresh()
    n = planner.initial_plan(posts, learn)
    assert n == 11  # 24/12 a 03/01, 1 por dia
    themes = [s["theme"] for s in posts["slots"]]
    assert all(a != b for a, b in zip(themes, themes[1:]))
    assert len(set(themes)) == 10
    assert all(s["at"].endswith("19:00:00-03:00") for s in posts["slots"])


def test_domingo_monta_semana_com_3_por_dia_e_espacamento():
    posts, learn = fresh()
    planner.plan_days(posts, learn, planner.next_week(date(2027, 1, 10)), seed=1)
    by_day = Counter(s["id"][:10] for s in posts["slots"])
    assert set(by_day.values()) == {3}
    for d in by_day:
        hs = sorted(int(s["id"][11:13]) for s in posts["slots"] if s["id"].startswith(d))
        assert all(b - a >= 4 for a, b in zip(hs, hs[1:]))
        assert len({s["theme"] for s in posts["slots"] if s["id"].startswith(d)}) == 3


def test_analista_favorece_quem_bombou_sem_matar_ninguem():
    posts, learn = fresh()
    for i, t in enumerate(state.THEMES * 2):
        good = t == "quem_jogou_mais"
        posts["slots"].append({"id": f"x{i}", "theme": t, "status": "published", "duration": 15,
                               "metrics": {"72h": {"views": 5000 if good else 300 + i, "reach": 4000 if good else 250,
                                                   "ig_reels_avg_watch_time": 12000 if good else 4000,
                                                   "shares": 40 if good else 1, "saved": 20 if good else 1,
                                                   "comments": 30 if good else 2, "likes": 200 if good else 10}}})
    learn = planner.analyze(posts, learn, date(2027, 1, 3))
    w = learn["weights"]
    assert max(w, key=w.get) == "quem_jogou_mais"
    assert min(w.values()) >= planner.MIN_SHARE - 1e-9
    assert abs(sum(w.values()) - 1) < 1e-6


def test_domingo_so_depois_das_20h():
    posts, _ = fresh()
    assert not planner.sunday_due(posts, datetime(2027, 1, 3, 19, 0, tzinfo=state.BRT))
    assert planner.sunday_due(posts, datetime(2027, 1, 3, 20, 10, tzinfo=state.BRT))
