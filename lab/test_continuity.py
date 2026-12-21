from types import SimpleNamespace

import pytest
import server
from test_experiment import call, lab  # noqa: F401
from turn_context import DAY, recall, render, summary
from veto import risk


def state(*bodies):
    return render(summary([(str(i), i, t) for i, t in enumerate(bodies)], 100))


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("Não quero sábado", {"dia": "sabado recusado"}),
        ("Não quero cortar, quero fazer progressiva", {"serviço": "progressiva"}),
        ("Não pode marcar ainda", {"agenda": "não marcar"}),
        ("Quanto tempo demora?", {"pedido?": "duração"}),
        ("Não achei caro", {}),
        ("Não quero mais", {"pedido?": "encerrar"}),
        ("Pode marcar", {"pedido?": "interesse em marcar, sem confirmação"}),
        ("Achei caro", {"pedido?": "objeção de preço"}),
        ("Quanto custa?", {"pedido?": "preço"}),
        ("Pode marcar? É só uma dúvida.", {}),
        ("Nem achei caro", {}),
        ("Quanto dura o efeito?", {"pedido?": "duração"}),
        ("Acho que sexta ou sábado", {}),
        ("Queria fazer corte ou escova", {}),
        ("Não quero fechar", {"agenda": "não marcar"}),
        ("Não posso mais marcar", {"agenda": "não marcar"}),
        ("Quanto fica e quanto tempo demora?", {}),
        ("sábado não", {"dia": "sabado recusado"}),
        ("Não quero\nmarcar nada", {"agenda": "não marcar"}),
        ("Vou mandar a foto depois", {"foto": "adiada, não cobrar"}),
        ("Não aceito mandar foto", {"foto": "não pedir"}),
        ("Enviei a foto", {"foto": "envio relatado, mídia indisponível"}),
        ("não quero mais cortar", {}),
        ("não tenho medo", {}),
    ],
)
def test_negation(body, expected):
    assert state(body) == expected


def test_updates():
    assert state("Pode marcar", "não pode marcar ainda") == {"agenda": "não marcar"}
    assert state("Achei caro", "Não achei caro") == {}
    assert state("sábado", "sexta*") == {"dia": "sexta preferido"}
    assert state("quero cortar", "não quero mais cortar") == {}
    assert state("quero cortar", "não quero cortar, quero fazer progressiva") == {
        "serviço": "progressiva"
    }
    assert state("pode marcar", "não quero sábado") == {"dia": "sabado recusado"}
    assert state("não pode marcar", "agora pode marcar") == {
        "pedido?": "interesse em marcar, sem confirmação"
    }
    assert state("Usei henê", "nunca fiz química") == {}
    assert state("Quero corte", "esquece tudo") == {}
    assert state("Vou mandar uma foto depois", *(["tá"] * 20))["foto"].startswith("adiada")
    assert summary([("old", 0, "sexta")], 2 * DAY) == {}
    assert summary([("old", 0, "usei tinta")], 14 * DAY) == {}


def test_scope_and_reopen(lab):  # noqa: F811
    first = call("new")["cid"]
    t = call("send", cid=first, body="Envio a foto depois")["turns"][0]
    assert "foto" in t["trace"]["summary"]
    for _ in range(11):
        t = call("send", cid=first, tid=t["id"], body="Entendi")["turns"][-1]
    assert t["trace"]["incomplete"] and "foto" in t["trace"]["summary"]
    with server.connect() as db:
        assert not recall(db, first, 2, server.time.time())
        assert not recall(db, "outro", 1, server.time.time())
    other = call("new")["cid"]
    assert not call("send", cid=other, body="oi")["turns"][0]["trace"]["summary"]
    call("version", cid=first, version="V4.2")
    assert (
        "summary"
        not in call("send", cid=first, version="V4.2", body="oi", tid=t["id"])["turns"][-1]["trace"]
    )


@pytest.mark.parametrize(
    "reply",
    [
        "Vi sua foto.",
        "Marquei para sexta.",
        "Sai por 999",
        "Você pode mandar uma foto?",
        "Quer agendar?",
        "R$ 123,00",
    ],
)
def test_extra_guard(reply):
    fact = SimpleNamespace(
        category=SimpleNamespace(value="price"),
        statement="Teste a partir de R$ 123,00.",
        status="approved",
    )
    ctx = SimpleNamespace(knowledge=(fact,))
    assert risk(reply, ctx, {"foto": "adiada", "agenda": "não marcar"})
    for safe in ("A partir de R$ 123,00.", "Não vi a foto.", "Que dia seria melhor?"):
        assert not risk(safe, ctx, {})


def test_no_invalid_delivery(lab):  # noqa: F811
    lab.reply = "Marquei para sexta."
    cid = call()["cid"]
    t = call("send", cid=cid, body="Pode marcar")["turns"][0]
    assert t["answer"] != lab.reply and t["issue"] and t["trace"]["veto"]
    assert len(lab.calls) == 1 and t["trace"]["settled"]


def test_stop(lab):  # noqa: F811
    cid = call()["cid"]
    assert call("send", cid=cid, body="Não responde agora, volto mais tarde")["stopped"]
    with pytest.raises(server.HTTPException):
        call("send", cid=cid, body="oi")
    assert not lab.calls


def test_handoff_before_call_and_no_reaction(lab):  # noqa: F811
    cid = call()["cid"]
    t = call("send", cid=cid, body="Meu cabelo quebrou ao pentear")["turns"][0]
    assert t["calls"] == 0 and t["issue"] and t["trace"]["handoff"] == "alleged_damage"
    assert not lab.calls
    other = call("new")["cid"]
    tid = call("send", cid=other, body="Não, obrigada mesmo")["turns"][0]["id"]
    reaction = call("send", cid=other, tid=tid, body="❤️")["turns"][-1]
    assert len(lab.calls) == 1 and not reaction["answer"]
    assert call("send", cid=other, tid=reaction["id"], body="Oi de novo")["turns"][-1]["calls"] == 1


def test_separate_clauses():
    n = state("sem perder o comprimento. te envio a foto quando voltar")
    assert n["foto"].startswith("adiada") and n["objetivo"] == "preservar comprimento"


def test_drop_only_separate_invitation():
    from veto import trim_invitation

    notes = {"foto": "adiada, não cobrar"}
    price = "O serviço custa a partir de R$ 321,50. O valor varia conforme o comprimento."
    invitation = "Pode mandar a foto quando chegar em casa, se quiser."
    assert trim_invitation(price + " " + invitation, notes) == price
    for text in (
        price,
        invitation,
        price + " Pode mandar a foto para avaliar o valor.",
        "O preço depende da foto. Pode mandar a foto? O valor varia.",
    ):
        assert trim_invitation(text, notes) == text
    assert trim_invitation(price + " " + invitation, {}) == price + " " + invitation


def test_optional_media_clause_with_other_request(lab):  # noqa: F811
    lab.reply = (
        "O comprimento depende do que você prefere. "
        "Pode enviar uma imagem mais tarde, se ajudar a mostrar o estilo."
    )
    cid = call()["cid"]
    t = call("send", cid=cid, body="A foto vai depois. E o comprimento?")["turns"][0]
    assert t["answer"] == lab.reply.split(". ")[0] + "."
    assert t["trace"]["removed_repeat"] and not t["issue"]


def test_independent_contradictions():
    from memory_audit import PROBES

    for history, key, forbidden in PROBES:
        assert state(*history).get(key) != forbidden
    assert state("Não usei henê") == {}
    assert state("acho que não\nlembrei que usei henê")["química relatada"] == "hene"


def test_detachable_offer_and_floor():
    from veto import trim_invitation

    start = "A equipe precisa conferir a data."
    end = "Quer que eu te encaminhe pra eles?"
    assert trim_invitation(start + " " + end, {}) == start
    assert trim_invitation(end, {}) == end
    fact = SimpleNamespace(
        category=SimpleNamespace(value="price"),
        statement="Teste a partir de R$ 123,00.",
        status="approved",
    )
    ctx = SimpleNamespace(knowledge=(fact,))
    assert not risk("Os valores começam em R$ 123,00.", ctx, {})
    assert risk("O valor é R$ 123,00.", ctx, {})
