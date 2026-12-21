"""Motor de video dos Reels (1080x1920, 30 fps): o mesmo visual aprovado no piloto, para todos os temas.

Um Reel = titulo (2 linhas) + passos narrados (cada um com seu desenho) + climax (pergunta, sem resposta) + emenda
no inicio (loop). Os temas so descrevem os passos; fundo, titulo, tempo da voz, trilha e codificacao ficam aqui.
"""

from __future__ import annotations

import math
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from fqfc.audio import SR, TTS, mix_track, write_wav

W, H, FPS = 1080, 1920, 30
FONTS = Path(__file__).parent / "assets" / "fonts"
BG_TOP, BG_BOT = (22, 104, 68), (11, 70, 45)
ACCENT = (255, 214, 74)
WHITE = (255, 255, 255)
INK = (13, 84, 54)
SAFE_TOP, SAFE_BOTTOM = 250, 1480  # areas que o Instagram cobre com a interface


@lru_cache(maxsize=64)
def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / f"Montserrat-{weight}.ttf"), size=size)


def ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def ease_back(x: float) -> float:
    x = min(1.0, max(0.0, x))
    c = 1.4
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def clamp01(x: float) -> float:
    return min(1.0, max(0.0, x))


def scaled(im: Image.Image, s: float) -> Image.Image:
    if abs(s - 1) < 0.005:
        return im
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)


def with_alpha(im: Image.Image, alpha: float) -> Image.Image:
    if alpha >= 0.999:
        return im
    out = im.copy()
    out.putalpha(im.getchannel("A").point(lambda v: int(v * max(0.0, alpha))))
    return out


def put(img: Image.Image, im: Image.Image, cx: float, cy: float, alpha: float = 1.0) -> None:
    if alpha <= 0.003:
        return
    im = with_alpha(im, alpha)
    x, y = int(cx - im.width / 2), int(cy - im.height / 2)
    # recorta o que sair da tela (alpha_composite nao aceita posicao negativa)
    sx, sy = max(0, -x), max(0, -y)
    if sx or sy or x + im.width > W or y + im.height > H:
        im = im.crop((sx, sy, min(im.width, W - x), min(im.height, H - y)))
        x, y = max(0, x), max(0, y)
        if im.width <= 0 or im.height <= 0:
            return
    img.alpha_composite(im, (x, y))


@lru_cache(maxsize=512)
def text_img(s: str, weight: str, size: int, fill: tuple[int, int, int], max_w: int = W - 140) -> Image.Image:
    f = font(weight, size)
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    while size > 40 and probe.textlength(s, font=f) > max_w:
        size -= 4
        f = font(weight, size)
    bb = probe.textbbox((0, 0), s, font=f)
    im = Image.new("RGBA", (bb[2] - bb[0] + 8, bb[3] - bb[1] + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((4 - bb[0], 4 - bb[1]), s, font=f, fill=fill)
    return im


def put_text(img: Image.Image, s: str, cy: float, weight: str = "Black", size: int = 84, fill=WHITE,
             alpha: float = 1.0, cx: float = W / 2, max_w: int = W - 140) -> None:
    put(img, text_img(s, weight, size, tuple(fill), max_w), cx, cy, alpha)


def shadowed(c: Image.Image, strength: float = 0.35, offset: int = 14, blur: int = 16) -> Image.Image:
    pad = 50
    im = Image.new("RGBA", (c.width + 2 * pad, c.height + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sh.paste((0, 0, 0, 255), (pad, pad + offset), c.getchannel("A").point(lambda v: int(v * strength)))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(blur)))
    im.alpha_composite(c, (pad, pad))
    return im


def shine(im: Image.Image, prog: float) -> Image.Image:
    """Faixa de brilho diagonal passando pelo objeto (so onde ha objeto)."""
    a = np.asarray(im.getchannel("A"), dtype=np.float32)
    mask = (a > 150).astype(np.float32)
    h, w = a.shape
    yy, xx = np.mgrid[0:h, 0:w]
    c = (-0.25 + 1.5 * prog) * (w + 0.5 * h)
    band = np.exp(-(((xx + 0.5 * yy) - c) / 60) ** 2) * 0.5 * mask
    over = np.zeros((h, w, 4), np.uint8)
    over[..., :3] = 255
    over[..., 3] = (band * 255).astype(np.uint8)
    out = im.copy()
    out.alpha_composite(Image.fromarray(over, "RGBA"))
    return out


def rounded(im: Image.Image, radius: int) -> Image.Image:
    im = im.convert("RGBA")
    mask = Image.new("L", (im.width * 3, im.height * 3), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, mask.width - 1, mask.height - 1), radius=radius * 3, fill=255)
    im.putalpha(mask.resize(im.size, Image.LANCZOS))
    return im


def cover_crop(im: Image.Image, w: int, h: int, focus_y: float = 0.38) -> Image.Image:
    """Recorta para a proporcao w:h mantendo o rosto (fotos de jogador: rosto no terco de cima)."""
    im = im.convert("RGB")
    r = w / h
    if im.width / im.height > r:
        nw = int(im.height * r)
        x0 = (im.width - nw) // 2
        im = im.crop((x0, 0, x0 + nw, im.height))
    else:
        nh = int(im.width / r)
        y0 = int(max(0, min(im.height - nh, im.height * focus_y - nh / 2)))
        im = im.crop((0, y0, im.width, y0 + nh))
    im = im.resize((w, h), Image.LANCZOS)
    if im.width > 0:
        im = im.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    return im


def photo_card(im: Image.Image, w: int, h: int, radius: int = 40, focus_y: float = 0.38) -> Image.Image:
    return shadowed(rounded(cover_crop(im, w, h, focus_y), radius), strength=0.45, offset=18, blur=22)


def pixelate(im: Image.Image, block: int) -> Image.Image:
    if block <= 1:
        return im
    small = im.resize((max(1, im.width // block), max(1, im.height // block)), Image.BILINEAR)
    return small.resize(im.size, Image.NEAREST)


@lru_cache(maxsize=8)
def glossy_qmark(height: int) -> Image.Image:
    """'?' branco brilhante com a bola de futebol no lugar do ponto (mesma marca da foto de perfil)."""
    ss = 2
    S = height * ss
    q = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(q)
    f = font("ExtraBold", int(S * 0.84))
    bb = d.textbbox((0, 0), "?", font=f)
    d.text(((S - (bb[2] - bb[0])) / 2 - bb[0], (S - (bb[3] - bb[1])) / 2 - bb[1]), "?", font=f, fill=255)
    qa = np.asarray(q).copy()
    m = qa > 127
    filled = m.any(axis=1)
    rows = np.where(filled)[0]
    r = rows[-1]
    while filled[r]:
        r -= 1
    stem_bottom = r
    while not filled[stem_bottom]:
        stem_bottom -= 1
    stem_cols = np.where(m[stem_bottom - 30])[0]
    qa[r + 1:] = 0
    R = int(np.ptp(stem_cols) * 1.25)
    dcx = stem_cols.mean()
    dcy = stem_bottom + S * 0.03 + R
    shift = int((S - (dcy + R - rows[0])) / 2 - rows[0])
    qa = np.roll(qa, shift, axis=0)
    dcy += shift
    M = Image.fromarray(qa)
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    glow = Image.new("RGBA", (S, S), (255, 255, 255, 0))
    glow.putalpha(M.point(lambda v: int(v * 0.35)))
    out.alpha_composite(glow.filter(ImageFilter.GaussianBlur(S * 0.04)))
    sh = Image.new("RGBA", (S, S), (0, 40, 20, 0))
    sh.putalpha(M.point(lambda v: int(v * 0.55)))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(S * 0.007)), (0, int(S * 0.009)))
    ys = np.where(qa.any(axis=1))[0]
    t = np.clip((np.arange(S) - ys.min()) / max(1, np.ptp(ys)), 0, 1)[:, None, None]
    body = (np.array([255, 255, 255]) * (1 - t) + np.array([238, 246, 242]) * t).repeat(S, axis=1)
    body_img = Image.fromarray(body.astype(np.uint8), "RGB").convert("RGBA")
    body_img.putalpha(M)
    out.alpha_composite(body_img)
    # bola 3D
    ball = Image.new("RGBA", (2 * R, 2 * R), (0, 0, 0, 0))
    bd = ImageDraw.Draw(ball)
    bd.ellipse((0, 0, 2 * R - 1, 2 * R - 1), fill=(255, 255, 255, 255))

    def pent(cx, cy, rad, rot):
        return [(cx + rad * math.cos(rot + k * 2 * math.pi / 5), cy + rad * math.sin(rot + k * 2 * math.pi / 5))
                for k in range(5)]

    ink = (22, 30, 26, 255)
    c0 = pent(R, R, R * 0.36, -math.pi / 2)
    bd.polygon(c0, fill=ink)
    lw = max(2, int(R * 0.06))
    for k, (vx, vy) in enumerate(c0):
        a = -math.pi / 2 + k * 2 * math.pi / 5
        bd.line((vx, vy, R + R * 0.78 * math.cos(a), R + R * 0.78 * math.sin(a)), fill=ink, width=lw)
        bd.polygon(pent(R + R * 1.02 * math.cos(a), R + R * 1.02 * math.sin(a), R * 0.30, a + math.pi), fill=ink)
    by, bx = np.mgrid[0:2 * R, 0:2 * R]
    shade = np.clip(1.0 - 0.35 * (np.hypot(bx - R * 0.72, by - R * 0.68) / (R * 1.6)) ** 1.6, 0.55, 1.0)
    arr = np.asarray(ball).astype(np.float32)
    arr[..., :3] *= shade[..., None]
    ball = Image.fromarray(arr.astype(np.uint8), "RGBA")
    spec = Image.new("L", ball.size, 0)
    ImageDraw.Draw(spec).ellipse((R * 0.38, R * 0.28, R * 0.95, R * 0.72), fill=170)
    sp = Image.new("RGBA", ball.size, (255, 255, 255, 0))
    sp.putalpha(spec.filter(ImageFilter.GaussianBlur(R * 0.12)))
    ball.alpha_composite(sp)
    mk = Image.new("L", ball.size, 0)
    ImageDraw.Draw(mk).ellipse((0, 0, 2 * R - 1, 2 * R - 1), fill=255)
    ball.putalpha(mk)
    bsh = Image.new("RGBA", (S, S), (0, 40, 20, 0))
    ImageDraw.Draw(bsh).ellipse((dcx - R, dcy - R + S * 0.014, dcx + R, dcy + R + S * 0.014), fill=(0, 40, 20, 115))
    out.alpha_composite(bsh.filter(ImageFilter.GaussianBlur(S * 0.014)))
    out.alpha_composite(ball, (int(dcx - R), int(dcy - R)))
    out = out.resize((height, height), Image.LANCZOS)
    return out.crop(out.getbbox())


@lru_cache(maxsize=32)
def option_chip(letter: str, label: str, width: int = 820, height: int = 118) -> Image.Image:
    """Botao de alternativa: circulo verde com a letra + texto. Branco, cantos arredondados, sombra leve."""
    im = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, width - 1, height - 1), radius=height // 2, fill=(255, 255, 255, 245))
    r = height // 2 - 12
    d.ellipse((12, 12, 12 + 2 * r, 12 + 2 * r), fill=INK + (255,))
    lt = text_img(letter, "Black", 58, WHITE)
    im.alpha_composite(lt, (12 + r - lt.width // 2, height // 2 - lt.height // 2))
    tx = text_img(label, "ExtraBold", 54, INK, max_w=width - 2 * r - 70)
    im.alpha_composite(tx, (12 + 2 * r + 30, height // 2 - tx.height // 2))
    return shadowed(im, strength=0.3, offset=8, blur=12)


def _make_bg() -> Image.Image:
    g = np.linspace(0, 1, H)[:, None, None]
    arr = (np.array(BG_TOP) * (1 - g) + np.array(BG_BOT) * g).repeat(W, axis=1)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


def _make_light() -> Image.Image:
    lw = 1300
    yy, xx = np.mgrid[0:lw, 0:lw]
    a = np.exp(-(((xx - lw / 2) / 480) ** 2 + ((yy - lw / 2) / 480) ** 2)) * 34
    im = np.zeros((lw, lw, 4), np.uint8)
    im[..., :3] = 255
    im[..., 3] = a.astype(np.uint8)
    return Image.fromarray(im, "RGBA")


BG = _make_bg()
LIGHT = _make_light()


# ------------------------------------------------------------------ roteiro
def ffmpeg_exe() -> str:
    """ffmpeg do sistema, se houver; senao o que vem pronto no pacote imageio-ffmpeg (nada para instalar)."""
    import shutil

    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


@dataclass
class Step:
    """Um trecho narrado. draw(img, lt, dur, idx) desenha o que aparece enquanto ele dura (lt = tempo local)."""

    say: str
    draw: Callable[[Image.Image, float, float], None]
    whoosh: bool = True


@dataclass
class Reel:
    title: tuple[str, str]
    intro_say: str
    steps: list[Step]
    climax_say: str
    climax_text: str
    seed: int = 0
    # desenho persistente (ex.: fileira de escudos); recebe (img, t, timeline)
    overlay: Callable[[Image.Image, float, "Timeline"], None] | None = None
    # climax proprio (senao: '?' branco brilhante + pergunta amarela)
    climax_draw: Callable[[Image.Image, float], None] | None = None
    meta: dict = field(default_factory=dict)


@dataclass
class Timeline:
    step_t: list[float]
    t_climax: float
    t_end: float

    def index(self, t: float) -> int:
        i = 0
        for k, st in enumerate(self.step_t):
            if t >= st:
                i = k
        return i


def default_climax(img: Image.Image, tc: float, text: str) -> None:
    q = glossy_qmark(560)
    e = (tc - 0.25) / 0.5
    s = (1.35 - 0.35 * ease_back(e)) * (1 + 0.025 * math.sin(2 * math.pi * 1.1 * max(0.0, tc - 0.8)))
    put(img, scaled(q, s), W / 2, 900, alpha=clamp01((tc - 0.25) / 0.18))
    a = ease((tc - 0.6) / 0.35)
    put_text(img, text, 1290 + (1 - a) * 14, "Black", 84, ACCENT, alpha=a)


class Renderer:
    def __init__(self, tts: TTS, work_dir: Path) -> None:
        self.tts = tts
        self.work = work_dir
        work_dir.mkdir(parents=True, exist_ok=True)
        self._title_cache: dict[tuple[str, str], Image.Image] = {}

    def _title(self, lines: tuple[str, str]) -> Image.Image:
        if lines not in self._title_cache:
            a, b = text_img(lines[0], "Black", 86, WHITE), text_img(lines[1], "Black", 86, ACCENT)
            im = Image.new("RGBA", (W, 220), (0, 0, 0, 0))
            im.alpha_composite(a, ((W - a.width) // 2, 8))
            im.alpha_composite(b, ((W - b.width) // 2, 106))
            self._title_cache[lines] = im
        return self._title_cache[lines]

    def timeline(self, reel: Reel) -> tuple[Timeline, list[tuple[float, np.ndarray]]]:
        v_intro = self.tts.say(reel.intro_say)
        voices = [self.tts.say(s.say) for s in reel.steps]
        v_climax = self.tts.say(reel.climax_say)
        events = [(0.10, v_intro)]
        step_t = [0.0]
        t = 0.10 + len(v_intro) / SR + 0.25
        events.append((t, voices[0]))
        t += len(voices[0]) / SR + 0.28
        for k in range(1, len(reel.steps)):
            step_t.append(t)
            events.append((t + 0.12, voices[k]))
            t += 0.12 + len(voices[k]) / SR + 0.28
        t_climax = t
        events.append((t_climax + 0.45, v_climax))
        t_end = t_climax + 0.45 + len(v_climax) / SR + 1.8
        return Timeline(step_t, t_climax, t_end), events

    def frame(self, reel: Reel, tl: Timeline, t: float, first: Image.Image | None = None) -> Image.Image:
        img = BG.copy()
        put(img, LIGHT, W / 2 + 80 * math.sin(t * 0.45), 930 + 50 * math.cos(t * 0.35))
        put(img, scaled(self._title(reel.title), 1.12 - 0.12 * ease(t / 0.5)), W / 2, 262 + 110)
        if reel.overlay:
            reel.overlay(img, t, tl)
        if t < tl.t_climax:
            i = tl.index(t)
            end = tl.step_t[i + 1] if i + 1 < len(tl.step_t) else tl.t_climax
            reel.steps[i].draw(img, t - tl.step_t[i], end - tl.step_t[i])
        elif reel.climax_draw:
            reel.climax_draw(img, t - tl.t_climax)
        else:
            default_climax(img, t - tl.t_climax, reel.climax_text)
        if first is not None and t > tl.t_end - 0.4:  # emenda no inicio (loop)
            img = Image.blend(img, first, min(1.0, (t - (tl.t_end - 0.4)) / 0.4))
        return img

    def render(self, reel: Reel, out: Path, previews: Path | None = None) -> dict:
        tl, events = self.timeline(reel)
        whooshes = [st for st in tl.step_t[1:] if reel.steps[tl.step_t.index(st)].whoosh]
        mix = mix_track(events, whooshes, tl.t_climax, tl.t_end, reel.seed)
        wav = self.work / "mix.wav"
        write_wav(wav, mix)
        first = self.frame(reel, tl, 0.0)
        out.parent.mkdir(parents=True, exist_ok=True)
        cmd = [ffmpeg_exe(), "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "medium", "-crf", "19",
               "-profile:v", "main", "-level", "4.0", "-g", "60", "-pix_fmt", "yuv420p",
               "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "160k", "-shortest",
               "-movflags", "+faststart", str(out)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        assert proc.stdin is not None
        for k in range(int(tl.t_end * FPS)):
            proc.stdin.write(self.frame(reel, tl, k / FPS, first).convert("RGB").tobytes())
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg falhou")
        if previews is not None:
            previews.mkdir(parents=True, exist_ok=True)
            marks = [0.0, 0.6] + [st + 1.0 for st in tl.step_t[1:3]] + [tl.t_climax + 1.2]
            sheet = Image.new("RGB", (300 * len(marks) + 10 * (len(marks) - 1), 534), "white")
            for n, tm in enumerate(marks):
                sheet.paste(self.frame(reel, tl, tm).convert("RGB").resize((300, 534)), (n * 310, 0))
            sheet.save(previews / (out.stem + "_previa.jpg"), quality=85)
        return {"duration": round(tl.t_end, 2), "steps": len(reel.steps)}
