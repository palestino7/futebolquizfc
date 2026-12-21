from fqfc import judge


def H(xs):
    return set(judge.accept_hashes(xs))


def test_nome_no_meio_da_frase():
    acc = H(["Kaká", "Ricardo Kaká"])
    assert judge.is_correct("É o kaka!!! 🔥", acc)
    assert judge.is_correct("Ricardo Kaká, fácil", acc)
    assert not judge.is_correct("Ronaldinho", acc)


def test_letra_sozinha_e_chute_duplo():
    acc, rej = H(["D", "Atlético-MG"]), H(["A", "B", "C", "São Paulo", "Milan", "Real Madrid"])
    assert judge.is_correct("D", acc, rej)
    assert judge.is_correct("letra d", acc, rej)
    assert judge.is_correct("atletico mg", acc, rej)
    assert not judge.is_correct("é o b", acc, rej)
    assert not judge.is_correct("Milan ou Atlético-MG", acc, rej)
    assert not judge.is_correct("da pra dizer que é dificil", acc, rej)  # 'd' solto no meio nao conta


def test_verdade_mentira():
    acc, rej = H(["VERDADE", "V"]), H(["MENTIRA", "M"])
    assert judge.is_correct("Verdade", acc, rej)
    assert judge.is_correct("v", acc, rej)
    assert not judge.is_correct("mentira", acc, rej)
    assert not judge.is_correct("verdade ou mentira?", acc, rej)


def test_ofensa_e_link():
    assert judge.offensive("vai tomar no cu")
    assert judge.offensive("ganhe seguidores em www.site.com")
    assert not judge.offensive("Curitiba é linda")


class FakeMeta:
    def __init__(self, comments):
        self.comments, self.replies, self.hidden = comments, [], []

    def ig_comments(self, _):
        return self.comments

    def ig_reply(self, cid, msg):
        self.replies.append((cid, msg))
        return "r1"

    def ig_hide(self, cid):
        self.hidden.append(cid)


def test_so_o_primeiro_acerto_e_respondido_uma_vez():
    import random
    slot = {"ig_id": "1", "accept_hashes": judge.accept_hashes(["Kaká"]), "reject_hashes": []}
    m = FakeMeta([{"id": "c3", "text": "kaká", "username": "c", "timestamp": "2026-12-24T22:05:00+0000"},
                  {"id": "c1", "text": "ronaldinho", "username": "a", "timestamp": "2026-12-24T22:01:00+0000"},
                  {"id": "c2", "text": "é o Kaka", "username": "b", "timestamp": "2026-12-24T22:02:00+0000"},
                  {"id": "c0", "text": "kaka", "username": "futebolquizfc", "timestamp": "2026-12-24T22:00:00+0000"}])
    r = judge.judge_post(m, slot, "futebolquizfc", random.Random(1))
    assert r["winner"] == "b" and len(m.replies) == 1 and m.replies[0][0] == "c2"
    judge.judge_post(m, slot, "futebolquizfc", random.Random(1))
    assert len(m.replies) == 1
