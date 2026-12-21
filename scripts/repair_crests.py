"""Busca de novo os escudos que ficaram faltando (bloqueio da API ou nome/pais que nao batiam) e
preenche titles.json, players.json e clubs.json. Rodar sozinho (a API gratuita nao aguenta dois processos)."""
import json
from pathlib import Path

from fqfc import wiki
from fqfc.crests import Crests
from fqfc.players import _country_en

DATA = Path(__file__).resolve().parents[1] / "data"


def load(name: str) -> dict:
    p = DATA / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def main() -> None:
    cr = Crests()
    for q in [q for q, v in cr.map.items() if v is None]:
        del cr.map[q]  # tenta de novo com a busca corrigida
    titles, players, clubs = load("titles.json"), load("players.json"), load("clubs.json")
    refs: list[tuple[dict, bool]] = []  # (dicionario do time, selecao?)
    for e in titles.get("editions", []):
        nat = e["t"] == "copa_do_mundo"
        teams = [e["champion"], e.get("runner_up")] + ([e["final"]["team1"], e["final"]["team2"]] if e.get("final")
                                                       else [])
        refs += [(c, nat) for c in teams if c]
    for p in players.get("players", {}).values():
        refs += [(c, False) for c in p.get("clubs", [])]
        if isinstance(p.get("national"), dict):
            refs.append((p["national"], True))
    refs += [(c, False) for c in clubs.get("clubs", {}).values()]
    missing = {c["qid"]: nat for c, nat in refs if not c.get("crest")}
    print(f"{len(missing)} times sem escudo", flush=True)
    ents = wiki.entities(list(missing), props="claims|labels|sitelinks")
    ents.update(wiki.entities([c for e in ents.values() for c in wiki.claim_ids(e, "P17")[:1]], props="labels"))
    found: dict[str, str] = {}
    for q, nat in missing.items():
        e = ents.get(q, {})
        title = e.get("sitelinks", {}).get("enwiki", {}).get("title", "")
        names = [title.split(" (")[0].replace(" national football team", ""), wiki.label(e)]
        names += [c["name"] for c, _ in refs if c["qid"] == q][:1]
        try:
            got = cr.lookup(q, names, _country_en(ents, q), national=nat)
        except RuntimeError as exc:
            print("  pulei:", exc, flush=True)
            continue
        if got:
            found[q] = got["badge"]
            print(f"  ok {names[-1]}", flush=True)
        cr.save()
    for c, _ in refs:
        if not c.get("crest") and c["qid"] in found:
            c["crest"] = found[c["qid"]]
    for name, data in (("titles.json", titles), ("players.json", players), ("clubs.json", clubs)):
        if data:
            (DATA / name).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"pronto: {len(found)} escudos novos de {len(missing)}", flush=True)


if __name__ == "__main__":
    main()
