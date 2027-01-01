"""Operator commands for a separate, private workstation. Never installed as a server task."""

import hashlib
import json
import os
import secrets
from contextlib import closing
from pathlib import Path
from typing import Literal

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from jwt.algorithms import OKPAlgorithm
from nacl.signing import SigningKey
from pydantic import Field

from rj_studio_ai.livia_pg import cluster
from rj_studio_ai.livia_pg.identity import Form, Key

from . import activation, authority, command, operations, recovery, reversal, transition
from .archive_data import check, durable
from .storage import directory, private


class Plan(Form):
    installation: transition.Digest
    endpoint: str = Field(pattern=r"^https://[a-z0-9][a-z0-9.-]+\.[a-z]{2,}/v7$", max_length=260)
    global_microbrl: int = Field(gt=0, le=10_000_000_000_000)


class Trust(Plan):
    public: transition.Digest
    operator: transition.Digest
    transfer: transition.Digest


class Approval(operations.Order):
    channel: Key
    epoch: Key
    policy: transition.Digest
    revision: int = Field(ge=0)


class Pause(operations.Account):
    epoch: Key


class Return(reversal.Review):
    operation: Literal["retire"]
    evidence: transition.Digest


class Decision(operations.Account):
    ticket: transition.Digest
    state: transition.Digest
    evidence: transition.Digest
    command: Key
    operation: Literal["preview", "released", "reverted"]


def generate(plan, target):
    check(target.is_absolute() and target == target.resolve() and not os.path.lexists(target))
    check(not any((d / ".git").exists() for d in target.parents))
    directory(target.parent)
    operator = SigningKey.generate()
    transfer = SigningKey.generate()
    signer = Ed25519PrivateKey.generate()
    public = signer.public_key().public_bytes_raw().hex()
    runtime = secrets.token_hex(32)
    trust = Trust(
        **plan.model_dump(),
        public=public,
        operator=operator.verify_key.encode().hex(),
        transfer=transfer.verify_key.encode().hex(),
    )
    target.mkdir(mode=0o700)
    station, server, worker = [target / d for d in ("station", "server", "worker")]
    for folder in (station, server, worker):
        folder.mkdir(mode=0o700)
    # Only these files travel to the respective destination.
    durable(station / "operator.key", operator.encode())
    durable(station / "migration.key", transfer.encode())
    command.export(station / "trust.json", trust.model_dump())
    command.export(
        server / "authority.json",
        dict(
            endpoint=plan.endpoint,
            public=public,
            runtime=runtime,
            global_microbrl=plan.global_microbrl,
        ),
    )
    durable(server / "transition.pub", trust.transfer.encode("ascii"))
    command.export(
        worker / "secrets.json",
        dict(
            INSTANCE=trust.installation,
            RUNTIME_KEY=runtime,
            GLOBAL_MICROBRL=str(trust.global_microbrl),
            OPERATOR_PUBLIC=trust.operator,
            SIGNING_JWK=OKPAlgorithm.to_jwk(signer),
        ),
    )
    return {"generated": True, "published": False}


def seal(trust, seed, req, decision, evidence):
    check(public_id(seed) == trust.transfer)
    check(hashlib.sha256(evidence).hexdigest() == decision.evidence)
    check(req.installation == decision.installation == trust.installation)
    check(
        (req.command, req.state, req.ticket) == (decision.command, decision.state, decision.ticket)
    )
    return transition.sign(
        seed,
        req,
        instance=trust.installation,
        tenant=decision.tenant,
        operation=decision.operation,
        evidence=decision.evidence,
    )


def public_id(seed):
    return SigningKey(seed).verify_key.encode().hex()


def approve(operator, trust, order, packet):
    check(order.installation == trust.installation == operator.instance)
    grant = order.model_dump(exclude={"installation", "revision"})
    check(
        authority.canonical(packet)
        == authority.canonical(dict(installation=order.installation, grant=grant))
    )
    check(order.cap <= trust.global_microbrl)
    result = activation.authorize(operator, packet, revision=order.revision)
    check(result == {"revision": order.revision + 1})
    return {"approved": True, "revision": result["revision"]}


def options():
    parser = command.Parser(
        prog="tribel.station", description="Estação independente de autorização"
    )
    sub = parser.add_subparsers(dest="task", required=True)
    create = sub.add_parser("generate", help="Preparar arquivos locais separados sem publicar")
    create.add_argument("--plan", type=Path, required=True)
    create.add_argument("--target", type=Path, required=True)
    for task in ("status", "pause", "approve", "resolve", "sign-cut", "sign-return"):
        p = sub.add_parser(task)
        p.add_argument("--station", type=Path, required=True)
        p.add_argument("--form", type=Path, required=True)
        if task in ("status", "sign-cut", "sign-return"):
            p.add_argument("--out", type=Path, required=True)
        if task in ("approve", "sign-cut", "sign-return"):
            p.add_argument("--request", type=Path, required=True)
        if task in ("resolve", "sign-cut", "sign-return"):
            p.add_argument("--evidence", type=Path, required=True)
    return parser


def execute(args):
    check(os.getenv("TRIBEL_PACKAGED") != "1" and not os.path.lexists(cluster.ROOT / "pg-owner"))
    if args.task == "generate":
        return generate(Plan.model_validate_json(private(args.plan)), args.target)
    folder = args.station
    directory(folder)
    check(folder.is_absolute() and folder.resolve() == folder)
    trust = Trust.model_validate_json(private(folder / "trust.json"))
    schema = {
        "status": operations.Account,
        "pause": Pause,
        "approve": Approval,
        "resolve": recovery.Resolution,
        "sign-cut": Decision,
        "sign-return": Return,
    }[args.task]
    form = schema.model_validate_json(private(args.form))
    check(form.installation == trust.installation)
    if args.task == "sign-return":
        request = reversal.Review.model_validate_json(private(args.request))
        expected = reversal.Review.model_validate(
            form.model_dump(exclude={"evidence", "operation"})
        )
        evidence = private(args.evidence)
        check(request.operator == trust.transfer)
        check(hashlib.sha256(evidence).hexdigest() == form.evidence)
        result = reversal.approve(private(folder / "migration.key"), request, expected, evidence)
        return command.export(args.out, result.model_dump())
    if args.task == "sign-cut":
        request = transition.Request.model_validate_json(private(args.request))
        result = seal(
            trust, private(folder / "migration.key"), request, form, private(args.evidence)
        )
        return command.export(args.out, result.model_dump())
    key = private(folder / "operator.key")
    check(public_id(key) == trust.operator)
    with closing(
        authority.Operator(trust.installation, trust.endpoint, trust.public, key)
    ) as operator:
        if args.task == "status":
            result = operator.command(form.tenant, "status")
            return command.export(args.out, dict(form.model_dump(), **result))
        if args.task == "approve":
            return approve(operator, trust, form, json.loads(private(args.request)))
        if args.task == "resolve":
            check(hashlib.sha256(private(args.evidence)).hexdigest() == form.evidence)
            recovery.sign(operator, form)
            return {"approved": True}
        if args.task == "pause":
            operator.command(form.tenant, "pause", epoch=form.epoch)
            check(not operator.command(form.tenant, "status")["active"])
            return {"paused": True}
    raise ValueError


if __name__ == "__main__":
    raise SystemExit(command.run(options(), execute))
