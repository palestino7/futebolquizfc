"""Audio dos Reels: narracao (Gemini TTS, voz Charon) + batida sintetizada por codigo (sem direitos de terceiros)."""

from __future__ import annotations

import base64
import hashlib
import os
import time
import wave
from pathlib import Path

import httpx
import numpy as np

SR = 44100
TTS_MODEL = os.environ.get("TTS_MODEL", "gemini-3.8-flash-lite-tts")
VOICE = "Charon"  # aprovada: calma, natural (sem tag de emocao)


class TTS:
    """Gera falas com cache em disco (mesma frase + voz = mesmo arquivo; nao paga duas vezes)."""

    def __init__(self, api_key: str, cache_dir: Path) -> None:
        self.api_key = api_key
        self.cache_dir = cache_dir
        cache_dir.mkdir(parents=True, exist_ok=True)
        self.calls = 0

    def wav_path(self, text: str) -> Path:
        h = hashlib.md5(f"{VOICE}|{TTS_MODEL}|{text}".encode()).hexdigest()[:16]
        path = self.cache_dir / f"tts_{h}.wav"
        if path.exists():
            return path
        body = {
            "contents": [{"parts": [{"text": text}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}},
            },
        }
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{TTS_MODEL}:generateContent"
        for attempt in range(8):
            r = httpx.post(url, json=body, headers={"x-goog-api-key": self.api_key}, timeout=120)
            if r.status_code == 200:
                break
            if r.status_code not in (429, 500, 502, 503, 504) or attempt == 7:
                raise RuntimeError(f"TTS falhou ({r.status_code}): {r.text[:200]}")
            time.sleep(15 * (attempt + 1))
        data = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
        raw = base64.b64decode(data)
        if not raw.startswith(b"RIFF"):  # PCM cru (24 kHz, 16 bits, mono) -> embrulha em WAV
            tmp = path.with_suffix(".tmp")
            with wave.open(str(tmp), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(24000)
                w.writeframes(raw)
            tmp.replace(path)
        else:
            path.write_bytes(raw)
        self.calls += 1
        return path

    def say(self, text: str) -> np.ndarray:
        with wave.open(str(self.wav_path(text))) as w:
            sr = w.getframerate()
            v = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
        v = np.interp(np.arange(int(len(v) * SR / sr)) * sr / SR, np.arange(len(v)), v)
        loud = np.where(np.abs(v) > 0.015)[0]
        if len(loud):
            v = v[max(0, loud[0] - int(0.04 * SR)): loud[-1] + int(0.08 * SR)]
        f = int(0.012 * SR)
        v[:f] *= np.linspace(0, 1, f)
        v[-f:] *= np.linspace(1, 0, f)
        return v


# ------------------------------------------------------------------ batida (130 BPM, pancadao/trap leve)
def _add(track: np.ndarray, sig: np.ndarray, at: float) -> None:
    i = int(at * SR)
    j = min(len(track), i + len(sig))
    if j > i >= 0:
        track[i:j] += sig[: j - i]


def _env(n: int, decay: float) -> np.ndarray:
    return np.exp(-np.arange(n) / SR * decay)


class Beat:
    def __init__(self, seed: int) -> None:
        self.rng = np.random.default_rng(seed)

    def kick(self, vol: float) -> np.ndarray:
        n = int(SR * 0.42)
        tt = np.arange(n) / SR
        f = 46 + 110 * np.exp(-tt * 28)
        body = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 7.5)
        click = self.rng.standard_normal(n) * _env(n, 400) * 0.3
        return np.tanh((body + click) * 1.6) * vol

    def clap(self, vol: float) -> np.ndarray:
        n = int(SR * 0.22)
        out = np.zeros(n)
        for off in (0, 0.011, 0.022):
            k = int(off * SR)
            out[k:] += self.rng.standard_normal(n - k) * _env(n - k, 38)
        return (out - np.convolve(out, np.ones(6) / 6, mode="same")) * vol

    def hat(self, vol: float, open_: bool = False) -> np.ndarray:
        n = int(SR * (0.16 if open_ else 0.04))
        x = self.rng.standard_normal(n)
        x = x - np.convolve(x, np.ones(3) / 3, mode="same")
        return x * _env(n, 18 if open_ else 90) * vol

    @staticmethod
    def conga(freq: float, vol: float) -> np.ndarray:
        n = int(SR * 0.16)
        tt = np.arange(n) / SR
        f = freq * (1 + 0.6 * np.exp(-tt * 40))
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 22) * vol

    @staticmethod
    def bass(freq: float, dur: float, vol: float) -> np.ndarray:
        n = int(SR * dur)
        tt = np.arange(n) / SR
        e = np.minimum(1, tt / 0.005) * np.minimum(1, (dur - tt) / 0.03)
        return np.tanh(np.sin(2 * np.pi * freq * tt) * 2.2) * e * vol

    @staticmethod
    def stab(freqs, vol: float) -> np.ndarray:
        n = int(SR * 0.22)
        tt = np.arange(n) / SR
        x = sum(sum(np.sin(2 * np.pi * f * h * tt) / h for h in (1, 2, 3, 4)) for f in freqs)
        x = np.convolve(x, np.ones(4) / 4, mode="same")
        return x * _env(n, 14) * np.minimum(1, tt / 0.003) * vol

    @staticmethod
    def note(freq: float, dur: float, vol: float) -> np.ndarray:
        tt = np.arange(int(SR * dur)) / SR
        w = np.sin(2 * np.pi * freq * tt) + 0.25 * np.sin(4 * np.pi * freq * tt) + 0.1 * np.sin(6 * np.pi * freq * tt)
        return w * np.clip(np.minimum(1, tt / 0.35) * np.minimum(1, (dur - tt) / 0.6), 0, 1) * vol

    def whoosh(self, dur: float, vol: float) -> np.ndarray:
        n = np.convolve(self.rng.standard_normal(int(SR * dur)), np.ones(40) / 40, mode="same")
        tt = np.arange(len(n)) / SR
        return n * np.sin(np.pi * tt / dur) ** 2 * vol


# progressoes (baixo, acordes) -- variam por video para a trilha nao ficar sempre igual
PROGRESSIONS = [
    ([55.0, 43.65, 65.41, 49.0],
     [(440.0, 523.25, 659.25), (349.23, 440.0, 523.25), (392.0, 523.25, 659.25), (392.0, 493.88, 587.33)]),
    ([49.0, 41.2, 55.0, 43.65],
     [(392.0, 493.88, 587.33), (329.63, 392.0, 493.88), (440.0, 523.25, 659.25), (349.23, 440.0, 523.25)]),
    ([43.65, 55.0, 49.0, 65.41],
     [(349.23, 440.0, 523.25), (440.0, 523.25, 659.25), (392.0, 493.88, 587.33), (392.0, 523.25, 659.25)]),
]
MUSIC_GAIN = 0.3  # aprovada: batida bem baixa, a voz manda


def mix_track(events: list[tuple[float, np.ndarray]], whooshes: list[float], t_climax: float, t_end: float,
              seed: int) -> np.ndarray:
    """events = (inicio, fala). Batida ate o climax; no climax ela para, sobe um riser e cai uma pancada."""
    b = Beat(seed)
    roots, chords = PROGRESSIONS[seed % len(PROGRESSIONS)]
    step = 60 / 130 / 4
    bar = step * 16
    kicks, claps = (0, 3, 6, 10), (4, 12)
    congas = {2: 210, 7: 260, 9: 210, 13: 300, 15: 260}
    bed = np.zeros(int(SR * t_end))
    fx = np.zeros_like(bed)
    tb, bar_i = 0.0, 0
    while tb < t_climax:
        ch = bar_i % 4
        for st in range(16):
            at = tb + st * step
            if at >= t_climax:
                break
            if st in kicks:
                _add(bed, b.kick(0.55), at)
                nxt = min([k for k in kicks if k > st] + [16])
                _add(bed, b.bass(roots[ch], (nxt - st) * step * 0.95, 0.30), at)
            if st in claps:
                _add(bed, b.clap(0.32), at)
            _add(bed, b.hat(0.07 if st % 2 else 0.11, open_=(st == 14)), at)
            if st in congas:
                _add(bed, b.conga(congas[st], 0.16), at)
            if st in (2, 10) or (st == 14 and bar_i % 2):
                _add(bed, b.stab(chords[ch], 0.035), at)
        tb += bar
        bar_i += 1
    for wt in whooshes:
        _add(fx, b.whoosh(0.35, 0.06), wt - 0.05)
    rz = int(SR * 0.6)
    _add(fx, b.rng.standard_normal(rz) * (np.arange(rz) / rz) ** 2 * 0.10, t_climax - 0.55)
    _add(fx, b.kick(0.9), t_climax + 0.25)
    _add(fx, b.stab(chords[0], 0.06), t_climax + 0.25)
    _add(fx, b.note(roots[0] * 2, 2.4, 0.08), t_climax + 0.25)
    voice = np.zeros_like(bed)
    for at, v in events:
        _add(voice, v, at)
    k = int(SR * 0.1)
    env = np.convolve((np.abs(voice) > 0.02).astype(float), np.ones(k) / k, mode="same")
    mix = (bed * MUSIC_GAIN + fx * 0.5) * (1 - 0.65 * np.clip(env * 3, 0, 1)) + voice * 1.15
    fade = int(SR * 0.4)
    mix[-fade:] *= np.linspace(1, 0, fade)
    return mix / max(1e-9, np.abs(mix).max()) * 0.89


def write_wav(path: Path, mix: np.ndarray) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.stack([mix, mix], 1) * 32767).astype(np.int16).tobytes())
