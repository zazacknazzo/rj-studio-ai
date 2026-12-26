"""Synthetic HTTPS lab. A technical summary can omit facts present in the source."""

import mac53
from browser53 import pytestmark as pytestmark
from browser53_lab import isolated as isolated
from browser53_lab import lab as lab
from browser53_lab import live_lab as live_lab
from browser53_lab import snap
from playwright.sync_api import expect
from test_agenda52 import event, trace
from test_agenda_interruption53 import accepted, count
from test_luna_review52 import reading, vote

from rj_studio_ai.livia_pg import tasks


def test_review_original_before_releasing_estimate(live_lab, lab, monkeypatch):  # noqa: F811
    page, pump, origin = live_lab
    page.emulate_media(reduced_motion="reduce")
    begin = "Tenho quatrocentos reais. Pode conferir as luzes só nas pontas? <b>Sem raiz</b>."
    summary = "Quanto ficam as luzes só nas pontas?"
    reply = "Deixei a pergunta para a equipe."
    lab.plan = reading(reply, agenda=None, events=[event("consultation", begin, "luzes", summary)])
    lab.override[2] = vote(
        "customer",
        "consultation",
        consultation_authorized=True,
        claims=[("operation", "consultation")],
    )
    page.click("#view")
    page.fill("#msg", begin)
    page.click("#send")
    page.click("#activate")
    expect(page.locator("#chat .bubble:not(.mine)")).to_contain_text(reply, timeout=18000)
    key = trace(pump)[-1][0]["crm"]["consultation"]

    def saved():
        ((task,),) = count(pump, "SELECT body FROM care_tasks WHERE id=?", (key,))
        return task

    task = saved()
    assert task["action"] == summary and task["owner"] == mac53.OPERATOR
    page.goto(origin + "/#pendencias/" + task["customer"])
    button = page.locator(f'.care-task[data-key="{key}"]')
    form = page.locator("dialog[open] #care-task-form")
    source = form.locator('section.care-review-context[aria-label="Conversa do pedido"]')
    answer = form.locator('[name="answer"]')

    def open_task():
        button.click()
        expect(form).to_be_visible()
        expect(form).to_contain_text(summary)

    def submit(command):
        with page.expect_response(origin + "/api/tasks") as posted:
            form.locator(f'button[value="{command}"]').click()
        assert posted.value.ok
        expect(form).to_have_count(0)

    for width, height in [(1440, 900), (390, 844)]:
        page.set_viewport_size(dict(width=width, height=height))
        open_task()
        expect(source).to_be_visible()
        expect(source.locator(".care-review-message")).to_contain_text([begin, reply])
        expect(source.get_by_text("Sem raiz", exact=True)).to_have_count(0)
        expect(answer).to_be_visible()
        assert form.evaluate("""el => [el.closest('dialog'), el,
            ...el.querySelectorAll('.care-review-context, .care-review-message')
        ].every(n => n.scrollWidth <= n.clientWidth + 1)""")
        form.evaluate("""el => Promise.all(el.closest('dialog').getAnimations({subtree:true})
            .filter(a => Number.isFinite(a.effect.getTiming().iterations))
            .map(a => a.finished.catch(() => {})))""")
        snap(page, f"decisao-{width}")
        form.locator('[data-action="close"]').click()

    # Simulate a stale customer projection, never modify the PostgreSQL record.
    original = tasks.snapshot

    def mismatch(store, member, chats, *args, **kwargs):
        result = original(store, member, chats, *args, **kwargs)
        for chat in chats:
            if chat.get("customer") == task["customer"]:
                chat["customerVersion"] += 1
        return result

    open_task()
    expect(source).to_contain_text(begin)
    with monkeypatch.context() as patch:
        patch.setattr(tasks, "snapshot", mismatch)
        # The next refresh must dismiss the old authorized copy before reopening.
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        expect(form).to_have_count(0, timeout=15000)
        open_task()
        expect(source).to_have_count(0)
        expect(form).to_contain_text("Confira o pedido na conversa")
        expect(form).not_to_contain_text(begin)
        form.locator('[data-action="close"]').click()
    page.reload()
    open_task()
    expect(source).to_be_visible()
    form.locator('[name="owner"]').select_option(mac53.DESK)
    submit("save")
    assert saved()["owner"] == mac53.DESK
    page.reload()
    open_task()
    expect(form).to_contain_text("A decisão está com")
    expect(form).not_to_contain_text(begin)
    expect(source).to_have_count(0)
    expect(answer).to_have_count(0)
    form.locator('[name="owner"]').select_option(mac53.OPERATOR)
    submit("save")
    page.reload()
    open_task()
    expect(source).to_contain_text(begin)
    decision = "Somente nas pontas, mediante avaliação presencial."
    answer.fill(decision)
    form.locator('[name="amount"]').fill("369.50")
    submit("answer")
    record = saved()
    assert record["status"] == "done"
    assert record["decision"] == dict(
        answer=decision, service="luzes", question=summary, cents=36950
    )
    assert len(lab.calls) == 2 and accepted(pump) == [(reply,)]
