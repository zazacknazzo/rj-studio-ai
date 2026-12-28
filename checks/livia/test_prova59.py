"""Offline checks. Does not require the private lab or a key."""

import io
import json
import sys
from datetime import timedelta

import prova59 as p
import pytest

SHA = "a" * 40
NOW = p.datetime(2026, 12, 26, 20, 0, tzinfo=p.ZONE)


def wire(stage):
    return dict(
        model="gpt-6-luna",
        store=False,
        service_tier="default",
        reasoning={"effort": "low"},
        max_output_tokens=1024,
        text={"format": {"name": stage}},
    )


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(p, "HOME", tmp_path)
    monkeypatch.setattr(p, "git", lambda *_: SHA)
    monkeypatch.setattr(p, "KEY_REF", tmp_path / "no-key")
    return tmp_path


def authorize(home, **changes):
    data = (
        dict(
            scope="dev59-synthetic",
            calls=400,
            microbrl=400 * p.UNIT,
            target=p.FIRST_TARGET,
            reference="simulated",
            expires=p.END.isoformat(),
        )
        | changes
    )
    file = home / "grant.json"
    file.write_text(json.dumps(data))
    file.chmod(0o600)
    extra = home / "grant-r18b.json"
    extra.write_text(
        json.dumps(
            dict(
                scope="dev59-synthetic",
                first=621,
                last=660,
                calls=40,
                microbrl=4177920,
                round="R18",
                target=p.TARGET,
                expires=data["expires"],
                reference="owner-d57-r18b",
            )
        )
    )
    extra.chmod(0o600)


def test_restricted_development_cases_and_actual_duration():
    for n in range(7):
        today = NOW.date() + timedelta(days=n)
        cases = p.plans(today)
        assert list(cases) == ["T11", "T12", "T13", "T14"]
        assert set(p.goals(today)) == {"T11", "T12"}
        turns = [item for case in cases.values() for item in case]
        assert len(turns) == 8 and "wait" not in turns
        assert (
            4 * len(turns) + sum(a.get("interrupt_at", 0) for a in turns if isinstance(a, dict))
            <= p.ROUND
        )
        for case, (_, day, start, end, services) in p.goals(today).items():
            actual = p.datetime.fromisoformat(day)
            assert actual.strftime("%d/%m/%Y") in str(cases[case])
            assert actual.date() > today and 1 <= actual.weekday() <= 5
            assert start >= 540 and end <= 1140 and (end <= 780 or start >= 840)
            assert services == sorted(services)
        assert turns[1]["replay"] and turns[1]["interrupt_at"] == 2


def test_smoke_uses_real_adapter_but_mock_transport(home, monkeypatch, capsys):
    directory = home / "dry-x" / "Smoke"
    case = directory / "Dry"
    case.mkdir(parents=True)
    inputs = "".join(json.dumps([wire(stage), 15]) + "\n" for stage in ("reading52", "audit52"))
    monkeypatch.setattr(sys, "stdin", io.StringIO(inputs))
    p.model(directory, "Dry", "smoke", SHA)
    out = capsys.readouterr().out.splitlines()
    assert out[::2][0] == "ready" and out[1::2] == ["started", "started"]
    assert json.loads(json.loads(out[2])["output"])["message"] == "Oi! Tudo bem?"
    assert json.loads(json.loads(out[4])["output"])["approved"]
    assert json.loads(out[2])["cost"] > 0 and len(list(case.glob("call*.json"))) == 2
    assert p.rows() == [] and not p.KEY_REF.exists()


@pytest.mark.parametrize(
    "case,mode,folder",
    [
        ("Dry", "dev", "Smoke"),
        ("T01", "dev", "temp"),
        ("Dry", "smoke", "R18"),
        ("T01", "smoke", "Smoke"),
    ],
)
def test_no_mode_confusion(home, case, mode, folder):
    with pytest.raises(RuntimeError):
        p.model(home / "dry-x" / folder, case, mode, SHA)


@pytest.mark.parametrize(
    "config",
    [
        {"scope": "end"},
        {"reference": " "},
        {"calls": 120},
        {"target": "b" * 40},
        {"microbrl": -1},
        {"expires": NOW.isoformat()},
        {"expires": (p.END + timedelta(seconds=1)).isoformat()},
    ],
)
def test_extension_required_and_restricted(home, config):
    authorize(home, **config)
    with pytest.raises(RuntimeError):
        p.grant(NOW)


def seed(home):
    first = home / "R01"
    case = first / "T01"
    case.mkdir(parents=True)
    ledger = home / "ledger.jsonl"
    ledger.touch(mode=0o600)
    with ledger.open("a") as f:
        for i in range(1, 78):
            print(
                json.dumps(dict(n=i, round="R01", sha=p.FIRST_RUNNER, case="T01", reserved=p.UNIT)),
                file=f,
            )
            p.write_private(case / f"call{i}.json", dict(n=i, cost=7000 if i < 77 else 7004))
    p.write_private(
        first / "summary.json",
        dict(
            runner=p.FIRST_RUNNER,
            target=p.FIRST_TARGET,
            status="captured",
            usage=p.accounting(first),
        ),
    )
    second = home / "R02"
    case = second / "T01"
    case.mkdir(parents=True)
    with ledger.open("a") as f:
        for i in range(78, 85):
            print(
                json.dumps(
                    dict(n=i, round="R02", sha=p.SECOND_RUNNER, case="T01", reserved=p.UNIT)
                ),
                file=f,
            )
            p.write_private(case / f"call{i}.json", dict(n=i, cost=8350 if i < 84 else 8352))
    p.write_private(
        second / "summary.json",
        dict(
            runner=p.SECOND_RUNNER,
            target=p.SECOND_TARGET,
            status="partial",
            usage=p.accounting(second),
            cumulative=dict(
                calls=84, reserve_microbrl=8773632, estimate_microbrl=597456, without_usage=0
            ),
        ),
    )
    third = home / "R03"
    case = third / "T01"
    case.mkdir(parents=True)
    with ledger.open("a") as f:
        for i in range(85, 168):
            print(
                json.dumps(dict(n=i, round="R03", sha=p.THIRD_RUNNER, case="T01", reserved=p.UNIT)),
                file=f,
            )
            p.write_private(case / f"call{i}.json", dict(n=i, cost=7100 if i < 167 else 9016))
    p.write_private(
        third / "summary.json",
        dict(
            runner=p.THIRD_RUNNER,
            target=p.THIRD_TARGET,
            status="captured",
            usage=p.accounting(third),
            cumulative=dict(
                calls=167, reserve_microbrl=17442816, estimate_microbrl=1188672, without_usage=0
            ),
        ),
    )

    fourth = home / "R04"
    case = fourth / "T01"
    case.mkdir(parents=True)
    with ledger.open("a") as f:
        for i in range(168, 249):
            print(
                json.dumps(
                    dict(n=i, round="R04", sha=p.FOURTH_RUNNER, case="T01", reserved=p.UNIT)
                ),
                file=f,
            )
            p.write_private(case / f"call{i}.json", dict(n=i, cost=6400 if i < 248 else 7300))
    p.write_private(
        fourth / "summary.json",
        dict(
            runner=p.FOURTH_RUNNER,
            target=p.FOURTH_TARGET,
            status="captured",
            usage=p.accounting(fourth),
            cumulative=dict(
                calls=248, reserve_microbrl=25903104, estimate_microbrl=1707972, without_usage=0
            ),
        ),
    )

    fifth = home / "R05"
    case = fifth / "T01"
    case.mkdir(parents=True)
    with ledger.open("a") as f:
        for i in range(249, 329):
            print(
                json.dumps(dict(n=i, round="R05", sha=p.FIFTH_RUNNER, case="T01", reserved=p.UNIT)),
                file=f,
            )
            p.write_private(case / f"call{i}.json", dict(n=i, cost=6362 if i < 328 else 6406))
    p.write_private(
        fifth / "summary.json",
        dict(
            runner=p.FIFTH_RUNNER,
            target=p.FIFTH_TARGET,
            round="R05",
            status="captured",
            usage=p.accounting(fifth),
            cumulative=dict(
                calls=328, reserve_microbrl=34258944, estimate_microbrl=2216976, without_usage=0
            ),
        ),
    )

    sixth = home / "R06"
    case = sixth / "T01"
    case.mkdir(parents=True)
    with ledger.open("a") as f:
        row = dict(
            n=329,
            round="R06",
            case="T01",
            sha=p.SIXTH_RUNNER,
            stage="reading52",
            reserved=p.UNIT,
            at=NOW.isoformat(),
        )
        print(json.dumps(row), file=f)
    p.write_private(
        case / "call329.json",
        dict(
            n=329,
            output=None,
            cost=None,
            wire=wire("reading52"),
            metric=dict(
                error_code="provider_authentication",
                outcome="failure",
                input_tokens=None,
                output_tokens=None,
                total_tokens=None,
            ),
        ),
    )
    p.write_private(
        sixth / "summary.json",
        dict(
            runner=p.SIXTH_RUNNER,
            target=p.TARGET_06_07,
            round="R06",
            status="partial",
            usage=p.accounting(sixth),
            cumulative=dict(
                calls=329, reserve_microbrl=34363392, estimate_microbrl=2216976, without_usage=1
            ),
        ),
    )

    seventh = home / "R07"
    case = seventh / "T01"
    case.mkdir(parents=True)
    with ledger.open("a") as f:
        for i in range(330, 383):
            row = dict(
                n=i,
                round="R07",
                case="T01",
                sha=p.SEVENTH_RUNNER,
                stage="reading52",
                reserved=p.UNIT,
                at=NOW.isoformat(),
            )
            print(json.dumps(row), file=f)
            p.write_private(case / f"call{i}.json", dict(n=i, cost=6530 if i < 382 else 6604))
    p.write_private(
        seventh / "summary.json",
        dict(
            runner=p.SEVENTH_RUNNER,
            target=p.TARGET_06_07,
            round="R07",
            status="captured",
            usage=p.accounting(seventh),
            cumulative=dict(
                calls=382, reserve_microbrl=39899136, estimate_microbrl=2563140, without_usage=1
            ),
        ),
    )

    eighth = home / "R08"
    case = eighth / "T07"
    case.mkdir(parents=True)
    with ledger.open("a") as f:
        for i in range(383, 393):
            row = dict(
                n=i,
                round="R08",
                case="T07",
                sha=p.EIGHTH_RUNNER,
                stage="reading52",
                reserved=p.UNIT,
                at=NOW.isoformat(),
            )
            print(json.dumps(row), file=f)
            p.write_private(case / f"call{i}.json", dict(n=i, cost=7320 if i < 392 else 7332))
    p.write_private(
        eighth / "summary.json",
        dict(
            runner=p.EIGHTH_RUNNER,
            target=p.TARGET_08_09,
            round="R08",
            status="captured",
            cases=dict(T07=dict(calls=10)),
            usage=p.accounting(eighth),
            cumulative=dict(
                calls=392, reserve_microbrl=40943616, estimate_microbrl=2636352, without_usage=1
            ),
        ),
    )

    ninth = home / "R09"
    case = ninth / "T07"
    case.mkdir(parents=True)
    with ledger.open("a") as f:
        for i in range(393, 397):
            row = dict(
                n=i,
                round="R09",
                case="T07",
                sha=p.NINTH_RUNNER,
                stage="reading52",
                reserved=p.UNIT,
                at=NOW.isoformat(),
            )
            print(json.dumps(row), file=f)
            p.write_private(case / f"call{i}.json", dict(n=i, cost=7446))
    p.write_private(
        ninth / "summary.json",
        dict(
            runner=p.NINTH_RUNNER,
            target=p.TARGET_08_09,
            round="R09",
            status="partial",
            cases=dict(T07=dict(calls=4)),
            usage=p.accounting(ninth),
            cumulative=dict(
                calls=396, reserve_microbrl=41361408, estimate_microbrl=2666136, without_usage=1
            ),
        ),
    )

    tenth = home / "R10"
    for case_name in ("T11", "T07"):
        (tenth / case_name).mkdir(parents=True)
    with ledger.open("a") as f:
        for i in range(397, 413):
            cid = "T11" if i <= 406 else "T07"
            print(
                json.dumps(
                    dict(
                        n=i,
                        round="R10",
                        case=cid,
                        sha=p.TENTH_RUNNER,
                        stage="reading52",
                        reserved=p.UNIT,
                        at=NOW.isoformat(),
                    )
                ),
                file=f,
            )
            p.write_private(tenth / cid / f"call{i}.json", dict(n=i, cost=6705))
    p.write_private(
        tenth / "summary.json",
        dict(
            runner=p.TENTH_RUNNER,
            target=p.TARGET_10,
            round="R10",
            status="captured",
            cases=dict(T07=dict(calls=6), T11=dict(calls=10, flags=["silent"])),
            usage=p.accounting(tenth),
            cumulative=dict(
                calls=412, reserve_microbrl=43032576, estimate_microbrl=2773416, without_usage=1
            ),
        ),
    )

    eleventh = home / "R11"
    for case_name in ("T11", "T12"):
        (eleventh / case_name).mkdir(parents=True)
    with ledger.open("a") as f:
        for i in range(413, 421):
            cid = "T11" if i <= 416 else "T12"
            print(
                json.dumps(
                    dict(
                        n=i,
                        round="R11",
                        case=cid,
                        sha=p.ELEVENTH_RUNNER,
                        stage="reading52",
                        reserved=p.UNIT,
                        at=NOW.isoformat(),
                    )
                ),
                file=f,
            )
            p.write_private(eleventh / cid / f"call{i}.json", dict(n=i, cost=5427))
    p.write_private(
        eleventh / "summary.json",
        dict(
            runner=p.ELEVENTH_RUNNER,
            target=p.TARGET_11,
            round="R11",
            status="captured",
            cases=dict(T12=dict(calls=4), T11=dict(calls=4, flags=["silent"])),
            usage=p.accounting(eleventh),
            cumulative=dict(
                calls=420, reserve_microbrl=43868160, estimate_microbrl=2816832, without_usage=1
            ),
        ),
    )

    twelfth = home / "R12"
    for case_name in ("T11", "T12"):
        (twelfth / case_name).mkdir(parents=True)
    with ledger.open("a") as f:
        for i in range(421, 437):
            cid = "T11" if i <= 428 else "T12"
            print(
                json.dumps(
                    dict(
                        n=i,
                        round="R12",
                        case=cid,
                        sha=p.TWELFTH_RUNNER,
                        stage="reading52",
                        reserved=p.UNIT,
                        at=NOW.isoformat(),
                    )
                ),
                file=f,
            )
            p.write_private(twelfth / cid / f"call{i}.json", dict(n=i, cost=6429))
    p.write_private(
        twelfth / "summary.json",
        dict(
            runner=p.TWELFTH_RUNNER,
            target=p.TARGET_12,
            round="R12",
            status="captured",
            cases=dict(T11=dict(calls=8), T12=dict(calls=8, flags=["missing_visit"])),
            usage=p.accounting(twelfth),
            cumulative=dict(
                calls=436, reserve_microbrl=45539328, estimate_microbrl=2919696, without_usage=1
            ),
        ),
    )

    folder = home / "R13"
    for case_name in p.R13_CASES:
        (folder / case_name).mkdir(parents=True)
    avg, extra = divmod(p.R13_USAGE["estimate_microbrl"], len(p.R13_LEDGER))
    with ledger.open("a") as f:
        for i, cid in enumerate(p.R13_LEDGER, 437):
            row = dict(
                n=i,
                round="R13",
                case=cid,
                sha=p.THIRTEENTH_RUNNER,
                stage="reading52",
                reserved=p.UNIT,
                at=NOW.isoformat(),
            )
            print(json.dumps(row), file=f)
            p.write_private(
                folder / cid / f"call{i}.json", dict(n=i, cost=avg + int(i - 437 < extra))
            )
    p.write_private(
        folder / "summary.json",
        dict(
            runner=p.THIRTEENTH_RUNNER,
            target=p.TARGET_13,
            round="R13",
            status="captured",
            cases=p.R13_CASES,
            usage=p.accounting(folder),
            cumulative=p.R13_TOTAL,
        ),
    )

    folder = home / "R14"
    for case_name in p.R14_CASES:
        (folder / case_name).mkdir(parents=True)
    avg, extra = divmod(p.R14_USAGE["estimate_microbrl"], len(p.R14_LEDGER))
    with ledger.open("a") as f:
        for i, cid in enumerate(p.R14_LEDGER, 471):
            row = dict(
                n=i,
                round="R14",
                case=cid,
                sha=p.FOURTEENTH_RUNNER,
                stage="reading52",
                reserved=p.UNIT,
                at=NOW.isoformat(),
            )
            print(json.dumps(row), file=f)
            p.write_private(
                folder / cid / f"call{i}.json", dict(n=i, cost=avg + int(i - 471 < extra))
            )
    p.write_private(
        folder / "summary.json",
        dict(
            runner=p.FOURTEENTH_RUNNER,
            target=p.TARGET_14,
            round="R14",
            status="captured",
            cases=p.R14_CASES,
            usage=p.accounting(folder),
            cumulative=p.R14_TOTAL,
        ),
    )

    folder = home / "R15"
    for case_name in p.R15_CASES:
        (folder / case_name).mkdir(parents=True)
    avg, extra = divmod(p.R15_USAGE["estimate_microbrl"], len(p.R15_LEDGER))
    with ledger.open("a") as f:
        for i, cid in enumerate(p.R15_LEDGER, 511):
            row = dict(
                n=i,
                round="R15",
                case=cid,
                sha=p.FIFTEENTH_RUNNER,
                stage="reading52",
                reserved=p.UNIT,
                at=NOW.isoformat(),
            )
            print(json.dumps(row), file=f)
            p.write_private(
                folder / cid / f"call{i}.json", dict(n=i, cost=avg + int(i - 511 < extra))
            )
    p.write_private(
        folder / "summary.json",
        dict(
            runner=p.FIFTEENTH_RUNNER,
            target=p.TARGET_15,
            round="R15",
            status="captured",
            cases=p.R15_CASES,
            usage=p.accounting(folder),
            cumulative=p.R15_TOTAL,
        ),
    )

    for expected in p.D57_SETTLED:
        folder = home / expected["round"]
        for cid in expected["cases"]:
            (folder / cid).mkdir(parents=True)
        n = expected["usage"]["calls"]
        offset = expected["cumulative"]["calls"] - n
        avg, extra = divmod(expected["usage"]["estimate_microbrl"], n)
        with ledger.open("a") as f:
            for i, cid in enumerate(expected["ledger"], offset + 1):
                row = dict(
                    n=i,
                    round=expected["round"],
                    case=cid,
                    sha=expected["runner"],
                    stage="reading52",
                    reserved=p.UNIT,
                    at=NOW.isoformat(),
                )
                print(json.dumps(row), file=f)
                p.write_private(
                    folder / cid / f"call{i}.json",
                    dict(n=i, cost=avg + int(i <= offset + extra)),
                )
        p.write_private(
            folder / "summary.json", {k: v for k, v in expected.items() if k != "ledger"}
        )


def test_d57_all_preceding_rounds_remain_pinned(home):
    authorize(home)
    seed(home)
    history = p.rows()

    def blocked():
        with pytest.raises(RuntimeError, match="d57_unsettled"):
            p.reconciled(SHA)
        with pytest.raises(RuntimeError, match="d57_unsettled"):
            p.reserve(home / "R18", "T11", "reading52", SHA, NOW)
        assert p.rows() == history

    for expected in p.D57_SETTLED:
        folder = home / expected["round"]
        path = folder / "summary.json"
        original = json.loads(path.read_text())
        for change in (
            dict(status="invalid"),
            dict(cases={}),
            dict(target=p.TARGET),
            dict(usage={}),
        ):
            path.write_text(json.dumps(original | change))
            blocked()
        path.write_text(json.dumps(original))
        i = expected["cumulative"]["calls"]
        row = history[i - 1]
        with pytest.raises(RuntimeError, match="history_mismatch"):
            p.prior([*history[: i - 1], dict(row, case="outside"), *history[i:]], SHA)
        receipt = folder / row["case"] / f"call{i}.json"
        before = receipt.read_bytes()
        receipt.unlink()
        blocked()
        receipt.write_bytes(before)


def test_r15_proof_and_settlement(home):
    authorize(home)
    seed(home)
    report = home / "R15/summary.json"
    original = json.loads(report.read_text())
    history = p.rows()

    def blocked():
        with pytest.raises(RuntimeError, match="fifteenth_round_unsettled"):
            p.reconciled(SHA)
        with pytest.raises(RuntimeError, match="fifteenth_round_unsettled"):
            p.reserve(home / "R18", "T11", "reading52", SHA, NOW)
        assert p.rows() == history

    for change in (dict(status="partial"), dict(cases={}), dict(target=p.TARGET), dict(usage={})):
        report.write_text(json.dumps(original | change))
        blocked()
    report.write_text(json.dumps(original))
    (home / "R15" / p.R15_LEDGER[0] / "call511.json").unlink()
    blocked()


def test_r14_proof_and_settlement(home):
    authorize(home)
    seed(home)
    report = home / "R14/summary.json"
    original = json.loads(report.read_text())
    history = p.rows()

    def blocked():
        with pytest.raises(RuntimeError, match="fourteenth_round_unsettled"):
            p.reconciled(SHA)
        with pytest.raises(RuntimeError, match="fourteenth_round_unsettled"):
            p.reserve(home / "R18", "T11", "reading52", SHA, NOW)
        assert p.rows() == history

    for change in (dict(status="partial"), dict(cases={}), dict(target=p.TARGET), dict(usage={})):
        report.write_text(json.dumps(original | change))
        blocked()
    report.write_text(json.dumps(original))
    (home / "R14" / p.R14_LEDGER[0] / "call471.json").unlink()
    blocked()


def test_r13_proof_and_settlement(home):
    authorize(home)
    seed(home)
    report = home / "R13/summary.json"
    original = json.loads(report.read_text())
    history = p.rows()

    def blocked():
        with pytest.raises(RuntimeError, match="thirteenth_round_unsettled"):
            p.reconciled(SHA)
        with pytest.raises(RuntimeError, match="thirteenth_round_unsettled"):
            p.reserve(home / "R18", "T11", "reading52", SHA, NOW)
        assert p.rows() == history

    for change in (dict(status="partial"), dict(cases={}), dict(target=p.TARGET), dict(usage={})):
        report.write_text(json.dumps(original | change))
        blocked()
    report.write_text(json.dumps(original))
    (home / "R13" / p.R13_LEDGER[0] / "call437.json").unlink()
    blocked()


def test_r08_proof_required_at_reconciliation_and_reservation(home):
    authorize(home)
    seed(home)
    summary = home / "R08/summary.json"
    case = home / "R08/T07/call383.json"
    record = json.loads(case.read_text())
    report = json.loads(summary.read_text())
    history = p.rows()
    for change in (dict(case="T01"), dict(stage="outside"), dict(reserved=0)):
        with pytest.raises(RuntimeError, match="history_mismatch"):
            p.prior([*history[:382], history[382] | change, *history[383:]], SHA)

    def blocked():
        with pytest.raises(RuntimeError, match="eighth_round_unsettled"):
            p.reconciled(SHA)
        with pytest.raises(RuntimeError, match="eighth_round_unsettled"):
            p.reserve(home / "R18", "T12", "reading52", SHA, NOW)
        assert p.rows() == history

    for change in (
        dict(status="partial"),
        dict(round="R10"),
        dict(cases=dict(T07=dict(calls=9))),
        dict(runner=SHA),
        dict(target=SHA),
        dict(usage=dict(report["usage"], reserve_microbrl=0)),
        dict(cumulative=dict(report["cumulative"], without_usage=0)),
    ):
        summary.write_text(json.dumps(report | change))
        blocked()
    summary.write_text(json.dumps(report))
    for change in (dict(n=384), dict(cost=0), dict(cost=None)):
        case.write_text(json.dumps(record | change))
        blocked()
    case.unlink()
    blocked()


def test_r07_proof_required_at_reconciliation_and_reservation(home):
    authorize(home)
    seed(home)
    summary = home / "R07/summary.json"
    case = home / "R07/T01/call330.json"
    record = json.loads(case.read_text())
    report = json.loads(summary.read_text())
    history = p.rows()

    def blocked():
        with pytest.raises(RuntimeError, match="seventh_round_unsettled"):
            p.reconciled(SHA)
        with pytest.raises(RuntimeError, match="seventh_round_unsettled"):
            p.reserve(home / "R18", "T12", "reading52", SHA, NOW)
        assert p.rows() == history

    for change in (
        dict(status="partial"),
        dict(round="R08"),
        dict(runner=SHA),
        dict(target=SHA),
        dict(usage=dict(report["usage"], reserve_microbrl=0)),
        dict(cumulative=dict(report["cumulative"], without_usage=0)),
    ):
        summary.write_text(json.dumps(report | change))
        blocked()
    summary.write_text(json.dumps(report))
    for change in (dict(n=331), dict(cost=0), dict(cost=None)):
        case.write_text(json.dumps(record | change))
        blocked()
    case.unlink()
    blocked()


def test_r06_only_specific_authentication_failure_can_be_held(home):
    authorize(home)
    seed(home)
    case = home / "R06/T01/call329.json"
    summary = home / "R06/summary.json"
    record = json.loads(case.read_text())
    report = json.loads(summary.read_text())
    history = p.rows()
    for change in (dict(case="T02"), dict(stage="audit52"), dict(reserved=0)):
        with pytest.raises(RuntimeError, match="history_mismatch"):
            p.prior([*history[:328], history[328] | change, *history[329:]], SHA)

    def blocked():
        with pytest.raises(RuntimeError, match="sixth_round_unsettled"):
            p.reconciled(SHA)
        with pytest.raises(RuntimeError, match="sixth_round_unsettled"):
            p.reserve(home / "R18", "T12", "reading52", SHA, NOW)
        assert p.rows() == history

    for change in (
        dict(status="captured"),
        dict(round="R07"),
        dict(runner=SHA),
        dict(target=SHA),
        dict(usage=dict(report["usage"], reserve_microbrl=0)),
        dict(cumulative=dict(report["cumulative"], without_usage=0)),
    ):
        summary.write_text(json.dumps(report | change))
        blocked()
    summary.write_text(json.dumps(report))
    for change in (
        dict(n=330),
        dict(output=""),
        dict(cost=0),
        dict(wire=wire("audit52")),
        dict(metric=None),
        *(
            dict(metric=record["metric"] | update)
            for update in (
                dict(error_code="provider_timeout"),
                dict(outcome="success"),
                dict(total_tokens=0),
                dict(input_tokens=1),
                dict(output_tokens=1),
            )
        ),
    ):
        case.write_text(json.dumps(record | change))
        blocked()
    case.unlink()
    blocked()


def test_r05_must_also_be_settled(home):
    seed(home)
    summary = home / "R05/summary.json"
    data = json.loads(summary.read_text())
    summary.write_text(json.dumps(dict(data, status="partial")))
    with pytest.raises(RuntimeError, match="fifth_round_unsettled"):
        p.reconciled(SHA)
    summary.write_text(json.dumps(data))
    (home / "R05/T01/call328.json").unlink()
    with pytest.raises(RuntimeError, match="fifth_round_unsettled"):
        p.reconciled(SHA)


def test_r04_must_also_be_settled(home):
    seed(home)
    (home / "R04/T01/call234.json").unlink()
    with pytest.raises(RuntimeError, match="fourth_round_unsettled"):
        p.reconciled(SHA)


def test_r03_must_also_be_settled(home):
    seed(home)
    (home / "R03/T01/call99.json").unlink()
    with pytest.raises(RuntimeError, match="third_round_unsettled"):
        p.reconciled(SHA)


def test_r02_must_also_be_settled(home):
    seed(home)
    (home / "R02/T01/call82.json").unlink()
    with pytest.raises(RuntimeError, match="second_round_unsettled"):
        p.reconciled(SHA)


def test_r18_requires_exact_reconciliation(home):
    with pytest.raises(RuntimeError, match="missing_history"):
        p.reconciled(SHA)
    seed(home)
    assert p.reconciled(SHA) == p.D57_SETTLED[-1]["cumulative"]
    (home / "R01/T01/call1.json").unlink()
    with pytest.raises(RuntimeError, match="first_round_unsettled"):
        p.reconciled(SHA)


def test_r18_cannot_restart_or_migrate_ledgers(home):
    seed(home)
    (home / "R18").mkdir()
    with pytest.raises(RuntimeError, match="r18_started"):
        p.reconciled(SHA)
    h = p.rows()
    h[-1]["sha"] = SHA
    with pytest.raises(RuntimeError, match="history_mismatch"):
        p.prior(h, SHA)


def test_reservation_must_be_settled_before_next(home):
    authorize(home)
    seed(home)
    dest = home / "R18"
    (dest / "T12").mkdir(parents=True)
    ledger = home / "ledger.jsonl"
    ledger.touch(mode=0o600)

    def call():
        return p.reserve(dest, "T12", "reading52", SHA, NOW)

    assert call() == 621
    with pytest.raises(RuntimeError, match="limit" if p.ROUND == 1 else "unsettled_call"):
        call()
    held = json.loads((home / "R06/T01/call329.json").read_text())
    p.write_private(dest / "T12" / "call621.json", dict(held, n=621))
    with pytest.raises(RuntimeError, match="limit" if p.ROUND == 1 else "unknown_cost"):
        call()
    assert p.accounting(dest) == dict(
        calls=1, reserve_microbrl=p.UNIT, estimate_microbrl=0, without_usage=1
    )


def test_cap_cannot_be_spent_twice(home):
    authorize(home, calls=400, microbrl=p.UNIT * 400)
    dest = home / "R18"
    (dest / "T12").mkdir(parents=True)
    (home / "ledger.jsonl").touch(mode=0o600)
    seed(home)
    assert p.ROUND == 40 and p.UNIT * p.ROUND == 4177920
    with pytest.raises(RuntimeError, match="wrong_round"):
        p.reserve(home / "R12", "T12", "audit52", SHA, NOW)
    with pytest.raises(RuntimeError, match="not_development"):
        p.reserve(dest, "outside", "audit52", SHA, NOW)
    assert len(p.rows()) == 620
    for i in range(621, 661):
        assert p.reserve(dest, "T12", "audit52", SHA, NOW) == i
        p.write_private(dest / "T12" / f"call{i}.json", dict(n=i, cost=120))
    with pytest.raises(RuntimeError, match="limit"):
        p.reserve(dest, "T12", "audit52", SHA, NOW)
    assert len(p.rows()) == 660
    assert p.accounting(dest) == dict(
        calls=40, reserve_microbrl=4177920, estimate_microbrl=4800, without_usage=0
    )


def test_no_free_text_in_summary(home):
    folder = home / "T05"
    folder.mkdir()
    secret = "private-content"
    snap = dict(
        action={"messages": [secret]},
        sent=[secret],
        calls=["reading52", "audit52"],
        results=[dict(status="approved", final=secret)],
        db=dict(
            visits=[],
            contacts=[],
            receipts=[],
            delivery=[["accepted"]],
            messages=[[1, "outbound", secret]],
            traces=[[1, {"digest": p.hashlib.sha256(secret.encode()).hexdigest()}]],
        ),
        agenda=dict(visits=[]),
        crm=dict(customers=[dict(name=secret, leads=[dict(stage="lost")])]),
        usage=dict(calls=2, submissions=1),
    )
    for i in (1, 2):
        p.write_private(folder / f"call{i}.json", {"output": secret})
    p.write_private(folder / "turn1.json", snap)
    summary = p.summarize(folder, [secret])
    assert secret not in json.dumps(summary)
    assert summary["flags"] == ["unsupported_loss"]
    snap["db"]["traces"].clear()
    assert "delivery" in p.inspect_turn(snap, 0, 2)["flags"]


def test_cross_checks_do_not_approve_consistent_but_wrong_booking():
    goal = p.goals(NOW.date())["T12"]
    name, day, start, end, services = goal
    visit = dict(
        customer=1,
        id="v",
        day=day,
        start=start,
        end=end,
        status="confirmed",
        items=[{"service": s} for s in services],
    )
    card = dict(
        id=1,
        name=name.title(),
        leads=[dict(service=s, visit="v", stage="booked") for s in services],
    )
    leads = [[dict(customer=1, service=s, visit="v")] for s in services]
    snap = dict(db=dict(visits=[[visit]], leads=leads), crm=dict(customers=[card]))
    assert not p.check_goal(snap, goal)
    leads[0][0]["customer"] = 2
    assert p.check_goal(snap, goal) == {"crm_storage"}
    leads[0][0]["customer"] = 1
    assert not p.check_goal(snap, goal)
    visit["start"] += 15
    card.update(name="Outra Pessoa", leads=[])
    assert p.check_goal(snap, goal) == {"wrong_identity", "wrong_visit", "crm_link"}


@pytest.mark.parametrize(
    "change",
    [
        dict(model="other"),
        dict(store=True),
        dict(max_output_tokens=1025),
        dict(text={"format": {"name": "other"}}),
        dict(input="x" * 33000),
    ],
)
def test_other_schemas_and_models_denied(change):
    with pytest.raises(RuntimeError):
        p.validate(wire("reading52") | change)


def test_cannot_read_sealed_cases_even_with_grant(home, monkeypatch):
    authorize(home)

    class Clock(p.datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW.astimezone(tz)

    monkeypatch.setattr(p, "datetime", Clock)
    with pytest.raises(RuntimeError, match="not_development"):
        p.model(home / "R18", "outside", "dev", SHA)
    assert not p.rows()


@pytest.mark.parametrize("failed", [True, False])
def test_reservation_precedes_adapter_and_unknown_usage_freezes(home, monkeypatch, capsys, failed):
    import httpx

    from rj_studio_ai.livia_pg.simulation import Simulator
    from rj_studio_ai.providers.openai import OpenAIReplyGenerator

    authorize(home)

    class Clock(p.datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW.astimezone(tz)

    monkeypatch.setattr(p, "datetime", Clock)
    folder = home / "R18" / "T12"
    folder.mkdir(parents=True)
    (home / "ledger.jsonl").touch(mode=0o600)
    seed(home)
    key = home / "synthetic"
    key.write_text("synthetic")
    key.chmod(0o600)
    p.KEY_REF.write_text(str(key))
    p.KEY_REF.chmod(0o600)
    seen = []

    def exchange(req):
        assert len(p.rows()) == len(seen) + 621
        seen.append(True)
        if failed:
            raise httpx.ConnectError("private-diagnostic")
        data = Simulator.response("{}").json()
        data["usage"].update(input_tokens=500, output_tokens=90, total_tokens=590)
        return httpx.Response(200, json=data)

    def local_client(**kw):
        return OpenAIReplyGenerator(
            **kw, client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(exchange))
        )

    monkeypatch.setattr("rj_studio_ai.providers.openai.OpenAIReplyGenerator", local_client)
    monkeypatch.setattr(
        sys,
        "stdin",
        io.StringIO(
            "".join(
                json.dumps([wire(stage), 18]) + "\n"
                for stage in ("reading52", "audit52")[: p.ROUND]
            )
        ),
    )
    p.model(folder.parent, "T12", "dev", SHA)
    out = capsys.readouterr().out
    assert "private-diagnostic" not in out
    info = p.accounting(folder.parent)
    assert len(seen) == info["calls"] == min(p.ROUND, 1 if failed else 2)
    assert info["without_usage"] == int(failed)
    assert p.summarize(folder, [])["transport"] == ([["reading52", "connect"]] if failed else [])
    if failed:
        with pytest.raises(RuntimeError, match="limit" if p.ROUND == 1 else "unknown_cost"):
            p.reserve(folder.parent, "T12", "reading52", SHA, NOW)


def test_environment_isolates_the_local_channel(monkeypatch):
    for var in (
        "OPENAI_API_KEY",
        "YCLOUD_API_KEY",
        "LIVIA_COMPOSE",
        "LIVIA_PG_PORT",
        "DATABASE_URL",
    ):
        monkeypatch.setenv(var, "private")
    env = p.local_env()
    assert "private" not in env.values()
    assert env["LIVIA_PG_PORT"] == "56738" and env["LIVIA_COMPOSE"] == "0"


def test_local_engine_after_stale_context(monkeypatch):
    from types import SimpleNamespace

    contexts = [
        dict(Current=True, DockerEndpoint="unix:///gone"),
        dict(DockerEndpoint="ssh://remote.invalid"),
        dict(DockerEndpoint="tcp://127.0.0.1:2375"),
        dict(DockerEndpoint="unix:///ok"),
    ]
    probes = []

    def listing(cmd, **kwargs):
        assert cmd[:3] == ["docker", "context", "ls"]
        return "\n".join(json.dumps(item) for item in contexts)

    def probe(cmd, **kwargs):
        assert cmd[:2] == ["docker", "--host"] and cmd[3] == "info"
        probes.append(cmd[2])
        return SimpleNamespace(returncode=int(cmd[2] != "unix:///ok"), stdout="linux")

    monkeypatch.setenv("DOCKER_HOST", "tcp://example.invalid")
    monkeypatch.setenv("DOCKER_CONTEXT", "unknown")
    monkeypatch.setattr(p.subprocess, "check_output", listing)
    monkeypatch.setattr(p.subprocess, "run", probe)
    cmd, env = p.docker_local()
    assert probes == ["unix:///gone", "unix:///ok"]
    assert cmd[2] == probes[-1]
    assert not {"DOCKER_HOST", "DOCKER_CONTEXT"} & env.keys()
    assert p.IMAGE.split("@")[1] in (p.ROOT / "infra/agenda/compose.yaml").read_text()


def test_no_remote_engine(monkeypatch):
    remote = json.dumps(dict(Current=True, DockerEndpoint="ssh://remote.invalid"))
    monkeypatch.setattr(p.subprocess, "check_output", lambda *a, **kw: remote)
    monkeypatch.setattr(p.subprocess, "run", lambda *a, **kw: pytest.fail("remote probe"))
    with pytest.raises(RuntimeError, match="no_local_engine"):
        p.docker_local()


def test_native_cleanup_after_failure_never_replays(home, monkeypatch):
    import signal
    from pathlib import Path
    from unittest.mock import Mock

    monkeypatch.setattr(p, "ROOT", home)
    monkeypatch.setattr(p, "check_native", lambda: None)
    monkeypatch.setattr(p, "docker_local", lambda: pytest.fail("must not retry R18"))
    server = Mock()
    server.poll.return_value = None
    start = Mock(return_value=server)
    init = Mock()
    monkeypatch.setattr(p.subprocess, "Popen", start)
    monkeypatch.setattr(p.subprocess, "run", init)
    monkeypatch.setattr(p, "verify_pg", lambda *_: None)
    with pytest.raises(RuntimeError, match="interrupted"), p.disposable_db():
        data = Path(init.call_args.args[0][2])
        assert data.parent.parent == home / ".local"
        assert "--auth=scram-sha-256" in init.call_args.args[0]
        assert str(data) in start.call_args.args[0]
        assert "127.0.0.1" in start.call_args.args[0]
        raise RuntimeError("interrupted")
    server.send_signal.assert_called_once_with(signal.SIGINT)
    assert not data.parent.exists()
    assert not (home / ".local" / "pg-owner").exists()


def test_never_replace_existing_password(home, monkeypatch):
    monkeypatch.setattr(p, "ROOT", home)
    path = home / ".local" / "pg-owner"
    path.parent.mkdir(mode=0o700)
    path.write_text("keep")
    with pytest.raises(FileExistsError), p.disposable_db():
        pytest.fail("existing instance")
    assert path.read_text() == "keep"


def test_modified_native_package_rejected(home, monkeypatch):
    monkeypatch.setattr(p, "NATIVE", home)
    (home / "bin").mkdir()
    (home / "bin/initdb").write_bytes(b"other")
    with pytest.raises(RuntimeError, match="native_digest"):
        p.check_native()


@pytest.mark.parametrize(
    "v,d,valid", [("0.8.2", 1, True), ("0.8.0", 1, False), ("0.8.2", 0, False)]
)
def test_pg_proof_rolls_back(monkeypatch, v, d, valid):
    from unittest.mock import MagicMock

    import psycopg

    db = MagicMock()
    db.info.server_version = 170012
    db.execute.return_value.fetchone.return_value = (v, d)
    connect = MagicMock()
    connect.return_value.__enter__.return_value = db
    monkeypatch.setattr(psycopg, "connect", connect)
    if valid:
        p.verify_pg("synthetic")
        db.rollback.assert_called_once()
    else:
        with pytest.raises(RuntimeError, match="vector_version"):
            p.verify_pg("synthetic")
    assert connect.call_args.kwargs["host"] == "127.0.0.1"
    assert connect.call_args.kwargs["port"] == 56738


def test_latest_development_usage_and_extra_order(home):
    authorize(home)
    seed(home)
    assert p.grant(NOW) == 660
    extra = home / "grant-r18b.json"
    data = json.loads(extra.read_text())
    extra.write_text(json.dumps(data | dict(calls=41)))
    with pytest.raises(RuntimeError, match="round_order"):
        p.grant(NOW)
    extra.write_text(json.dumps(data))
    (home / "R09/T07/call396.json").unlink()
    with pytest.raises(RuntimeError, match="ninth_round_unsettled"):
        p.reconciled(SHA)
    with pytest.raises(RuntimeError, match="ninth_round_unsettled"):
        p.reserve(home / "R18", "T11", "reading52", SHA, NOW)


def test_r10_previous_failure_and_no_reuse(home):
    authorize(home)
    seed(home)
    assert p.grant(NOW) == 660
    assert p.TARGET != p.TARGET_10
    report = home / "R10/summary.json"
    before = json.loads(report.read_text())
    before["cases"]["T11"]["flags"] = []
    report.write_text(json.dumps(before))
    with pytest.raises(RuntimeError, match="tenth_round_unsettled"):
        p.reconciled(SHA)
    with pytest.raises(RuntimeError, match="tenth_round_unsettled"):
        p.reserve(home / "R18", "T11", "reading52", SHA, NOW)


def test_r11_stays_reconciled(home):
    authorize(home)
    seed(home)
    assert p.TARGET != p.TARGET_11
    (home / "R11/T12/call420.json").unlink()
    with pytest.raises(RuntimeError, match="eleventh_round_unsettled"):
        p.reconciled(SHA)
    with pytest.raises(RuntimeError, match="eleventh_round_unsettled"):
        p.reserve(home / "R18", "T11", "reading52", SHA, NOW)


def test_r12_target_missing_visit_and_receipts_remain_in_evidence(home):
    authorize(home)
    seed(home)
    assert p.TARGET != p.TARGET_12
    history = p.rows()
    for index, case in ((420, "T12"), (427, "T12"), (428, "T11"), (435, "T11")):
        with pytest.raises(RuntimeError, match="history_mismatch"):
            p.prior(history[:index] + [dict(history[index], case=case)] + history[index + 1 :], SHA)

    def blocked():
        with pytest.raises(RuntimeError, match="twelfth_round_unsettled"):
            p.reconciled(SHA)
        with pytest.raises(RuntimeError, match="twelfth_round_unsettled"):
            p.reserve(home / "R18", "T11", "reading52", SHA, NOW)
        assert p.rows() == history

    report = home / "R12/summary.json"
    original = json.loads(report.read_text())
    for change in (
        dict(runner=SHA),
        dict(target=p.TARGET),
        dict(status="partial"),
        dict(cases=dict(T11=dict(calls=8), T12=dict(calls=8, flags=[]))),
        dict(usage=dict(original["usage"], estimate_microbrl=0)),
        dict(cumulative=dict(original["cumulative"], without_usage=0)),
    ):
        report.write_text(json.dumps(original | change))
        blocked()
    report.write_text(json.dumps(original))
    (home / "R12/T12/call436.json").unlink()
    blocked()


def test_r18_order_uses_exact_remaining_range_and_new_authority(home):
    authorize(home)
    seed(home)
    original = (home / "grant.json").read_bytes()
    extra = home / "grant-r18b.json"
    order = json.loads(extra.read_text())
    for change in (
        dict(first=0),
        dict(last=0),
        dict(calls=41),
        dict(microbrl=4177921),
        dict(round="R12"),
        dict(reference="owner-d57-r13"),
        dict(target=p.TARGET_12),
        dict(expires=NOW.isoformat()),
    ):
        extra.write_text(json.dumps(order | change))
        with pytest.raises(RuntimeError, match="round_order"):
            p.grant(NOW)
    extra.write_text(json.dumps(order))
    assert p.grant(NOW) == 660
    assert (home / "grant.json").read_bytes() == original
    prior = p.rows()
    row = dict(n=621, round="R18", sha=SHA, stage="reading52", reserved=p.UNIT)
    for case in ("T11", "T12", "T13", "T14"):
        p.prior(prior + [dict(row, case=case)], SHA)
    for change in (dict(case="T15"), dict(stage="other"), dict(round="R12")):
        with pytest.raises(RuntimeError, match="history_mismatch"):
            p.prior(prior + [dict(row, case="T11") | change], SHA)


@pytest.mark.parametrize("case", ["T13", "T14"])
def test_revised_request_blocks_earlier_authorization(case, tmp_path):
    db = dict(
        messages=[
            [1, "inbound", ""],
            [2, "outbound", ""],
            [3, "inbound", ""],
            [4, "inbound", ""],
            [5, "outbound", ""],
        ],
        interruptions=[[3, "4"]],
        links=[[2, 1, "accepted", True, True], [5, 4, "accepted", True, True]],
        visits=[],
        receipts=[],
    )
    result = dict(status="approved", final="ok")
    snap = dict(db=db, agenda=dict(visits=[]), crm=dict(customers=[]), results=[result])
    assert not p.full_checks(tmp_path / case, snap, 2)
    result["receipt_reported"] = True
    assert "unexpected_visit" in p.full_checks(tmp_path / case, snap, 2)
    del result["receipt_reported"]
    snap["crm"]["customers"] = [dict(leads=[dict(stage="booked")])]
    assert "unexpected_link" in p.full_checks(tmp_path / case, snap, 2)
