import random
from types import SimpleNamespace

import pytest

from fqfc import bank, judge, run
from fqfc.data import BASE


@pytest.mark.skipif(not BASE.editions, reason="base de titulos ainda nao montada")
def test_perguntas_tem_4_opcoes_distintas_e_a_certa_entre_elas():
    rng = random.Random(1)
    seen = set()
    for _ in range(300):
        q = bank.pick(rng, lambda k: k not in seen, tries=30)
        if not q:
            continue
        seen.add(q.key)
        opts = q.options(random.Random(2))
        assert len({o.label for o in opts}) == 4
        assert q.answer in opts
        if q.claim:  # afirmacao verdadeira usa a resposta; a falsa, um distrator
            assert q.answer.label.split()[0] in q.claim(q.answer)
    assert len(seen) > 100


def test_nome_da_champions_na_epoca():
    assert bank.tn("champions", 1985) == "Copa dos Campeões"
    assert bank.tn("champions", 2005) == "Champions League"
    assert bank.who("copa_do_mundo", "Itália") == "a seleção da Itália"
    assert bank.who("copa_do_mundo", "Brasil") == "a seleção do Brasil"
    assert bank.em_cidade("Cidade do México") == "na Cidade do México"


def test_debate_nao_promete_trofeu_e_juiz_nao_premia_ninguem():
    quiz = SimpleNamespace(question="Kaká ou Neymar: quem jogou mais?", accepts=[], credits=[], hashtags=["#futebol"])
    assert run.TAG not in run.caption(quiz)
    assert not judge.is_correct("Kaká", set(judge.accept_hashes([])), set())
