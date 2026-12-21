"""Pecas visuais desenhadas por codigo: escudo misterioso, estadio misterioso, cartoes de imagem e de bandeira."""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from fqfc.render import glossy_qmark, rounded, shadowed


def _bezier(p0, p1, p2, p3, n: int = 40) -> list[tuple[float, float]]:
    out = []
    for k in range(n + 1):
        t = k / n
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2, t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def _shield_points(w: float, h: float, inset: float = 0.0) -> list[tuple[float, float]]:
    x0, y0, x1, y1 = inset, inset, w - inset, h - inset
    ww, hh = x1 - x0, y1 - y0
    top = _bezier((x0, y0 + 0.10 * hh), (x0 + 0.30 * ww, y0 + 0.02 * hh), (x0 + 0.70 * ww, y0 + 0.02 * hh),
                  (x1, y0 + 0.10 * hh))
    right = [(x1, y0 + 0.10 * hh), (x1, y0 + 0.52 * hh)] + _bezier(
        (x1, y0 + 0.52 * hh), (x1, y0 + 0.80 * hh), (x0 + 0.72 * ww, y0 + 0.93 * hh), (x0 + 0.5 * ww, y1))
    left = _bezier((x0 + 0.5 * ww, y1), (x0 + 0.28 * ww, y0 + 0.93 * hh), (x0, y0 + 0.80 * hh),
                   (x0, y0 + 0.52 * hh)) + [(x0, y0 + 0.10 * hh)]
    return top + right + left


def _vgradient(w: int, h: int, top: tuple, bottom: tuple) -> Image.Image:
    t = np.linspace(0, 1, h)[:, None, None]
    arr = (np.array(top) * (1 - t) + np.array(bottom) * t).repeat(w, axis=1)
    return Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")


@lru_cache(maxsize=8)
def mystery_shield(height: int = 440) -> Image.Image:
    """Escudo generico todo preto, com o '?' da marca no meio (nao entrega nada do time)."""
    ss = 3
    h, w = height * ss, int(height * 0.84) * ss
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon(_shield_points(w, h), fill=255)
    body = _vgradient(w, h, (40, 46, 43), (6, 8, 7))
    body.putalpha(mask)
    # borda interna sutil e brilho diagonal (aspecto de escudo de verdade)
    rim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(rim).line(_shield_points(w, h, inset=w * 0.045) + [_shield_points(w, h, inset=w * 0.045)[0]],
                             fill=(92, 100, 96, 255), width=int(w * 0.012), joint="curve")
    body.alpha_composite(rim)
    sheen = Image.new("L", (w, h), 0)
    ImageDraw.Draw(sheen).polygon([(0, 0), (w * 0.55, 0), (w * 0.18, h), (0, h)], fill=26)
    gl = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    gl.putalpha(Image.fromarray(np.minimum(np.asarray(sheen), np.asarray(mask))))
    body.alpha_composite(gl)
    out = body.resize((w // ss, h // ss), Image.LANCZOS)
    q = glossy_qmark(int(height * 0.50))
    out.alpha_composite(q, ((out.width - q.width) // 2, int(height * 0.44 - q.height / 2)))
    return shadowed(out, 0.45, 16, 22)


@lru_cache(maxsize=8)
def mystery_stadium(width: int = 760) -> Image.Image:
    """Estadio generico visto de cima, todo escuro, com o '?' no gramado."""
    ss = 3
    w, h = width * ss, int(width * 0.58) * ss
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = w / 2, h / 2
    rings = [(0.00, (10, 12, 11)), (0.045, (34, 39, 36)), (0.06, (17, 20, 18)), (0.16, (25, 29, 27)),
             (0.18, (14, 16, 15)), (0.28, (22, 26, 24))]
    for inset, col in rings:
        d.ellipse((w * inset / 2, h * inset / 2 * 1.0, w - w * inset / 2, h - h * inset / 2), fill=col + (255,))
    # degraus da arquibancada (linhas radiais)
    for k in range(72):
        a = k * 2 * math.pi / 72
        r0x, r0y = w * 0.36, h * 0.36
        r1x, r1y = w * 0.47, h * 0.47
        d.line((cx + r0x * math.cos(a), cy + r0y * math.sin(a), cx + r1x * math.cos(a), cy + r1y * math.sin(a)),
               fill=(38, 44, 41, 255), width=ss * 2)
    # gramado escuro com as linhas do campo
    pw, ph = w * 0.50, h * 0.50
    x0, y0 = cx - pw / 2, cy - ph / 2
    d.rounded_rectangle((x0, y0, x0 + pw, y0 + ph), radius=ss * 10, fill=(20, 26, 23, 255))
    lc, lw = (52, 60, 56, 255), ss * 3
    d.rectangle((x0 + ss * 10, y0 + ss * 10, x0 + pw - ss * 10, y0 + ph - ss * 10), outline=lc, width=lw)
    d.line((cx, y0 + ss * 10, cx, y0 + ph - ss * 10), fill=lc, width=lw)
    r = ph * 0.18
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=lc, width=lw)
    for side in (-1, 1):
        bx = cx + side * (pw / 2 - ss * 10)
        bw = pw * 0.13
        d.rectangle((min(bx, bx - side * bw), cy - ph * 0.25, max(bx, bx - side * bw), cy + ph * 0.25), outline=lc,
                    width=lw)
    # refletores
    for a in (0.6, 2.55, 3.75, 5.65):
        px, py = cx + w * 0.49 * math.cos(a), cy + h * 0.49 * math.sin(a)
        d.ellipse((px - ss * 9, py - ss * 9, px + ss * 9, py + ss * 9), fill=(70, 78, 74, 255))
    out = img.resize((w // ss, h // ss), Image.LANCZOS)
    q = glossy_qmark(int(out.height * 0.62))
    out.alpha_composite(q, ((out.width - q.width) // 2, (out.height - q.height) // 2))
    return shadowed(out, 0.45, 16, 22)


def fit(im: Image.Image, w: int, h: int) -> Image.Image:
    im = im.copy()
    im.thumbnail((w, h), Image.LANCZOS)
    return im


def card(im: Image.Image, w: int, h: int, radius: int = 32) -> Image.Image:
    """Foto em cartao arredondado com sombra, recortada para w x h."""
    from fqfc.render import cover_crop

    return shadowed(rounded(cover_crop(im.convert("RGB"), w, h, focus_y=0.45), radius), 0.4, 14, 18)


def flag_card(im: Image.Image, w: int) -> Image.Image:
    h = int(w / 1.5)
    return shadowed(rounded(im.convert("RGB").resize((w, h), Image.LANCZOS), max(10, w // 18)), 0.4, 12, 16)


def logo(im: Image.Image, box: int) -> Image.Image:
    """Escudo/brasao: recorta a sobra transparente e poe sombra suave."""
    bb = im.getbbox()
    if bb:
        im = im.crop(bb)
    return shadowed(fit(im, box, box), 0.3, 8, 12)


def soften(im: Image.Image, radius: float) -> Image.Image:
    return im.filter(ImageFilter.GaussianBlur(radius))
