"""Only ephemeral test keys, loopback PostgreSQL and an in-process HTTP fixture."""

import hashlib
import json
import os
import secrets

import pytest

pytest.importorskip("psycopg")
from jwt.algorithms import OKPAlgorithm
from test_tribel_dispatch import incoming, turn
from tribel_lab import authority, custody_reports, isolated, line_fixture, signed_business, switch  # noqa: F401

from rj_studio_ai.livia_pg import cluster
from rj_studio_ai.tribel import activation, command, station
from rj_studio_ai.tribel import authority as ledger
from rj_studio_ai.tribel.archive_data import durable
from rj_studio_ai.tribel.storage import private

pytestmark = isolated


def local(*args):
    return command.execute(command.parser().parse_args(list(map(str, args))))


def operator(*args):
    return station.execute(station.options().parse_args(list(map(str, args))))


def read(path):
    return json.loads(private(path))


def test_new_credentials_are_split_by_recipient_and_cannot_be_generated_in_production(
    tmp_path, monkeypatch
):
    form = tmp_path / "plan"
    dest = tmp_path / "private"
    plan = station.Plan(
        installation=secrets.token_hex(32),
        global_microbrl=120000,
        endpoint="https://ledger.tribel.test/v7",
    )
    command.export(form, plan.model_dump())
    args = ["generate", "--plan", form, "--target", dest]
    with pytest.raises(ValueError):
        operator(*args)
    monkeypatch.setattr(cluster, "ROOT", tmp_path / "separate")
    assert operator(*args) == dict(generated=True, published=False)
    with pytest.raises(ValueError):
        operator(*args)
    operator_folder = dest / "station"
    data = read(operator_folder / "trust.json")
    signature = private(operator_folder / "operator.key")
    migration = private(operator_folder / "migration.key")
    assert station.public_id(signature) == data["operator"] != data["transfer"]
    assert station.public_id(migration) == data["transfer"] != data["public"]
    worker = read(dest / "worker" / "secrets.json")
    host = read(dest / "server" / "authority.json")
    assert set(host) == {"public", "runtime", "endpoint", "global_microbrl"}
    assert host["runtime"] == worker["RUNTIME_KEY"] and host["public"] == data["public"]
    assert (
        worker["INSTANCE"] == data["installation"] and worker["OPERATOR_PUBLIC"] == data["operator"]
    )
    reply = OKPAlgorithm.from_jwk(worker["SIGNING_JWK"])
    assert reply.public_key().public_bytes_raw().hex() == data["public"]
    assert private(dest / "server" / "transition.pub").decode() == data["transfer"]
    for dirname in ("server", "worker"):
        for path in (dest / dirname).iterdir():
            for value in (signature, migration):
                assert value not in private(path) and value.hex().encode() not in private(path)
    monkeypatch.setenv("TRIBEL_PACKAGED", "1")
    with pytest.raises(ValueError):
        operator("generate", "--plan", form, "--target", tmp_path / "other")


@pytest.mark.skipif(os.getenv("LIVIA_WORKER_TEST") != "1", reason="workerd")
def test_operator_and_server_files_through_real_local_ledger(line, tmp_path, monkeypatch):
    tenant, user, _ = signed_business(line)
    store = line.store
    account = dict(tenant=tenant, installation=store.instance)
    scope = tmp_path / "scope"
    command.export(scope, account)
    work = tmp_path / "separate"
    work.mkdir(mode=0o700)
    with (
        authority(store.instance) as lab,
        activation.Run(store, lab.runtime, client=line.client) as run,
    ):
        switch(line, user)
        order = account | dict(
            cap=100000, calls=20, sends=10, expires_ms=activation.now_ms() + 300000
        )
        requested = tmp_path / "requested"
        intent = tmp_path / "intent"
        command.export(intent, order)
        common = ("--root", store.root)
        args = (*common, "grant-request", "--form", intent, "--out", requested)
        with pytest.raises(activation.Blocked, match="custody"):
            local(*args)
        with store.control() as db:
            custody_reports(store, db)
        assert local(*args) == {"saved": True}
        request = read(requested)
        assert set(request) == {"installation", "grant"}
        trust = station.Trust(
            installation=store.instance,
            endpoint=lab.runtime.url,
            global_microbrl=lab.runtime.global_limit,
            public=lab.runtime.public.encode().hex(),
            operator=lab.operator._key.verify_key.encode().hex(),
            transfer=secrets.token_hex(32),
        )
        command.export(work / "trust.json", trust.model_dump())
        durable(work / "operator.key", lab.operator._key.encode())
        config = tmp_path / "authority"
        command.export(
            config,
            dict(
                runtime=lab.runtime._secret.decode(),
                endpoint=trust.endpoint,
                global_microbrl=trust.global_microbrl,
                public=trust.public,
            ),
        )
        r = ledger.Runtime.__init__
        op = ledger.Operator.__init__
        monkeypatch.setattr(
            ledger.Runtime, "__init__", lambda self, *a: r(self, *a, transport=lab.transport)
        )
        monkeypatch.setattr(
            ledger.Operator, "__init__", lambda self, *a: op(self, *a, transport=lab.transport)
        )
        params = ("--station", work)
        srv = ("--authority", config)
        monkeypatch.setattr(cluster, "ROOT", work)
        status = tmp_path / "result"
        assert operator("status", *params, "--form", scope, "--out", status) == {"saved": True}
        state = read(status)
        assert not state["active"] and state["revision"] == 0
        proof = order | request["grant"] | dict(revision=state["revision"])
        changed = tmp_path / "other"
        command.export(changed, proof | dict(calls=100))
        with pytest.raises(ValueError):
            operator("approve", *params, "--form", changed, "--request", requested)
        final = tmp_path / "grant"
        command.export(final, proof)
        assert operator("approve", *params, "--form", final, "--request", requested) == dict(
            approved=True, revision=1
        )
        with pytest.raises(activation.Blocked):
            operator("approve", *params, "--form", final, "--request", requested)
        assert run.activate(tenant)
        model, engine = turn(line, run)
        model.actions.append(("plan7", "timeout"))
        assert incoming(line, tenant, engine, "Olá") == "paused"
        assert run.flush_revocations() == 1
        pending = tmp_path / "pending"
        assert local(*common, "pending", *srv, "--form", scope, "--out", pending) == {"saved": True}
        (attempt,) = read(pending)["attempts"]
        witness = tmp_path / "proof"
        durable(witness, secrets.token_bytes(32))
        form = tmp_path / "review"
        command.export(
            form,
            account
            | dict(
                id=attempt["id"],
                kind="model",
                wire=attempt["wire"],
                cost=1234,
                outcome="consumed",
                evidence=hashlib.sha256(private(witness)).hexdigest(),
            ),
        )
        assert local(*common, "stage-effect", *srv, "--form", form) == dict(staged=True)
        with pytest.raises(ValueError):
            operator("resolve", *params, "--form", form, "--evidence", changed)
        assert operator("resolve", *params, "--form", form, "--evidence", witness) == dict(
            approved=True
        )
        assert local(*common, "apply-effect", *srv, "--form", form) == dict(reconciled=True)
        assert lab.runtime.command(tenant, "status")["committed"] == 1234
        assert not line.sent and line.web.request("channel", user)["state"] == "paused"


def test_personal_release_confirmation_is_bound_to_the_observed_source_and_prior_preview(
    tmp_path, monkeypatch
):
    from rj_studio_ai.tribel import transition

    monkeypatch.setattr(cluster, "ROOT", tmp_path / "offline")
    root = tmp_path / "keys"
    plan = tmp_path / "plan"
    instance = secrets.token_hex(32)
    command.export(
        plan,
        dict(
            installation=instance, endpoint="https://ledger.tribel.test/v7", global_microbrl=100000
        ),
    )
    operator("generate", "--plan", plan, "--target", root)
    key = (root / "server" / "transition.pub").read_text()
    now = int(station.time.time())
    observed = dict(
        command=secrets.token_hex(16),
        ticket=secrets.token_hex(32),
        revision="7" * 40,
        files=secrets.token_hex(32),
        anchor=secrets.token_hex(32),
        observed=now,
    )
    req = dict(
        baseline=transition.Observation(**observed).seal(),
        prior="preview",
        operator=key,
        issued=now - 1,
        operation="released",
        installation=instance,
        tenant=secrets.token_hex(16),
        state=secrets.token_hex(32),
        **{k: observed[k] for k in ("command", "ticket", "files")},
    )
    report, tmp, transfer = tmp_path / "measured", tmp_path / "req", tmp_path / "origin"
    command.export(
        report, dict(proof=req["ticket"], tenant=req["tenant"], counts={"visits": 2}, used=120000)
    )
    req["report"] = hashlib.sha256(private(report)).hexdigest()
    command.export(tmp, req)
    command.export(transfer, observed)
    approval = dict(
        previous_writer_retired=True,
        source_offline=True,
        origin_revision=observed["revision"],
        origin_evidence=hashlib.sha256(private(transfer)).hexdigest(),
        evidence=hashlib.sha256(private(report)).hexdigest(),
        **{
            k: req[k] for k in ("command", "ticket", "tenant", "state", "installation", "operation")
        },
    )
    signed = tmp_path / "signed"
    args = (
        "sign-cut",
        "--station",
        root / "station",
        "--request",
        tmp,
        "--evidence",
        report,
        "--out",
        signed,
    )
    for i, changes in enumerate(
        (
            dict(previous_writer_retired=False),
            dict(source_offline=False),
            dict(origin_revision="2" * 40),
            dict(origin_evidence="f" * 64),
            dict(),
        )
    ):
        path = tmp_path / ("check" + str(i))
        command.export(path, approval | changes)
        with pytest.raises(ValueError):
            extra = ("--origin-check", transfer) if changes else ()
            operator(*args, "--form", path, *extra)
        assert not signed.exists()
    operator(*args, "--form", path, "--origin-check", transfer)
    assert read(signed)["retired"] and read(signed)["source"] == observed
