"""Only the fabricated fixture of migration_v7 can become a CI backup."""

import shutil

from rj_studio_ai.livia_pg import cluster
from rj_studio_ai.tribel import command


def closed(folder, origin):
    assert cluster.LOCAL["host"] == "127.0.0.1"
    assert all(getattr(origin, name).parent == folder for name in ("access", "profile", "channels"))
    names = {
        cluster.credentials(place, key)[0]
        for place, key in (
            (origin.access, "control"),
            # Standalone editor of the synthetic fixture (never read by the importer).
            (origin.profile, "control"),
            (origin.profile, origin.config.company_key),
            (origin.channels / origin.config.company_key, "channel"),
        )
    }
    assert len(names) == 4
    with cluster.owner() as db:
        assert {
            r[0] for r in db.execute("SELECT datname FROM pg_database WHERE NOT datistemplate")
        } == {"postgres", *names}
        assert not db.execute(
            "SELECT 1 FROM pg_stat_activity WHERE datname=ANY(%s) "
            "AND backend_type='client backend'",
            (sorted(names),),
        ).fetchone()


def include(folder, source):
    root = folder / "origin"
    root.mkdir(mode=0o700)
    for kind in ("access", "profile", "channels"):
        old = getattr(source, kind)
        assert not any(f.is_symlink() for f in old.rglob("*"))
        shutil.copytree(old, root / kind)
    fields = source.config.model_dump()
    for secret in ("smtp_user", "smtp_password", "mfa_key"):
        fields[secret] = fields[secret].get_secret_value()
    command.export(folder / "linked.json", fields)
