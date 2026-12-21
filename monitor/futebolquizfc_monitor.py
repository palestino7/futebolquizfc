"""Futebol Quiz FC - Monitor (painel do perfil para Windows).

Mostra em uma tela so: se a automacao esta rodando, os Reels de hoje, a agenda, os numeros de cada Reel,
quem ganhou o trofeu do juiz e o que o analista de domingo aprendeu. Problemas aparecem no topo.

Nao tem senha nem chave nenhuma dentro: le so arquivos publicos do repositorio (o estado do perfil, que nao
contem respostas) e a lista publica de execucoes do GitHub. Usa so a biblioteca padrao do Python.
"""

from __future__ import annotations

import contextlib
import json
import sys
import threading
import tkinter as tk
import urllib.request
import webbrowser
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

APP_NAME = "Futebol Quiz FC - Monitor"
REPO = "palestino7/futebolquizfc"
RAW = f"https://raw.githubusercontent.com/{REPO}/main/state"
UA = {"User-Agent": "futebolquizfc-monitor", "Cache-Control": "no-cache"}
BRT = timezone(timedelta(hours=-3), "BRT")
SCALE = 1.0
THEME_NAMES = {
    "trajetoria": "Quem é esse jogador?", "que_final": "Que final foi essa?", "quem_jogou_mais": "Quem jogou mais?",
    "que_time": "Que time é esse?", "que_estadio": "Que estádio é esse?", "nunca_jogou": "Em que time ele nunca jogou?",
    "verdade_mentira": "Verdade ou mentira", "jogaram_juntos": "Em que time eles jogaram juntos?",
    "quiz": "Pergunta de craque", "que_ano": "Que ano foi esse?",
}
STATUS = {"published": "✔ publicado", "pending": "agendado", "publishing": "publicando…", "missed": "✖ perdido",
          "failed": "✖ falhou", "dry": "ensaio"}
OK, INFO, WARN, CRIT = "ok", "info", "warn", "crit"
COLORS = {OK: "#1e9e5a", INFO: "#5b6b7a", WARN: "#d98a00", CRIT: "#d93636"}
BG, CARD, TEXT, MUTED, GREEN = "#eef3ef", "#ffffff", "#17261d", "#5b6b62", "#0f6b45"


def px(n: float) -> int:
    return int(round(n * SCALE))


def get_json(url: str) -> dict | list:
    req = urllib.request.Request(url + ("&" if "?" in url else "?") + f"t={int(datetime.now().timestamp())}",
                                 headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def ts(v: str | None) -> datetime | None:
    if not v:
        return None
    with contextlib.suppress(ValueError):
        d = datetime.fromisoformat(v.replace("Z", "+00:00").replace("+0000", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=UTC)
    return None


def brt(d: datetime | None, fmt: str = "%d/%m %H:%M") -> str:
    return d.astimezone(BRT).strftime(fmt) if d else "—"


def ago(d: datetime | None) -> str:
    if not d:
        return "nunca"
    m = int((datetime.now(UTC) - d).total_seconds() // 60)
    if m < 1:
        return "agora"
    if m < 60:
        return f"há {m} min"
    if m < 48 * 60:
        return f"há {m // 60} h"
    return f"há {m // 1440} dias"


def num(v) -> str:
    if v is None:
        return "—"
    v = float(v)
    return f"{v / 1000:.1f} mil".replace(".", ",") if v >= 1000 else f"{int(v)}"


def phase(d) -> int:
    from datetime import date
    if d < date(2027, 1, 4):
        return 1
    return 2 if d < date(2027, 1, 11) else 3


class Data:
    def __init__(self) -> None:
        self.issues: list[tuple[str, str]] = []
        self.posts, self.learn, self.acct, self.runs, self.error = {}, {}, {}, [], None

    def load(self) -> Data:
        try:
            self.posts = get_json(f"{RAW}/posts.json")
        except Exception as exc:  # noqa: BLE001
            self.error = f"não consegui ler o estado ({exc})"
            self.posts = {"slots": []}
        for name, attr in (("learning.json", "learn"), ("account.json", "acct")):
            with contextlib.suppress(Exception):
                setattr(self, attr, get_json(f"{RAW}/{name}"))
        with contextlib.suppress(Exception):
            r = get_json(f"https://api.github.com/repos/{REPO}/actions/workflows/rodada.yml/runs?per_page=15")
            self.runs = r.get("workflow_runs", [])
        self.check()
        return self

    def check(self) -> None:
        now = datetime.now(UTC)
        if self.error:
            self.issues.append((CRIT, self.error))
        if not self.runs:
            self.issues.append((WARN, "Não consegui ver as execuções no GitHub (sem internet ou limite da API)."))
        else:
            done = [r for r in self.runs if r.get("status") == "completed"]
            last = done[0] if done else None
            if last and last.get("conclusion") == "failure":
                self.issues.append((CRIT, f"A última rodada falhou ({ago(ts(last.get('updated_at')))}). "
                                          "Clique em 'GitHub Actions' para ver o erro, ou copie o diagnóstico."))
            lt = ts(self.runs[0].get("created_at"))
            if lt and now - lt > timedelta(hours=2):
                self.issues.append((CRIT, f"A automação não roda {ago(lt)}. O despertador pode ter parado."))
        for s in self.posts.get("slots", []):
            at = ts(s.get("at"))
            if at and now - timedelta(hours=48) < at < now:
                if s.get("status") in ("failed", "missed"):
                    self.issues.append((CRIT, f"O Reel de {brt(at)} não saiu ({STATUS[s['status']]})."))
                if s.get("fb_error"):
                    self.issues.append((WARN, f"O Reel de {brt(at)} saiu no Instagram mas não no Facebook."))
        ac = ts(self.acct.get("checked_at")) if self.acct else None
        if ac and now - ac > timedelta(hours=3):
            self.issues.append((WARN, f"Conexão com o Instagram não confirmada {ago(ac)}."))


class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.data: Data | None = None
        root.title(APP_NAME)
        root.configure(bg=BG)
        w = min(px(1180), int(root.winfo_screenwidth() * 0.95))
        h = min(px(900), int(root.winfo_screenheight() * 0.9))
        root.geometry(f"{w}x{h}")
        with contextlib.suppress(tk.TclError):
            ico = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "icon.ico"
            if ico.exists():
                root.iconbitmap(default=str(ico))
        self._build()
        self.refresh()
        self.root.after(5 * 60 * 1000, self._auto)

    def _auto(self) -> None:
        self.refresh()
        self.root.after(5 * 60 * 1000, self._auto)

    def _build(self) -> None:
        top = tk.Frame(self.root, bg=GREEN, padx=px(18), pady=px(12))
        top.pack(fill="x")
        tk.Label(top, text="FUTEBOL QUIZ FC", fg="white", bg=GREEN, font=("Segoe UI Black", 18)).pack(side="left")
        tk.Label(top, text="  monitor @futebolquizfc", fg="#cfe8da", bg=GREEN, font=("Segoe UI", 12)).pack(side="left")
        for txt, cmd in (("Copiar diagnóstico", self.copy_report),
                         ("Instagram", lambda: webbrowser.open("https://www.instagram.com/futebolquizfc/")),
                         ("GitHub Actions", lambda: webbrowser.open(f"https://github.com/{REPO}/actions")),
                         ("Atualizar", self.refresh)):
            tk.Button(top, text=txt, command=cmd, font=("Segoe UI Semibold", 10), relief="flat", bg="#1d8a5c",
                      fg="white", activebackground="#27a06d", activeforeground="white", padx=px(12), pady=px(4),
                      cursor="hand2").pack(side="right", padx=px(4))
        self.banner = tk.Frame(self.root, bg=COLORS[INFO], padx=px(18), pady=px(10))
        self.banner.pack(fill="x")
        self.b_title = tk.Label(self.banner, text="Verificando…", fg="white", bg=COLORS[INFO],
                                font=("Segoe UI Black", 20))
        self.b_title.pack(side="left")
        self.b_sub = tk.Label(self.banner, text="", fg="white", bg=COLORS[INFO], font=("Segoe UI", 11))
        self.b_sub.pack(side="right")
        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(outer, bg=BG, highlightthickness=0)
        sb = tk.Scrollbar(outer, orient="vertical", command=self.canvas.yview)
        self.body = tk.Frame(self.canvas, bg=BG)
        self.body.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        win = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(win, width=e.width))
        self.canvas.configure(yscrollcommand=sb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.root.bind_all("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-e.delta / 120), "units"))

    def card(self, parent: tk.Widget, title: str) -> tk.Frame:
        f = tk.Frame(parent, bg=CARD, padx=px(16), pady=px(12), highlightbackground="#d3ded7", highlightthickness=1)
        tk.Label(f, text=title, bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 13), anchor="w").pack(fill="x",
                                                                                                    pady=(0, px(6)))
        return f

    def row(self, parent: tk.Widget, label: str, value: str, level: str = INFO, link: str | None = None) -> None:
        r = tk.Frame(parent, bg=CARD)
        r.pack(fill="x", pady=px(2))
        tk.Label(r, text="●", fg=COLORS[level], bg=CARD, font=("Segoe UI", 11)).pack(side="left")
        tk.Label(r, text=f" {label}", fg=MUTED, bg=CARD, font=("Segoe UI", 10), width=24, anchor="w").pack(side="left")
        v = tk.Label(r, text=value, fg="#0b62c4" if link else (TEXT if level in (OK, INFO) else COLORS[level]),
                     bg=CARD, font=("Segoe UI Semibold", 10, "underline" if link else ""), anchor="w",
                     justify="left", wraplength=px(330), cursor="hand2" if link else "")
        v.pack(side="left", fill="x")
        if link:
            v.bind("<Button-1>", lambda e, u=link: webbrowser.open(u))

    def table(self, parent: tk.Widget, rows: list[tuple], widths: list[int], header: tuple | None = None) -> None:
        for k, cols in enumerate(([header] if header else []) + rows):
            r = tk.Frame(parent, bg=CARD)
            r.pack(fill="x", pady=1)
            for j, (txt, w) in enumerate(zip(cols, widths)):
                link = None
                if isinstance(txt, tuple):
                    txt, link = txt
                lab = tk.Label(r, text=txt, bg=CARD, fg=MUTED if (header and k == 0) else ("#0b62c4" if link else TEXT),
                               font=("Segoe UI Semibold" if j == 0 or (header and k == 0) else "Segoe UI", 10),
                               width=w, anchor="w", cursor="hand2" if link else "")
                lab.pack(side="left")
                if link:
                    lab.bind("<Button-1>", lambda e, u=link: webbrowser.open(u))

    def render(self, d: Data) -> None:
        self.data = d
        for w in self.body.winfo_children():
            w.destroy()
        lvl = CRIT if any(x == CRIT for x, _ in d.issues) else WARN if any(x == WARN for x, _ in d.issues) else OK
        for w in (self.banner, self.b_title, self.b_sub):
            w.configure(bg=COLORS[lvl])
        self.b_title.configure(text={OK: "✔  TUDO FUNCIONANDO", WARN: "⚠  ATENÇÃO", CRIT: "✖  PROBLEMA"}[lvl])
        self.b_sub.configure(text=f"Atualizado {datetime.now(BRT).strftime('%d/%m %H:%M:%S')} (Brasília)")
        now = datetime.now(UTC)
        today = now.astimezone(BRT).date()
        slots = d.posts.get("slots", [])
        pub = [s for s in slots if s.get("status") == "published"]

        att = self.card(self.body, "O que merece atenção")
        att.pack(fill="x", padx=px(16), pady=(px(14), px(8)))
        if not d.issues:
            tk.Label(att, text="Nenhum problema encontrado. ✔", bg=CARD, fg=COLORS[OK],
                     font=("Segoe UI Semibold", 11), anchor="w").pack(fill="x")
        for level, text in d.issues:
            tk.Label(att, text="●  " + text, fg=COLORS[level] if level == CRIT else TEXT, bg=CARD, anchor="w",
                     font=("Segoe UI Semibold" if level == CRIT else "Segoe UI", 10), justify="left",
                     wraplength=px(1050)).pack(fill="x", pady=px(2))

        grid = tk.Frame(self.body, bg=BG)
        grid.pack(fill="both", expand=True, padx=px(10))
        grid.columnconfigure(0, weight=1, uniform="c")
        grid.columnconfigure(1, weight=1, uniform="c")

        c1 = self.card(grid, "Automação")
        c1.grid(row=0, column=0, sticky="nsew", padx=px(6), pady=px(6))
        if d.runs:
            last = d.runs[0]
            st = last.get("conclusion") or last.get("status")
            self.row(c1, "Última rodada", f"{ago(ts(last.get('created_at')))} · "
                     f"{'ok' if st == 'success' else 'rodando' if st in ('in_progress', 'queued') else st}",
                     OK if st in ("success", "in_progress", "queued") else CRIT, last.get("html_url"))
            fails = sum(1 for r in d.runs if r.get("conclusion") == "failure")
            self.row(c1, "Falhas (últimas 15)", str(fails), OK if fails == 0 else WARN if fails < 3 else CRIT)
        nxt = next((s for s in slots if s.get("status") == "pending"), None)
        self.row(c1, "Próximo Reel", f"{brt(ts(nxt['at']), '%d/%m às %H:%M')} · "
                 f"{THEME_NAMES.get(nxt['theme'], nxt['theme'])}" if nxt else "sem agenda", OK if nxt else WARN)
        ph = phase(today)
        self.row(c1, "Ritmo atual", f"{ph} Reel{'s' if ph > 1 else ''} por dia" + (" (teto)" if ph == 3 else ""))

        c2 = self.card(grid, "Perfil @futebolquizfc")
        c2.grid(row=0, column=1, sticky="nsew", padx=px(6), pady=px(6))
        a = d.acct or {}
        self.row(c2, "Seguidores", num(a.get("followers_count")), OK if a else INFO,
                 "https://www.instagram.com/futebolquizfc/")
        self.row(c2, "Posts no perfil", num(a.get("media_count")))
        self.row(c2, "Reels publicados pela automação", str(len(pub)))
        wins = sum(1 for s in pub if (s.get("judge") or {}).get("winner"))
        self.row(c2, "Troféus entregues pelo juiz", f"{wins} de {len(pub)}")
        self.row(c2, "Conexão conferida", ago(ts(a.get("checked_at"))) if a else "ainda não")

        c3 = self.card(self.body, "Hoje")
        c3.pack(fill="x", padx=px(16), pady=px(6))
        rows = []
        for s in slots:
            at = ts(s["at"])
            if at and at.astimezone(BRT).date() == today:
                rows.append((brt(at, "%H:%M"), THEME_NAMES.get(s["theme"], s["theme"]), STATUS.get(s["status"], s["status"]),
                             ("abrir no Instagram", s["permalink"]) if s.get("permalink") else ""))
        if rows:
            self.table(c3, rows, [8, 28, 16, 22])
        else:
            tk.Label(c3, text="Nenhum Reel marcado para hoje.", bg=CARD, fg=MUTED, font=("Segoe UI", 10),
                     anchor="w").pack(fill="x")

        c4 = self.card(self.body, "Últimos Reels (números de 24h e 72h)")
        c4.pack(fill="x", padx=px(16), pady=px(6))
        rows = []
        for s in sorted(pub, key=lambda s: s.get("published_at", ""), reverse=True)[:12]:
            m = (s.get("metrics") or {})
            mm = m.get("72h") or m.get("24h") or {}
            tag = "72h" if m.get("72h") else "24h" if m.get("24h") else "—"
            win = (s.get("judge") or {}).get("winner")
            rows.append(((brt(ts(s["published_at"])), s.get("permalink")) if s.get("permalink")
                         else brt(ts(s["published_at"])),
                         THEME_NAMES.get(s["theme"], s["theme"]), num(mm.get("views") or mm.get("reach")),
                         num(mm.get("likes")), num(mm.get("comments")), num(mm.get("shares")), num(mm.get("saved")),
                         tag, f"@{win}" if win else "ninguém ainda"))
        if rows:
            self.table(c4, rows, [12, 22, 9, 8, 10, 10, 8, 6, 20],
                       ("Quando", "Tema", "Views", "Curtidas", "Coment.", "Envios", "Salvos", "Idade", "1º acerto"))
        else:
            tk.Label(c4, text="Nenhum Reel publicado ainda. O primeiro sai em 24/12 às 19h.", bg=CARD, fg=MUTED,
                     font=("Segoe UI", 10), anchor="w").pack(fill="x")

        c5 = self.card(self.body, "Analista de domingo (o que está funcionando)")
        c5.pack(fill="x", padx=px(16), pady=px(6))
        hist = (d.learn or {}).get("history") or []
        weights = (d.learn or {}).get("weights") or {}
        if hist:
            h = hist[-1]
            tk.Label(c5, text=f"Última análise: {h['date']} · {h['posts_measured']} Reels medidos. A barra é a "
                              "fatia de cada tema na semana seguinte.", bg=CARD, fg=MUTED, font=("Segoe UI", 10),
                     anchor="w").pack(fill="x", pady=(0, px(6)))
        else:
            tk.Label(c5, text="Primeira análise no domingo 03/01 à noite. Até lá, todos os temas são testados "
                              "por igual.", bg=CARD, fg=MUTED, font=("Segoe UI", 10), anchor="w").pack(fill="x")
        top_w = max(weights.values()) if weights else 1
        for t, w in sorted(weights.items(), key=lambda x: -x[1]):
            r = tk.Frame(c5, bg=CARD)
            r.pack(fill="x", pady=1)
            tk.Label(r, text=THEME_NAMES.get(t, t), bg=CARD, fg=TEXT, font=("Segoe UI", 10), width=24,
                     anchor="w").pack(side="left")
            bar = tk.Canvas(r, height=px(14), bg="#e3ebe6", highlightthickness=0, width=px(420))
            bar.pack(side="left", padx=px(6))
            bar.create_rectangle(0, 0, int(px(420) * w / top_w), px(14), fill=COLORS[OK], width=0)
            tk.Label(r, text=f"{w * 100:.0f}%", bg=CARD, fg=MUTED, font=("Segoe UI", 10)).pack(side="left")

        c6 = self.card(self.body, "Próximos Reels")
        c6.pack(fill="x", padx=px(16), pady=(px(6), px(16)))
        rows = [(brt(ts(s["at"]), "%a %d/%m %H:%M").replace("Mon", "seg").replace("Tue", "ter").replace("Wed", "qua")
                 .replace("Thu", "qui").replace("Fri", "sex").replace("Sat", "sáb").replace("Sun", "dom"),
                 THEME_NAMES.get(s["theme"], s["theme"]))
                for s in slots if s.get("status") == "pending"][:14]
        if rows:
            self.table(c6, rows, [20, 30])
        else:
            tk.Label(c6, text="Agenda vazia: ela é criada na primeira rodada e todo domingo à noite.", bg=CARD,
                     fg=MUTED, font=("Segoe UI", 10), anchor="w").pack(fill="x")

    def refresh(self) -> None:
        self.b_title.configure(text="Verificando…")
        for w in (self.banner, self.b_title, self.b_sub):
            w.configure(bg=COLORS[INFO])
        threading.Thread(target=lambda: (lambda d: self.root.after(0, lambda: self.render(d)))(Data().load()),
                         daemon=True).start()

    def copy_report(self) -> None:
        d = self.data
        if not d:
            return
        lines = [f"FUTEBOL QUIZ FC - {datetime.now(BRT).strftime('%d/%m/%Y %H:%M')}", ""]
        lines += [f"[{lvl.upper()}] {t}" for lvl, t in d.issues] or ["Sem problemas."]
        if d.runs:
            lines.append(f"Última rodada: {d.runs[0].get('conclusion') or d.runs[0].get('status')} "
                         f"{d.runs[0].get('html_url')}")
        for s in d.posts.get("slots", [])[-30:]:
            lines.append(f"{s['id']} {s['theme']} {s['status']} {s.get('fb_error', '')}".strip())
        self.root.clipboard_clear()
        self.root.clipboard_append("\n".join(lines))
        self.b_sub.configure(text="Diagnóstico copiado! Cole na conversa com o Claude.")


def main() -> None:
    global SCALE
    if sys.platform == "win32":
        import ctypes
        with contextlib.suppress(AttributeError, OSError):
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
    root = tk.Tk()
    SCALE = max(1.0, root.winfo_fpixels("1i") / 96.0)
    root.tk.call("tk", "scaling", root.winfo_fpixels("1i") / 72.0)
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
