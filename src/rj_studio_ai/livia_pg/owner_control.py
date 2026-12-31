"""Private host tooling. No start, send, inference, renewal or automatic deployment."""

import argparse
import json
import os
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from rj_studio_ai.waha_monthly_budget import VerifiedBudgetClock, period
from rj_studio_ai.ycloud_live import YCloudWitness, channel_scope

from . import gateway, owner_session, pilot


def write_new(path, value):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        f.write(value)
        f.flush()
        os.fsync(f.fileno())


def private_directory(folder):
    if (
        folder.is_symlink()
        or not folder.is_dir()
        or folder.stat().st_uid != os.getuid()
        or folder.stat().st_mode & 0o077
    ):
        raise PermissionError()


def run(
    action,
    root,
    approvals,
    *,
    verified=False,
    minutes=None,
    calls=None,
    sends=None,
    microbrl=None,
    operator_replies=False,
    guest=None,
    clock=None,
):
    if (operator_replies or guest is not None) and action != "window":
        raise ValueError()
    private_directory(root)
    private_directory(approvals)
    (path,) = root.glob("*/channel.json")
    s = gateway._settings(path.parent)
    scope = sha256(
        json.dumps(
            channel_scope(s, path.parent.name), sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()
    audience = pilot.approval(s, scope)
    receipt = approvals / (audience + ".owner.json")
    if action == "stop" and owner_session.personal(s):
        # Local first. Loss of internet must not preserve local permission.
        receipt.unlink(missing_ok=True)
    witness = YCloudWitness(s)
    remote = witness.command("status")
    policy = remote.get("policy") or {}
    if (
        not gateway._valid(s)
        or not s.audience_epoch
        or not s.ledger_owner
        or tuple(s.ycloud_participants) != (s.ledger_owner,)
        or not pilot.matches(s, scope, remote)
        or policy.get("scope") != scope
    ):
        raise ValueError()
    if action == "status":
        print(
            json.dumps(
                dict(
                    active=remote.get("active"),
                    purpose_version=remote.get("purpose_version"),
                    owner_version=remote.get("owner_version"),
                    owner_replies_version=remote.get("owner_replies_version"),
                    operator_replies=(remote.get("owner_session") or {}).get("operator_replies")
                    is True,
                    general=s.general_inbound,
                    isolated=bool(s.owner_persona),
                    linked_owner_only=owner_session.linked(s),
                    usage=remote.get("owner_usage"),
                    until_ms=(remote.get("owner_session") or {}).get("until_ms"),
                    monthly=remote.get("monthly_ai_budget"),
                    service=remote.get("service"),
                )
            )
        )
        return
    if action == "stop" and owner_session.personal(s):
        if remote.get("active") is not False:
            remote = witness.command("pause", operator=True)
        if remote.get("active") is not False:
            raise ValueError()
        print("Worker em pausa. Confira o diário e os recibos no painel.")
        return
    if (
        not verified
        or remote.get("active") is not False
        or remote.get("revoked") is not False
        or remote.get("purpose_version") != 1
    ):
        raise ValueError()
    if action == "pin":
        write_new(approvals / "OWNER_PARTICIPANT", pilot.participant(scope, s.ledger_owner))
        print("Referência do titular gravada em arquivo privado. Worker inalterado.")
        return
    if remote.get("owner_version") != 1:
        raise ValueError()
    if action == "plan" and not s.owner_persona:
        write_new(
            path.with_name("audience.next"),
            json.dumps(
                dict(
                    supervised_pilot=True,
                    general_inbound=False,
                    audience_epoch=s.audience_epoch + 1,
                    ycloud_participants=[s.ledger_owner],
                )
            ),
        )
        print("Próxima lista preparada. Execute a transição em pausa.")
        return
    if s.general_inbound or not s.supervised_pilot:
        raise ValueError()
    if action == "approve-list" and not s.owner_persona:
        limit = s.monthly_brl * 1_000_000
        if limit != remote["monthly_ai_budget"]["limit_microbrl"]:
            raise ValueError()
        write_new(approvals / audience, f"{policy['id']}:{limit}")
        print("Registro da lista preparado. A sessão continua fechada.")
        return
    if (
        action == "window"
        and owner_session.personal(s)
        and type(minutes) is int
        and 1 <= minutes <= 120
    ):
        if operator_replies and owner_session.linked(s):
            raise ValueError()
        if operator_replies and remote.get("owner_replies_version") != 1:
            raise ValueError()
        now = (clock or VerifiedBudgetClock())()
        until = now + minutes * 60_000
        if until > (remote.get("price_review") or policy["monthly_budget"])["valid_until"] or (
            period(now) != period(until - 1)
        ):
            raise ValueError()
        if guest is not None and (
            not owner_session.linked(s)
            or operator_replies
            or pilot.phone(guest) in (s.ledger_owner, s.ycloud_phone)
        ):
            raise ValueError()
        limits = owner_session.Limits(
            guest=pilot.participant(scope, guest) if guest is not None else None,
            id=uuid4().hex,
            until_ms=until,
            max_calls=calls,
            max_submissions=sends,
            max_microbrl=microbrl,
            operator_replies=operator_replies,
        )
        if not owner_session.pinned(remote, limits):
            raise ValueError()
        proof = owner_session.Confirmation(
            audience_scope=audience,
            persona=owner_session.target(s),
            price_reviewed_ms=now,
            owner_session=limits,
        )
        write_new(receipt, proof.model_dump_json(exclude_defaults=True))
        print("Janela preparada. Ativação privada ainda necessária.")
        return
    raise ValueError()


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument(
        "action", choices=("pin", "plan", "approve-list", "window", "stop", "status")
    )
    parser.add_argument("--channels", type=Path, required=True)
    parser.add_argument("--approvals", type=Path, required=True)
    parser.add_argument(
        "--verified",
        action="store_true",
        help="Confirma titular, autorização da etapa e revisão de preços e tetos.",
    )
    parser.add_argument(
        "--operator-replies",
        action="store_true",
        help="Autoriza sugestões e respostas do operador nesta janela, sob os mesmos tetos.",
    )
    for name in ("minutes", "calls", "sends", "microbrl"):
        parser.add_argument("--" + name, type=int)
    args = vars(parser.parse_args())
    args["root"] = args.pop("channels")
    run(**args)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit(
            "Operação não comprovada. Mantenha a pausa e confira os dois lados."
        ) from None
