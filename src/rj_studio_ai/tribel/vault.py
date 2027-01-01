"""Narrow Restic subprocess boundary for encrypted V7 archives."""

import json
import os
import re
import subprocess
from pathlib import Path

from pydantic import SecretStr, model_validator

from rj_studio_ai.livia_pg.identity import Form

from .archive_data import check
from .storage import private


def reference(value):
    check(type(value) is str and re.fullmatch("[a-f0-9]{64}", value))
    return value


class Vault(Form):
    repository: str
    password_file: str
    access: SecretStr | None = None
    secret: SecretStr | None = None

    @property
    def external(self):
        return self.repository.startswith("s3:")

    @classmethod
    def read(cls, path):
        return cls.model_validate_json(private(path))

    @model_validator(mode="after")
    def approved(self):
        p = Path(self.password_file)
        check(p.is_absolute() and p.resolve() == p and len(private(p).strip()) >= 32)
        if self.external:
            # Dedicated, pre-created bucket. No input-controlled network adapter.
            check(
                re.fullmatch(
                    r"s3:https://[a-z0-9]{32}\.r2\.cloudflarestorage\.com/"
                    r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9](?:/[a-z0-9_-]{1,64})?",
                    self.repository,
                )
            )
            check(self.access and self.secret)
            for k in (self.access, self.secret):
                check(re.fullmatch("[a-zA-Z0-9_+/=-]{16,160}", k.get_secret_value()))
        else:
            repo = Path(self.repository)
            check(repo.is_absolute() and repo.resolve() == repo and not p.is_relative_to(repo))
            check(not self.access and not self.secret)
        return self

    def separate(self, *paths):
        for path in paths:
            check(path.is_absolute() and path.resolve() == path)
            if not self.external:
                repo = Path(self.repository)
                check(
                    repo == repo.resolve()
                    and not path.is_relative_to(repo)
                    and not repo.is_relative_to(path)
                )

    def _run(self, *args, cwd, timeout=1800):
        # No ambient proxy, hooks, alternate RESTIC binary or cloud credentials.
        env = dict(
            PATH=os.environ["PATH"],
            HOME=str(cwd),
            RESTIC_REPOSITORY=self.repository,
            RESTIC_PASSWORD_FILE=self.password_file,
            LANG="C",
            GOMAXPROCS="2",
        )
        if self.external:
            env.update(
                AWS_ACCESS_KEY_ID=self.access.get_secret_value(),
                AWS_SECRET_ACCESS_KEY=self.secret.get_secret_value(),
                AWS_DEFAULT_REGION="auto",
            )
        try:
            r = subprocess.run(
                ["restic", "--no-cache", *args],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                env=env,
                cwd=cwd,
                timeout=timeout,
                check=True,
            )
        except (OSError, subprocess.SubprocessError):
            raise RuntimeError("Operação de custódia não confirmada.") from None
        return r.stdout

    def resolve(self, tag, key, cwd):
        reference(key)
        (entry,) = json.loads(self._run("snapshots", "--json", key, cwd=cwd, timeout=120))
        check(entry["id"] == key and entry["tags"] == [tag] and entry["hostname"] == "tribel")
        return entry

    def save(self, folder, tag):
        check(not Path(self.password_file).is_relative_to(folder))
        raw = self._run("backup", "--json", "--host", "tribel", "--tag", tag, ".", cwd=folder)
        (summary,) = (
            x for x in map(json.loads, raw.splitlines()) if x.get("message_type") == "summary"
        )
        key = reference(summary["snapshot_id"])
        self.resolve(tag, key, folder)
        size = summary["total_bytes_processed"]
        added = summary.get("data_added_packed", summary.get("data_added"))
        check(type(size) is int and size >= 0 and type(added) is int and added >= 0)
        return dict(snapshot=key, bytes=size, added_bytes=added)

    def download(self, folder, tag, key, *, tenant=None):
        self.resolve(tag, key, folder)
        select = []
        if tenant is not None:
            check(re.fullmatch("[a-f0-9]{32}", tenant))
            select = ["--include", "/index.json", "--include", "/" + tenant]
        dest = folder / "restored"
        dest.mkdir(mode=0o700)
        self._run("restore", key, "--verify", "--target", str(dest), *select, cwd=folder)
        return dest
