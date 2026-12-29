"""One author, one current search, one reviewed message. No retry after veto."""

import pytest
from test_agenda52 import request
from test_luna_review52 import data, reading, run, vote
from test_luna_scope54 import Availability

from rj_studio_ai.livia_pg import dialogue, slot_proof


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


class Thursday(Availability):
    offered = ["early"]
    carried = False

    def run(self, fn, *args):
        if fn == dialogue.agenda52.carry:
            self.carried = True
        return super().run(fn, *args)

    def execute(self, job, approved):
        result = super().execute(job, approved)
        result["options"][0].update(
            day=job.day,
            finish="11:45",
            stages=[
                dict(id="iris", at="09:00", service="Design"),
                dict(id="verb", at="09:45", service="Coloração"),
            ],
        )
        return result


def offer(
    text="O design começa às 9h e a coloração às 9h30.",
    alternative="Na quinta consigo te atender às [[vaga]]. Dá tempo antes do almoço.",
    *,
    shown=("early",),
    claims=(("appointment_slot", "result"),),
    problem=None,
):
    board = Thursday()
    before, marker, after = alternative.partition("[[etapas]]")
    if not marker:
        before, marker, after = alternative.partition("[[vaga]]")
    backup = (
        dict(before=before, detail="stages" if marker == "[[etapas]]" else "arrivals", after=after)
        if marker
        else None
    )
    row, calls = run(
        reading(agenda=request("slots", services=["iris", "verb"], day="2027-01-07")),
        vote("customer"),
        message="Design e coloração na quinta dia 7. Dá tempo antes do almoço?",
        history=[],
        timestamps=[],
        tools=board,
        repair=dict(message=text, shown=list(shown), arrival_text=backup),
        again=vote("result", claims=claims, issue=problem),
    )
    assert list(calls) == ["generation", "audit", "correction", "reaudit"]
    assert board.carried == bool(row["final"])
    schema = calls["correction"]["text"]["format"]["schema"]
    # Old transcripts are readable, but no new author has to assemble fragments.
    assert list(schema["properties"]) == schema["required"] == ["shown", "message"]
    assert "arrival_text" not in calls["correction"]["instructions"]
    return row, data(calls["reaudit"])["proposal"]


@pytest.mark.parametrize(
    "primary",
    [
        "Na quinta tenho às 9h. Design às 9h e coloração às 9h45.",
        "Design às 9h e a cor às 9h45.",
        "O design às 9h e a coloração às 9h30.",
    ],
)
def test_only_a_fully_bound_version_is_reviewed_and_carried(primary):
    row, proposal = offer(primary)
    assert row["offer_recovery"] and row["shown"] == ["early"]
    assert row["final"] == "Na quinta consigo te atender às 9h. Dá tempo antes do almoço."
    assert proposal == dict(message=row["final"], shown=["early"])
    assert primary not in str(proposal) and row["correction"] == row["final"]


def test_author_can_preserve_details_or_use_the_original_voice():
    row, proposal = offer(alternative="Consigo assim na quinta. [[etapas]].")
    assert (
        proposal["message"]
        == row["final"]
        == ("Consigo assim na quinta. Design às 9h e Coloração às 9h45.")
    )
    original = "Na quinta, às 9h dá tempo, sim!"
    row, proposal = offer(original, alternative="Outra às [[vaga]].")
    assert not row.get("offer_recovery")
    assert row["final"] == original == proposal["message"]


def test_fields_around_a_fragment_are_freely_written_but_do_not_supply_clocks():
    phrase = dialogue.SlotText(before="Sim, às", detail="arrivals", after="te atende?")
    assert phrase.phrase() == "Sim, às [[vaga]] te atende?"
    row, proposal = offer("Posso às 9h e às 9h30.", alternative=phrase.phrase())
    assert row["final"] == proposal["message"] == "Sim, às 9h te atende?"


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(problem="A proposta não atende ao pedido."),
        dict(claims=[]),
        dict(alternative="Que tal 9h30?"),
        dict(alternative="Tenho às 10h. [[vaga]]"),
        dict(alternative="Na sexta dia 8 tenho às [[vaga]]."),
        dict(alternative="Sexta [[vaga]]."),
        dict(alternative="Na sexta tenho às [[vaga]].", problem="O dia da oferta é quinta."),
        dict(alternative="Sexta-feira consigo às [[vaga]]."),
        dict(alternative="Às [[vaga]] ou [[vaga]]?"),
        dict(alternative="Às [[vaga]] por R$ 8."),
        dict(alternative="Tenho [[vaga]] [[serviço]]."),
        dict(shown=["other"]),
        dict(shown=["early", "early"]),
        dict(shown=[]),
        dict(text="Na sexta dia 8 consigo às 9h."),
    ],
)
def test_invalid_or_unaudited_alternatives_do_not_create_an_offer(kwargs):
    row, _ = offer(**kwargs)
    assert not row["final"] and row["status"] == "review"


def test_only_a_fresh_search_for_the_same_composition_can_supply_clocks():
    option = dict(id="s", action="book", arrival="13:00", stages=[dict(id="iris", at="13:00")])
    data = dict(agenda=dict(offers=[option]), reading=dict(agenda=dict(services=["verb"])))
    _, issue = slot_proof.bind("Tenho às 10h.", ["s"], data)
    for kind in ("receipt", "check", "need_name", "options"):
        context = dict(data, result=dict(kind=kind, options=[option]))
        assert not slot_proof.alternative("Tenho às [[vaga]].", ["s"], context, issue)
    assert not slot_proof.alternative("Tenho às [[vaga]].", ["s"], data, issue)


def test_calendar_labels_support_semantic_review_without_mistaking_ordinals_for_dates():
    options = [dict(id="s", action="book", day="2027-01-07")]
    context = dict(result=dict(kind="options", options=options))
    for name, model in (("answer52", dialogue.SlotAnswer), ("audit52", dialogue.Verdict)):
        wire = dialogue.wire(name, model, "", context)
        assert data(wire)["clock"]["offer_days"] == {"2027-01-07": "quinta"}
        assert data(wire)["result"] == context["result"]
    assert "clock" not in context
    row, _ = offer("Às 9h dá pra começar. Na segunda etapa você faz a coloração.")
    assert row["final"] and not row.get("offer_recovery")


@pytest.mark.parametrize(
    "fragment", ["[[vaga]]30", "1[[vaga]]", "[[vaga]] e meia", "[[vaga]]15min"]
)
def test_words_outside_a_verified_fragment_cannot_change_the_displayed_clock(fragment):
    row, _ = offer(alternative=f"Na quinta, às {fragment}.")
    assert not row["final"] and row["status"] == "review"
    row, _ = offer(text=f"Na quinta, às {fragment}.", alternative="")
    assert not row["final"] and row["status"] == "review"


def test_every_clock_in_a_rendered_itinerary_is_rechecked():
    slot = dict(
        id="s",
        action="book",
        arrival="09:00",
        stages=[
            dict(id="iris", service="Design", at="09:00"),
            dict(id="verb", service="Coloração", at="10:00"),
        ],
    )
    context = dict(result=dict(kind="options", options=[slot]))
    assert slot_proof.bind("[[etapas]]30.", ["s"], context)[1]
    assert slot_proof.bind("[[etapas]] e meia.", ["s"], context)[1]
    assert slot_proof.bind("[[etapas]].", ["s"], context) == (
        "Design às 9h e Coloração às 10h.",
        None,
    )


def test_arrival_can_introduce_the_exact_itinerary_with_explicit_stage_selection():
    text = "Começando às 9h, fica assim. [[etapas]]."
    expected = "Começando às 9h, fica assim. Design às 9h e Coloração às 9h45."
    for primary in [text, "Às 8h?"]:
        row, proposal = offer(primary, alternative=text)
        assert row["offer_recovery"]
        assert row["final"] == proposal["message"] == expected
    assert not offer(text, alternative="")[0]["final"]


@pytest.mark.parametrize(
    "text",
    [
        "Vindo às 8h45, [[etapas]].",
        "Vindo às 9h e meia, [[etapas]].",
        "Pode ser às 9h ou às 9h45? [[etapas]]",
        "A coloração começa às 9h. [[etapas]]",
        "[[etapas]]. Chegando às 9h.",
        "Vindo às 9h, [[etapas]]30.",
        "Às 9h então. [[etapas]] ou [[etapas]].",
    ],
)
def test_itinerary_does_not_license_a_different_or_ambiguous_clock(text):
    row, _ = offer(text, alternative=text)
    assert not row["final"] and row["status"] == "review"
