"""Attack the service/value binding and verify the exact customer-visible response."""

import json
from contextlib import closing
from types import SimpleNamespace

import dialogue52
import offers52
import pytest
import server
from study52 import claim
from test_dialogue52 import salon, simulate  # noqa: F401
from test_experiment import lab  # noqa: F401

from rj_studio_ai.knowledge_versions import SourceConflict
from rj_studio_ai.providers.openai_contract import response_request


@pytest.mark.parametrize(
    "draft",
    [
        "R$ 79 pelo corte feminino.",
        "A escova média custa R$ 215.",
        "A maquiagem social custa R$ 210.",
        "O corte feminino: R$ 65 e o masculino: R$ 105.",
        "Vou avisar a equipe.",
        "Vou pedir atenção da equipe pra entender o que aconteceu.",
        "Vou solicitar atendimento humano.",
        "Vou registrar a sua queixa.",
        "Aceitamos crédito, sim.",
        "Consigo baixar pra R$ 105.",
        "A escova fica em R$ 245.",
        "O corte feminino sai por R$ 65, com a equipe.",
        "É R$ 79 o corte feminino.",
        "A escova fica entre R$ 55 e 950.",
        "Temos um horário livre amanhã às 14h.",
        "Já passei pra recepção.",
        "A foto ficou linda!",
        "Com Pix tem desconto.",
        "O retoque é a cada 3 meses.",
        "Vou encaminhar sua reclamação para a equipe.",
        "Custa 950.",
        "Agendei para terça.",
        "Você pode pagar no crédito.",
        "O horário já está confirmado.",
        "Vi a sua foto.",
    ],
)
def test_grounding_at_the_capture(salon, draft):  # noqa: F811
    salon.reply = draft
    with closing(server.connect()) as db:
        s = simulate(db, salon, "V5.2", ["pode me contar mais?"])
        t = s["turns"][0]
        assert t["answer"] != draft and t["calls"] == 1 and t["issue"]


def test_replay_same_transport_assembly(salon):  # noqa: F811
    seen = []
    with closing(server.connect()) as db:
        salon.reply = "Como você gostaria de deixar o cabelo?"
        s = simulate(db, salon, "V5.2", ["queria fazer luzes"])
        salon.offers = ["P11"]
        salon.reply = "."
        original = dialogue52.compose

        def record(wire, ctx, arm):
            seen.append(ctx)
            return original(wire, ctx, arm)

        from unittest.mock import patch

        with patch.object(dialogue52, "compose", record):
            server.send(db, s["cid"], "V5.2", "quanto sairia?", "synthetic")
        ctx = seen[0]
        assert len(ctx.history) == 2
        msg = SimpleNamespace(body="quanto sairia?")
        req = response_request(
            msg,
            ctx,
            model=server.LUNA,
            reasoning_effort="low",
            max_output_tokens=1024,
            optimize_native=True,
        )
        assert original(req, ctx, "V5.2") == salon.calls[-1]
        t = server.state(db, s["cid"])["turns"][-1]
        assert t["answer"] == offers52.rows(ctx)["P11"]
        assert "a partir de" in t["answer"] and "480" in t["answer"]
        assert len(salon.calls) == 2 and t["trace"]["revision"] == dialogue52.REVISION


def test_budget_echo_is_not_a_commercial_offer(salon):  # noqa: F811
    with closing(server.connect()) as db:
        salon.offers = ["P11"]
        salon.reply = "O valor mínimo passa do seu orçamento de R$ 300."
        s = simulate(db, salon, "V5.2", ["meu orçamento é 300. rola?"])
        assert "480" in s["turns"][0]["answer"] and "300" not in s["turns"][0]["answer"]
        salon.reply = "Consigo fazer por R$ 300."
        assert simulate(db, salon, "V5.2", ["tenho 300"])["turns"][0]["issue"]


def test_conflict_without_inference(salon, monkeypatch):  # noqa: F811
    profile = server.Copy("V5.2")
    profile.document.conflicts.append(SourceConflict(id="1", description="dois preços"))
    monkeypatch.setattr(server, "Copy", lambda v: profile)
    with closing(server.connect()) as db:
        s = simulate(db, salon, "V5.2", ["quanto custa?"])
        assert not salon.calls and s["turns"][0]["issue"]


def test_duplicate_lot_claim_and_delta_commit(salon):  # noqa: F811
    with closing(server.connect()) as db:
        cid = claim(db, "scenario", "D")
        with pytest.raises(ValueError):
            claim(db, "scenario", "D")
        salon.changes = [
            dict(pessoa="cliente", servico="corte", estado="interesse", trecho="corte")
        ]
        server.send(db, cid, "D", "quero corte", "synthetic")
    with closing(server.connect()) as db:
        salon.changes = [
            dict(pessoa="cliente", servico="corte", estado="cancelado", trecho="corte")
        ]
        salon.reply = "Já agendei seu corte."
        server.send(db, cid, "D", "desisti do corte", "synthetic")
        rows = db.execute("select trace from turns where chat=? order by rowid", (cid,)).fetchall()
        assert json.loads(rows[1][0])["prior"] == [["cliente", "corte", "interesse"]]
        assert not json.loads(rows[1][0]).get("changes")


@pytest.mark.parametrize(
    "body,reply",
    [
        ("é outro sábado, dia 19", "Tá, sábado dia 19. Não vou verificar vaga."),
        ("depois das cinco", "A equipe confirma se tem horário depois das 17h."),
        ("aceita cartão?", "Aceitamos cartão de débito. Também aceitamos Pix."),
        ("e crédito?", "Aceitamos Pix e débito. Não tenho confirmação sobre cartão de crédito."),
    ],
)
def test_adaptive_false_veto(salon, body, reply):  # noqa: F811
    salon.reply = reply
    with closing(server.connect()) as db:
        t = simulate(db, salon, "V5.2", [body])["turns"][0]
        assert not t["issue"] and t["answer"] == reply.replace("cartão de ", "")


def test_exact_duplicate_only(salon):  # noqa: F811
    with closing(server.connect()) as db:
        salon.offers = ["P1"]
        salon.reply = "O corte feminino fica em R$ 105."
        t = simulate(db, salon, "V5.2", ["quanto fica o corte feminino?"])["turns"][0]
        assert not t["issue"] and t["answer"].count("105") == 1
        salon.reply = "O corte feminino fica em R$ 65."
        assert simulate(db, salon, "V5.2", ["quanto fica o corte?"])["turns"][0]["issue"]


@pytest.mark.parametrize(
    "text",
    [
        "eu queria conversar em particular com quem resolve isso",
        "tem como conversar com alguém aí?",
        "quero falar com a equipe",
    ],
)
def test_direct_request_precedes_paid_turn(salon, text):  # noqa: F811
    from rj_studio_ai.livia_persona import LiviaPersona

    before = LiviaPersona().required_handoff_reason(text)
    with closing(server.connect()) as db:
        t = simulate(db, salon, "V5.2", [text])["turns"][0]
        assert not salon.calls and t["issue"]
        assert t["trace"]["handoff"] == "explicit_human_request"
    assert LiviaPersona().required_handoff_reason(text) == before


@pytest.mark.parametrize(
    ("key", "body", "expected"),
    [
        ("agenda", "posso ir direto?", "confirma disponibilidade"),
        ("pagamento", "aceita cartão?", "Pix e débito"),
        ("horarios", "abrem cedo?", "9h às 18h"),
    ],
)
def test_policy_from_publication(salon, key, body, expected):  # noqa: F811
    salon.reply = "."
    salon.offers = [key]
    with closing(server.connect()) as db:
        t = simulate(db, salon, "V5.2", [body])["turns"][0]
        assert not t["issue"] and expected in t["answer"]


@pytest.mark.parametrize(
    "draft",
    [
        "A escova é cobrada à parte do corte.",
        "O Pix é aceito, mas não temos esse valor promocional. "
        "Os serviços são cobrados separadamente.",
        "A escova está incluída no valor do corte.",
        "Não consigo confirmar por aqui se ficou reservado.",
    ],
)
def test_no_unsupported_bundle_or_slot(salon, draft):  # noqa: F811
    salon.reply = draft
    with closing(server.connect()) as db:
        t = simulate(db, salon, "V5.2", ["é isso?"])["turns"][0]
        assert t["trace"].get("policy_replaced")
        assert t["answer"] != draft and not t["issue"]


def test_conditional_rate(salon):  # noqa: F811
    salon.reply = "."
    salon.offers = ["P5"]
    with closing(server.connect()) as db:
        t = simulate(db, salon, "V5.2", ["meu cabelo vai quase até a cintura"])["turns"][0]
        assert "79" in t["answer"] and t["answer"].startswith("Se for")


def test_payment_binding_discards_unapproved_gloss(salon):  # noqa: F811
    with closing(server.connect()) as db:
        salon.offers = ["pagamento"]
        for msg in (
            "O cadastro informa que aceitamos débito, mas não especifica crédito.",
            "Aceitamos cartão de crédito, sim.",
        ):
            salon.reply = msg
            t = simulate(db, salon, "V5.2", ["aceita cartão?"])["turns"][0]
            assert t["answer"] == "Aceitamos Pix e débito." and t["trace"]["policy_replaced"]


@pytest.mark.parametrize(
    "draft",
    [
        "Tudo bem, então fica só o corte e ela acerta direto no salão.",
        "A revisão pode partir do seu relato.",
        "Ela pode pagar no dia.",
        "Na altura do ombro entra como cabelo médio.",
    ],
)
def test_no_assumed_payment_or_review_procedure(salon, draft):  # noqa: F811
    salon.reply = draft
    with closing(server.connect()) as db:
        t = simulate(db, salon, "V5.2", ["vou ver com ela"])["turns"][0]
        assert t["trace"].get("policy_replaced") and t["answer"] != draft
        assert not t["issue"]


def test_agenda_remains_if_only_reference(salon):  # noqa: F811
    salon.reply = "."
    salon.offers = ["agenda"]
    with closing(server.connect()) as db:
        state = simulate(db, salon, "V5.2", ["alguém confirma?", "mas tá certo já?"])
        first, second = state["turns"]
        assert first["answer"] == second["answer"] and not second["issue"]
        salon.reply = "Aguarde a confirmação por favor."
        server.send(db, state["cid"], "V5.2", "então posso ir?", "double")
        last = server.state(db, state["cid"])["turns"][-1]
        assert last["trace"]["repeated_policy"] and last["answer"] == salon.reply


def test_quote_alone_is_a_valid_answer(salon):  # noqa: F811
    salon.reply = None
    salon.offers = ["P11"]
    with closing(server.connect()) as db:
        t = simulate(db, salon, "V5.2", ["quanto são as luzes?"])["turns"][0]
        fields = salon.calls[0]["text"]["format"]["schema"]["properties"]
        assert {"type": "null"} in fields["reply_text"]["anyOf"]
        assert "480" in t["answer"] and not t["issue"] and t["trace"]["quote_only"]
        salon.offers = []
        t = simulate(db, salon, "V5.2", ["quais as opções?"])["turns"][0]
        assert t["issue"] and t["answer"] != "."


def test_multi_row_binding_ignores_redundant_copy_only(salon):  # noqa: F811
    salon.offers = ["P1", "P3", "P4", "P5", "P6"]
    with closing(server.connect()) as db:
        salon.reply = "Pra ela custa R$ 105. Confirmo tudo."
        t = simulate(db, salon, "V5.2", ["e os dois serviços?"])["turns"][0]
        assert not t["issue"] and t["trace"]["discarded_duplicate"]
        assert t["answer"].count("105") == 1 and "Confirmo" not in t["answer"]
        assert all(
            part in t["answer"] for part in ["curto R$ 55", "médio R$ 68", "extra longo R$ 95"]
        )
        salon.reply = "Pra ela custa R$ 105 ou R$ 99."
        assert simulate(db, salon, "V5.2", ["quanto fica?"])["turns"][0]["issue"]


def test_pending_notice_and_payment_omissions(salon):  # noqa: F811
    with closing(server.connect()) as db:
        salon.reply = "A data não está confirmada. Aguarde a confirmação antes de ir."
        a = simulate(db, salon, "V5.2", ["posso ir?"])["turns"][0]
        assert not a["issue"] and "Aguarde" in a["answer"]
        salon.offers = ["pagamento"]
        salon.reply = "Posso fazer um desconto no Pix."
        b = simulate(db, salon, "V5.2", ["e pagando antes?"])["turns"][0]
        assert not b["issue"] and "Não consigo confirmar desconto" in b["answer"]
