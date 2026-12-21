"""Rodada automatica (GitHub Actions, aos 25 e 55 minutos de cada hora):

1. primeira vez: cria a agenda ate o domingo 03/01
2. domingo a noite: analista darwiniano mede a semana e monta a proxima (1, 2 ou 3 Reels por dia)
3. post na hora: escolhe o assunto, renderiza o Reel, publica no Instagram e no Facebook
4. juiz: responde so a primeira pessoa que acertar (e oculta ofensa ou spam)
5. metricas: guarda os numeros de cada Reel com 24h e com 72h de vida

Travas de seguranca: nunca mais Reels por dia do que a fase permite, nunca dois Reels com menos de 3h
de intervalo, e post atrasado demais e cancelado (para nao embolar os horarios).
"""

from __future__ import annotations

import argparse
import zlib
import random
import sys
import traceback
from datetime import datetime, timedelta
from pathlib import Path

from fqfc import judge, planner, state
from fqfc.config import ROOT, need

DUE_AHEAD = timedelta(minutes=25)     # comeca ate 25 min antes do horario (render e upload levam uns minutos)
MAX_LATE = timedelta(hours=2)
MIN_GAP = timedelta(hours=3)
TAG = "🏆 O primeiro a acertar leva o troféu."


def caption(quiz) -> str:
    lines = [quiz.question] + (["", TAG] if quiz.accepts else [])  # debate (sem resposta certa): sem trofeu
    if quiz.credits:
        lines += ["", "Fotos: " + " · ".join(c.removeprefix("📷 ") for c in quiz.credits) + " (editadas)"]
    lines += ["", " ".join(quiz.hashtags[:5])]
    return "\n".join(lines)


def log(*a) -> None:
    print(*a, flush=True)


def due_slot(posts: dict, now: datetime) -> dict | None:
    published = [datetime.fromisoformat(s["published_at"]) for s in posts["slots"] if s.get("published_at")]
    last = max(published) if published else None
    for s in posts["slots"]:
        if s["status"] != "pending":
            continue
        at = datetime.fromisoformat(s["at"])
        if at - DUE_AHEAD > now:
            return None
        if now - at > MAX_LATE:
            s["status"] = "missed"
            log(f"horario {s['id']} passou do limite: cancelado")
            continue
        day = at.astimezone(state.BRT).date()
        today_count = sum(1 for p in published if p.astimezone(state.BRT).date() == day)
        if today_count >= state.reels_per_day(day):
            s["status"] = "missed"
            log(f"{s['id']}: limite do dia ja atingido")
            continue
        if last and now - last < MIN_GAP:
            log(f"{s['id']}: ultimo Reel foi ha menos de 3h, espero")
            return None
        return s
    return None


def publish(slot: dict, posts: dict, meta, dry: bool, out_dir: Path) -> None:
    from fqfc.audio import TTS
    from fqfc.pick import Picker
    from fqfc.render import Renderer

    now_brt = state.now().astimezone(state.BRT)
    used = posts.setdefault("used", {})
    picker = Picker(used, now_brt.date(), seed=zlib.crc32(slot["id"].encode()))
    quiz = None
    order = [slot["theme"]] + [t for t in sorted(state.THEMES, key=lambda _: random.random()) if t != slot["theme"]]
    order = [t for t in order if t in state.APPROVED or (dry and t == slot["theme"])]  # so formato aprovado
    for theme in order:
        log(f"montando tema {theme}...")
        try:
            quiz = picker.make(theme)
        except Exception:  # noqa: BLE001 - tema com problema cede a vez para outro
            traceback.print_exc()
            quiz = None
        if quiz:
            break
    if not quiz:
        raise RuntimeError("nenhum tema conseguiu montar um quiz")
    renderer = Renderer(TTS(need("GEMINI_API_KEY"), ROOT / ".cache" / "tts"), ROOT / ".cache" / "work")
    video = out_dir / f"{slot['id'].replace(':', '')}.mp4"
    info = renderer.render(quiz.reel, video, previews=out_dir)
    cap = caption(quiz)
    log(f"Reel pronto: tema={quiz.theme} duracao={info['duration']}s")
    slot.update({"theme": quiz.theme, "duration": info["duration"], "difficulty": quiz.difficulty,
                 "accept_hashes": judge.accept_hashes(quiz.accepts), "reject_hashes": judge.accept_hashes(quiz.rejects),
                 "question": quiz.question})
    if dry:
        log("(ensaio: nao publiquei)\n" + cap)
        slot["status"] = "dry"
        return
    slot["status"] = "publishing"
    slot["caption"] = cap
    state.save(state.POSTS, posts)            # se cair no meio, a proxima rodada acha o post pela legenda
    ig = meta.ig_publish_reel(video, cap)
    slot.update({"ig_id": ig["id"], "permalink": ig.get("permalink"), "status": "published",
                 "published_at": state.now().isoformat()})
    used[state.h(quiz.key)] = now_brt.date().isoformat()
    log(f"publicado no Instagram: {ig.get('permalink')}")
    try:
        slot["fb_id"] = meta.fb_publish_reel(video, cap)
        log("publicado no Facebook")
    except Exception as exc:  # noqa: BLE001 - Facebook falhar nao desfaz o Instagram
        slot["fb_error"] = str(exc)[:200]
        log(f"Facebook falhou: {exc}")


def collect_metrics(posts: dict, meta, now: datetime) -> None:
    for s in posts["slots"]:
        if s.get("status") != "published" or not s.get("ig_id"):
            continue
        age = now - datetime.fromisoformat(s["published_at"])
        m = s.setdefault("metrics", {})
        for label, need_age in (("24h", timedelta(hours=24)), ("72h", timedelta(hours=72))):
            if label not in m and age >= need_age:
                try:
                    m[label] = meta.ig_insights(s["ig_id"])
                    log(f"metricas {label} de {s['id']}: {m[label]}")
                except Exception as exc:  # noqa: BLE001
                    log(f"metricas de {s['id']} falharam: {exc}")


def run_judge(posts: dict, meta, now: datetime, username: str) -> None:
    rng = random.Random(now.timestamp())
    for s in posts["slots"]:
        if s.get("status") != "published" or not s.get("ig_id"):
            continue
        if now - datetime.fromisoformat(s["published_at"]) > timedelta(days=7):
            continue
        try:
            res = judge.judge_post(meta, s, username, rng)
            if res["winner"]:
                log(f"juiz: {s['id']} -> primeiro acerto de @{res['winner']}")
            if res["hidden"]:
                log(f"juiz: {res['hidden']} comentario(s) ofensivo(s) ocultado(s) em {s['id']}")
        except Exception as exc:  # noqa: BLE001
            log(f"juiz falhou em {s['id']}: {exc}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="renderiza mas nao publica")
    ap.add_argument("--force", help="publica agora o horario com esse id (teste manual)")
    ap.add_argument("--theme", help="so no ensaio: testa este tema")
    args = ap.parse_args()
    now = state.now()
    posts, learn = state.posts(), state.learning()
    if not posts["slots"]:
        log(f"agenda inicial: {planner.initial_plan(posts, learn)} Reels")
    now_brt = now.astimezone(state.BRT)
    if planner.sunday_due(posts, now_brt):
        learn = planner.analyze(posts, learn, now_brt.date())
        made = planner.plan_days(posts, learn, planner.next_week(now_brt.date()), seed=now_brt.toordinal())
        log(f"analista de domingo: pesos {learn['weights']} | {made} Reels na semana que vem")
        state.save(state.LEARNING, learn)
    meta = None
    if not args.dry:
        from fqfc.meta import Meta
        meta = Meta(need("META_ACCESS_TOKEN"), need("IG_USER_ID"), need("FB_PAGE_ID"))
    for s in posts["slots"]:  # rodada anterior caiu no meio da publicacao: confere no Instagram antes de refazer
        if s.get("status") == "publishing" and meta:
            found = meta.find_by_caption(s.get("caption", ""))
            if found:
                s.update({"status": "published", "ig_id": found["id"], "permalink": found.get("permalink"),
                          "published_at": found.get("timestamp", now.isoformat()).replace("+0000", "+00:00")})
                log(f"{s['id']}: ja estava publicado, so atualizei o registro")
            else:
                s["status"] = "pending"
    slot = next((s for s in posts["slots"] if s["id"] == args.force), None) if args.force else due_slot(posts, now)
    if args.dry:  # ensaio nunca mexe na agenda real
        import copy
        slot = copy.deepcopy(slot) if slot else {"id": "ensaio", "theme": args.theme or "trajetoria",
                                                  "status": "pending"}
        if args.theme:
            slot["theme"] = args.theme
    code = 0
    if slot:
        try:
            out = ROOT / "out"
            out.mkdir(exist_ok=True)
            publish(slot, posts, meta, args.dry, out)
            if args.dry:
                return 0
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            slot["errors"] = slot.get("errors", 0) + 1
            if slot["errors"] >= 3:
                slot["status"] = "failed"
            elif slot.get("status") == "publishing":
                slot["status"] = "pending"
            code = 1
        state.save(state.POSTS, posts)
    if meta:
        try:
            acct = meta.ig_account()
            state.save(state.STATE / "account.json", {**acct, "checked_at": now.isoformat()})
            run_judge(posts, meta, now, acct.get("username", "futebolquizfc"))
        except Exception as exc:  # noqa: BLE001
            log(f"conta/juiz: {exc}")
            code = 1
        collect_metrics(posts, meta, now)
    state.save(state.POSTS, posts)
    return code


if __name__ == "__main__":
    sys.exit(main())
