"""Prepara a base para rodar no GitHub sem a Wikimedia (que bloqueia os servidores do GitHub):

- data/extras.json: fotos das tacas, bandeiras dos paises, estadios das finais e vencedores dos premios
- data/img/: copia reduzida de cada imagem usada (licencas livres; credito na legenda)
Roda no computador de casa. Pode rodar de novo: so baixa o que falta.
"""
import json
from pathlib import Path

from fqfc import places, wiki
from fqfc.awards import BALLON_DOR, FIFA_BEST
from fqfc.crests import Crests
from fqfc.data import nice
from fqfc.themes import kit

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
TROPHY_FILES = {  # fotos livres das tacas (Wikimedia Commons) e recorte so na taca (x0, y0, x1, y1 em fracao)
    # sem marca de patrocinador (casa de aposta) e sem placa com ano, que entregaria a resposta
    "copa_do_mundo": [("FIFA World Cup Trophy photo by Djuradj Vujcic.jpg", (0.24, 0.06, 0.76, 0.93))],
    "champions": [("2005 Champions League trophy in Anfield museum.jpg", (0.04, 0.1, 0.98, 0.86))],
    "copa_do_brasil": [("Troféu Copa do Brasil 2013 CR Flamengo.jpg", (0.04, 0.09, 0.78, 0.82))],
    "brasileirao": [("Troféu do Campeonato Brasileiro de 2019.jpg", (0.27, 0.18, 0.68, 0.57))],
    "libertadores": [("Taca-libertadores-2021-exibicao-palmeiras.jpg", (0.3, 0.2, 0.76, 0.86))],
}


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


def photo(file: str | None, width: int) -> dict | None:
    if not isinstance(file, str):
        return None
    ph = wiki.photo_info(file, width)
    if ph and min(ph.width, ph.height) >= 300 and safe(ph.url, width):
        return {"url": ph.url, "credit": ph.credit}
    return None


def main(extras_only: bool = False) -> None:
    ex = load("extras.json") or {}
    for k in ("trophies", "flags", "venues", "awards"):
        ex.setdefault(k, {})
    for t, files in TROPHY_FILES.items():
        if ex["trophies"].get(t, {}).get("file") == files[0][0]:
            ex["trophies"][t]["crop"] = list(files[0][1])
            continue
        for f, crop in files:
            got = photo(f, 960)
            if got:
                ex["trophies"][t] = got | {"file": f, "crop": list(crop)}
                print("taca", t, "ok", flush=True)
                break
    for key, table in (("ballon", BALLON_DOR), ("fifa", FIFA_BEST)):
        qmap = wiki.link_qids(list(set(table.values())))
        ex["awards"][key] = {str(y): qmap[t] for y, t in table.items() if t in qmap}
    titles = load("titles.json").get("editions", [])
    clubs = load("clubs.json").get("clubs", {})
    stadiums = load("stadiums.json").get("stadiums", {})
    # bandeiras: paises de clubes, estadios e selecoes
    teams = {c["qid"] for e in titles for c in [e["champion"], e.get("runner_up")] if c}
    ents = wiki.entities(list(teams | set(clubs) | set(stadiums)), props="claims")
    countries = {c for e in ents.values() for c in wiki.claim_ids(e, "P17")[:1]}
    cents = wiki.entities(list(countries), props="claims|labels")
    wiki.prefetch_photos([f for e in cents.values() if isinstance(f := wiki.claim_value(e, "P41"), str)], 600)
    for e in cents.values():
        name = wiki.label(e)
        if name and name not in ex["flags"]:
            got = photo(wiki.claim_value(e, "P41"), 600)
            if got:
                ex["flags"][name] = got["url"]
    for country, f in places.FLAG_FILE.items():
        if country not in ex["flags"]:
            got = photo(f, 600)
            if got:
                ex["flags"][country] = got["url"]
    for k in list(ex["flags"]):  # nomes como o torcedor fala ('Países Baixos' -> 'Holanda')
        ex["flags"].setdefault(nice(k), ex["flags"][k])
    print(f"bandeiras: {len(ex['flags'])}", flush=True)
    # estadios das finais: nome em portugues, cidade e foto
    vq = {e["final"]["stadium"]["qid"] for e in titles if (e.get("final") or {}).get("stadium")} - set(ex["venues"])
    vents = wiki.entities(list(vq), props="claims|labels")
    wiki.prefetch_photos([f for e in vents.values() if isinstance(f := wiki.claim_value(e, "P18"), str)], 1600)
    cities = wiki.entities([c for e in vents.values() for c in wiki.claim_ids(e, "P131")[:1]], props="labels")
    for q, e in vents.items():
        city = wiki.claim_ids(e, "P131")[:1]
        ex["venues"][q] = {"name": places.common_name(wiki.label(e)),
                           "city": wiki.label(cities.get(city[0], {})) if city else None,
                           "photo": photo(wiki.claim_value(e, "P18"), 1600)}
    city_txt = {e["final"]["stadium"]["qid"]: e["final"]["city"] for e in titles
                if (e.get("final") or {}).get("stadium") and e["final"].get("city")}
    cq = wiki.link_qids(list(set(city_txt.values())))
    cl = wiki.entities(list(set(cq.values())), props="labels")
    for q, v in ex["venues"].items():  # 'Coyoacan' -> 'Cidade do Mexico'
        t = city_txt.get(q)
        if t in cq and wiki.label(cl.get(cq[t], {})):
            v["city"] = wiki.label(cl[cq[t]])
    print(f"estadios de final: {len(ex['venues'])}", flush=True)
    save("extras.json", ex)
    if extras_only:
        return
    for e in titles:
        for c in [e["champion"], e.get("runner_up")] + ([e["final"]["team1"], e["final"]["team2"]] if e.get("final")
                                                        else []):
            if c and c.get("crest"):
                safe(c["crest"], 512)
    for p in load("players.json").get("players", {}).values():
        safe((p.get("photo") or {}).get("url"))
        for c in p.get("clubs", []) + ([p["national"]] if isinstance(p.get("national"), dict) else []):
            safe(c.get("crest"), 512)
    for c in clubs.values():
        safe(c.get("crest"), 512)
    for st in stadiums.values():
        safe(st["photo"]["url"], 1600)
    cr = Crests()
    for q in ("Q17479", "Q38568", "Q221695", "Q270995", "Q80987", "Q8682", "Q7156", "Q1543", "Q483020"):
        safe((cr.map.get(q) or {}).get("badge"), 512)
    total = sum(f.stat().st_size for f in kit.VENDOR.glob("*"))
    print(f"pronto: {len(list(kit.VENDOR.glob('*')))} imagens, {total / 1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    import sys

    main(extras_only="extras" in sys.argv[1:])
