"""Behavior contracts. Naturalness is judged separately on complete conversations."""

import json
from contextlib import closing
from types import SimpleNamespace

import delta52
import dialogue52
import pytest
import salon52
import server
from check52 import FAMILY, PROBES, START
from test_experiment import lab  # noqa: F401
from test_interests import CASES
from trials import situation

from rj_studio_ai.providers.openai_contract import response_request


@pytest.fixture
def salon(lab):  # noqa: F811
    (server.ROOT / "pub.json").write_text(json.dumps(salon52.publication()))
    return lab


def simulate(db, lab, version, lines):  # noqa: F811
    cid = server.create(db, "teste", version)
    for body in lines:
        server.send(db, cid, version, body, "double", capture_wire=True)
    return server.state(db, cid)


@pytest.mark.parametrize(
    "lines", [[START, q] for q, _ in PROBES] + [FAMILY] + [c["turns"] for c in CASES]
)
@pytest.mark.parametrize("version", ["B", "V5.2"])
def test_unfiltered_evidence_and_literal_scope(salon, lines, version):
    with closing(server.connect()) as db:
        state = simulate(db, salon, version, lines)
        wire = salon.calls[-1]
        assert [m["content"] for m in wire["input"] if m["role"] == "user"] == lines
        assert len(salon.calls) == len(lines)
        assert len(state["turns"][-1]["trace"]["facts"]) == 40
        assert "wire" not in state["turns"][-1]["trace"]
        if version == "B":
            assert all(p in str(wire) for p in salon52.TABLES.values())
        else:
            from offers52 import references

            offers = references(SimpleNamespace(knowledge=server.Copy(version).document.facts))
            assert all(phrase in str(wire) for phrase in offers.values())
        assert not any(k in str(wire) for k in ("interesse luzes", "foco?"))


def test_parity_with_transport(salon):
    with closing(server.connect()) as db:
        simulate(db, salon, "B", [START])
        profile = server.Copy("B")
        message, ctx, _, _ = situation([dict(user=START)], "V4.2", profile)
        from dataclasses import replace

        ctx = replace(ctx, knowledge=tuple(profile.document.facts))
        request = response_request(
            message,
            ctx,
            model=server.LUNA,
            reasoning_effort="low",
            max_output_tokens=1024,
            optimize_native=True,
        )
        assert dialogue52.compose(request, ctx, "B") == salon.calls[0]


def test_no_cross_service_swap(salon):
    salon.reply = "Corte feminino custa R$ 79."
    with closing(server.connect()) as db:
        s = simulate(db, salon, "B", ["preço do corte feminino"])
        assert s["turns"][0]["trace"]["veto"] == "wrong_table_option"
        assert s["turns"][0]["answer"] != salon.reply


def test_revocation_reopen_other_business_and_failure(salon):
    profile = server.Copy("D")

    def item(estado):
        return dict(pessoa="cliente", servico="corte", estado=estado, trecho="corte")

    assert not delta52.supported([item("agendado"), item("interesse")], "não")
    now = 200
    with closing(server.connect()) as db:
        for i, action in enumerate(["interesse", "cancelado", "correção"]):
            tid = str(i)
            trace = json.dumps(dict(changes=[item(action)], business=profile.name, source=tid))
            db.execute(
                "insert into turns(id,chat,trace,body,answer) values(?,?,?,'corte',?)",
                (tid, "here", trace, "ok" if i < 2 else None),
            )
            db.execute("insert into origins values(?,?,?,?)", (tid, 100 + i, profile.version, "D"))
    with closing(server.connect()) as db:
        assert delta52.recall(db, "here", profile, now) == [["cliente", "corte", "cancelado"]]
        assert not delta52.recall(db, "there", profile, now)
        assert not delta52.recall(db, "here", profile, now + 15 * 86400)
        for other in [
            dict(name="outro", version=profile.version),
            dict(name=profile.name, version=1),
        ]:
            assert not delta52.recall(db, "here", SimpleNamespace(**other), now)


def test_only_current_publication_over_history(salon):
    with closing(server.connect()) as db:
        salon.reply = "O corte feminino custa R$ 105."
        s = simulate(db, salon, "B", ["quanto fica o corte feminino?"])
        data = salon52.publication()
        data["version"] += 1
        data["document"]["items"][5]["statement"] = "Corte feminino: R$ 120,00."
        (server.ROOT / "pub.json").write_text(json.dumps(data))
        server.send(db, s["cid"], "B", "continua esse valor?", "double")
        wire = salon.calls[-1]
        assert "120,00" in str(wire["input"][0]) and "105" not in str(wire["input"][0])
        assert server.state(db, s["cid"])["turns"][-1]["answer"] != salon.reply
