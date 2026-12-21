"""Prepara a base para rodar no GitHub sem internet da Wikimedia (que bloqueia os servidores do GitHub):

- guarda em data/img uma copia reduzida de cada foto/escudo/bandeira usada (licencas livres; credito na legenda)
- guarda em cada jogador a lista completa de clubes do Wikidata (P54), usada pelo 'intruso' e 'verdade ou mentira'
- guarda em data/cups.json as fotos (estadio da final e artilheiro) e as bandeiras das Copas
Roda no computador de casa. Pode rodar de novo: so baixa o que falta.
"""
import json
from pathlib import Path

from fqfc import places, wiki
from fqfc.crests import Crests
from fqfc.pick import title_photo_info
from fqfc.themes import jogador, kit

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def load(name: str) -> dict:
    p = DATA / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save(name: str, data: dict) -> None:
    (DATA / name).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def safe(url: str | None, size: int = 960) -> bool:
    if not url:
        return False
    try:
        kit.vendor(url, size)
        return True
    except Exception as exc:  # noqa: BLE001
        print("  falhou:", url[:90], exc, flush=True)
        return False


def main() -> None:
    pool = load("players.json")
    players = pool.get("players", {})
    missing = [q for q, p in players.items() if p.get("p54") is None]
    for k in range(0, len(missing), 50):
        ents = wiki.entities(missing[k:k + 50], props="claims")
        for q in missing[k:k + 50]:
            players[q]["p54"] = sorted(set(wiki.claim_ids(ents.get(q, {}), "P54")))
    for n, p in enumerate(players.values()):
        safe((p.get("photo") or {}).get("url"))
        for c in p.get("clubs", []) + ([p["national"]] if isinstance(p.get("national"), dict) else []):
            safe(c.get("crest"), 512)
        if n % 25 == 0:
            print(f"jogadores: {n}/{len(players)}", flush=True)
    if pool:
        save("players.json", pool)
    cr = Crests()
    for q in jogador.BIG_CLUBS:
        safe((cr.map.get(q) or {}).get("badge"), 512)
    for c in load("clubs.json").get("clubs", {}).values():
        safe(c.get("crest"), 512)
    for st in load("stadiums.json").get("stadiums", {}).values():
        safe(st["photo"]["url"], 1600)
    cups = load("cups.json") or {"cups": {}, "flags": {}}
    for country, f in places.FLAG_FILE.items():
        if country not in cups["flags"]:
            ph = wiki.photo_info(f, 900)
            if ph and safe(ph.url, 900):
                cups["flags"][country] = ph.url
    for c in places.WORLD_CUPS:
        y = str(c["year"])
        if y in cups["cups"]:
            continue
        fp = title_photo_info(c["final"])
        sp = title_photo_info(c["scorer_title"]) if c.get("scorer_title") else None
        if fp and not safe(fp["url"], 1400):
            fp = None
        if sp and not safe(sp["url"]):
            sp = None
        cups["cups"][y] = {"final_photo": fp, "scorer_photo": sp}
        print(y, "final:", "ok" if fp else "-", "| artilheiro:", "ok" if sp else "-", flush=True)
        save("cups.json", cups)
    save("cups.json", cups)
    total = sum(f.stat().st_size for f in kit.VENDOR.glob("*"))
    print(f"pronto: {len(list(kit.VENDOR.glob('*')))} imagens, {total / 1e6:.1f} MB", flush=True)


main()
