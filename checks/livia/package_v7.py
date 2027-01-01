"""Host orchestrator contracts. No Docker daemon, credentials or root required."""

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "package", Path(__file__).resolve().parents[2] / "infra" / "tribel" / "manage.py"
)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


class Host(unittest.TestCase):
    def test_only_declared_parameters_and_transfer_files(self):
        invalid = [
            ("pending", ["--form", "/transfer/t", "--authority", "/other", "--out", "/transfer/s"]),
            ("import", ["--origin", "/transfer/home", "--out", "/transfer/o"]),
            ("backup-once", ["--interval", "300"]),
            ("freeze", ["--target", "bad"]),
            ("identity", ["--out", "/var/lib/tribel/home"]),
            ("identity", ["--out", "/transfer/../p"]),
            ("identity", ["--out", "/transfer/result", "--out", "/transfer/result"]),
            ("pending", ["--out", "/transfer/result", "--out", "/transfer/result"]),
            ("cut-request", ["--out", "/transfer/y", "--operation", "go"]),
            ("start", ["worker"]),
        ]
        with patch.object(tool, "private"), patch.object(tool, "call") as docker:
            for op, args in invalid:
                with self.subTest(task=op), self.assertRaises(ValueError):
                    tool.handle(Path("/example"), "fake", op, args)
            docker.assert_not_called()

    def test_inspects_running_release_and_watcher(self):
        images = {key: "image-" + key for key in [*tool.CORE, "postgres", "worker"]}
        rows = [
            dict(
                name=name, image="live", revision="r1", reference=tag, status="running", watch=False
            )
            for name, tag in images.items()
        ]

        def check(items=rows, **kwargs):
            return tool.compatible(items, "r1", "live", images, ready=True, **kwargs)

        self.assertEqual(check(), set(images))
        for field, value in [
            ("image", "other"),
            ("revision", "r0"),
            ("reference", "other:tag"),
            ("status", "restarting"),
        ]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                check([rows[0] | {field: value}, *rows[1:]])
        with self.assertRaises(ValueError):
            check(watch=True)
        with self.assertRaises(ValueError):
            check(rows[1:])
        with self.assertRaises(ValueError):
            check([*rows, rows[-1]])
        with self.assertRaises(ValueError):
            tool.compatible(rows, "r2", "live", images, ready=True)

    def test_status_and_stop_do_not_need_the_application_or_its_config(self):
        p = "tribel-" + "e" * 24
        info = {"path": "/example", "project": p, "mode": "local"}
        with (
            patch.object(tool, "private") as check,
            patch.object(Path, "read_bytes", return_value=tool.json.dumps(info).encode()),
            patch.object(tool, "local_control") as control,
            patch.object(tool, "call") as docker,
        ):
            for task, args in (("status", []), ("stop", []), ("stop-extra", ["worker"])):
                tool.handle(Path("/example"), None, task, args)
                control.assert_called_with(p, task, args)
            docker.assert_not_called()
            self.assertEqual(check.call_count, 6)

    def test_extra_stop_repeats_inventory_when_an_ephemeral_capture_just_exited(self):
        project = "tribel-" + "e" * 24
        worker, temporary = "1" * 64, "2" * 64
        listed = worker + "\n" + temporary
        row = "|".join([worker, "running", "id", "worker", "revision", project, "reference", ""])
        failed = tool.subprocess.CalledProcessError(1, "inspect")
        stop = ("container", "stop", "--timeout", "180", worker)
        with patch.object(
            tool,
            "call",
            side_effect=[listed, failed, worker, row, "", worker, row.replace("running", "exited")],
        ) as docker:
            tool.local_control(project, "stop-extra", ["worker"])
            self.assertEqual(
                [c.args for c in docker.call_args_list if c.args[:2] == ("container", "stop")],
                [stop],
            )
        with (
            patch.object(tool, "call", side_effect=[listed, failed, listed]) as docker,
            self.assertRaises(tool.subprocess.CalledProcessError),
        ):
            tool.local_control(project, "stop-extra", ["worker"])
        self.assertEqual(docker.call_count, 3)
        with (
            patch.object(
                tool, "call", side_effect=[listed, failed, worker, failed, temporary, failed]
            ) as docker,
            self.assertRaises(tool.subprocess.CalledProcessError),
        ):
            tool.local_control(project, "stop-extra", ["worker"])
        self.assertEqual(docker.call_count, 6)

    def test_long_capture_allows_emergency_but_excludes_mutations(self):
        with tempfile.TemporaryDirectory() as folder:

            def hold(task):
                return tool.serialized(Path("/example"), task, Path(folder))

            with hold("backup-once"), hold("stop-extra"), hold("status"):
                for task in ["start", "stop", "stop-extra", "backup-once"]:
                    with self.assertRaises(BlockingIOError), hold(task):
                        self.fail("Unexpected concurrent task")
            with hold("start"), hold("status"), self.assertRaises(BlockingIOError), hold("stop"):
                self.fail("Unexpected concurrent start and stop")

    def test_credential_paths_cannot_be_redirected_to_another_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            private = root / "vault-pass"
            private.symlink_to(root / "different")
            with self.assertRaises(ValueError):
                tool.private(private, private.lstat().st_uid)
            vault = root / "vault.json"
            vault.write_text('{"password_file":"/other","repository":"s3:https://example.test"}')
            with patch.object(tool, "private"), self.assertRaises(ValueError):
                tool.vault(root)

    def test_cleanup_failure_distinguishes_a_completed_command_and_an_unknown_result(self):
        import socket

        with (
            tempfile.TemporaryDirectory(dir="/tmp") as tmp,
            patch.object(tool, "private"),
            patch.object(tool, "DB", tool.os.getuid()),
        ):
            state = Path(tmp)
            for folder in ("home", "db", "source-data", "source-socket", "source-client"):
                (state / folder).mkdir()
            (state / "home" / "FREEZE").write_bytes(b"maintenance\n")
            (state / "source-client" / ".s.PGSQL.5432").touch()
            point = state / "source-socket" / ".s.PGSQL.5432"
            cid = "f" * 64
            for completed in (True, False):
                with (
                    socket.socket(socket.AF_UNIX) as sock,
                    patch.object(
                        tool,
                        "call",
                        side_effect=[
                            "true",
                            "",
                            tool.subprocess.CalledProcessError(1, "stop"),
                            cid,
                        ],
                    ),
                ):

                    def compose(*args, **kwargs):
                        sock.bind(str(point))
                        return cid

                    with (
                        self.assertRaises(tool.ReaderCleanup) as problem,
                        tool.reader(state, compose),
                    ):
                        if not completed:
                            raise ValueError
                    self.assertEqual(problem.exception.completed, completed)
                point.unlink()

    def test_reader_refuses_an_occupied_socket_and_always_stops_its_own_container(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(tool, "private"),
            patch.object(tool, "call") as docker,
        ):
            state = Path(tmp)
            for parent in ("home", "db", "source-data", "source-socket", "source-client"):
                (state / parent).mkdir()
            (state / "home" / "FREEZE").write_bytes(b"maintenance\n")
            (state / "source-client" / ".s.PGSQL.5432").touch()
            point = state / "source-socket" / ".s.PGSQL.5432"
            point.touch()
            with self.assertRaises(ValueError), tool.reader(state, docker):
                self.fail("An existing socket must block this migration")
            docker.assert_not_called()
            point.unlink()
            cid = "1" * 64
            docker.side_effect = [cid, "false", ""]
            with self.assertRaises(ValueError), tool.reader(state, docker):
                self.fail("An unverified reader must not transfer")
            docker.assert_called_with("container", "stop", "--timeout", "60", cid, capture=True)


if __name__ == "__main__":
    unittest.main()
