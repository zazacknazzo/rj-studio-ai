"""When two visits are in play, only the author should assign each clock."""


def test_separate_visits_dont_prompt_the_writer_to_insert_an_ambiguous_clock(monkeypatch):
    from test_luna_rewrite68 import repair

    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    _, row, calls = repair()
    assert row["receipt_reported"]
    assert "[[inicio]]" not in calls["correction"]["instructions"]
    assert "sem marcadores" in calls["correction"]["instructions"]


def test_search_distinguishes_an_existing_visit_from_an_offered_one_in_either_order():
    from test_luna_review52 import vote
    from test_luna_two_visits67 import FIRST, NEW, Desk

    from rj_studio_ai.livia_pg import slot_proof

    desk = Desk()
    context = dict(
        agenda=desk.context_for_review() | dict(offers=[], last_shown=[]),
        result=dict(kind="options", requested_day=desk.offer["day"], options=[desk.offer]),
        reading=dict(agenda=dict(op="slots", subject="self", services=["verb"])),
    )
    new = NEW.replace("confirmada", "disponível")
    for message, dates, roles in [
        (FIRST + " " + new, ["current", "destination"], ["previous", "arrival"]),
        (new + " " + FIRST, ["destination", "current"], ["arrival", "previous"]),
    ]:
        ballot = vote(
            "customer",
            "result",
            "agenda",
            claims=[("appointment_slot", "result"), ("visit_status", "agenda")],
            date_roles=dates,
            clock_roles=roles,
        )

        def check(line, vote):
            text, error = slot_proof.bind(line, ["xy1"], context)
            return slot_proof.review_offer(
                error, vote, dict(context, proposal=dict(message=text, shown=["xy1"]))
            )

        assert not check(message, ballot)
        assert not check(message, dict(ballot, clock_roles=["arrival", "arrival"]))
        assert check(message, dict(ballot, clock_roles=roles[::-1]))
        assert check(message, dict(ballot, claims=ballot["claims"][:1]))
        assert check(message.replace("9h30", "10h30"), ballot)


def test_pending_question_can_cite_its_result_once(monkeypatch):
    from test_luna_check_status54 import ask
    from test_luna_review52 import vote

    text = "Confirmo sua presença no design?"
    for source in ("result", "agenda"):
        ballot = vote("customer", status_question="ask_confirm", claims=[("visit_status", source)])
        row, _, desk = ask(monkeypatch, "confirm", text, ["pending"], ballot)
        assert (row.get("final") == text) == (source == "result")
        assert desk.shown == (["pending"] if source == "result" else [])


def test_unchanged_does_not_impose_a_clock_and_preserves_a_requested_finish(monkeypatch):
    from test_luna_summary71 import CHECK, SUMMARY, attempt

    from rj_studio_ai.livia_pg import visit_summary

    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    no_time = "Reservei a coloração. O design continua marcado."
    desk, row, _ = attempt(no_time, dict(CHECK, clock_roles=None))
    assert desk.calls == [("book", True)] and row["final"] == no_time
    _, _, calls = attempt()
    import json

    facts = json.loads(calls["audit"]["input"][0]["content"])
    review = dict(CHECK, finish_requested=True, clock_roles=["arrival", "departure"])
    for text, ok in [
        (SUMMARY.replace("às 15h", "das 15h às 16h"), True),
        (SUMMARY.replace("às 15h", "das 15h às 16h30"), False),
    ]:
        facts["proposal"]["message"] = text
        assert bool(visit_summary.readback(review, facts)) == ok
        assert not visit_summary.readback(dict(review, finish_requested=False), facts)
