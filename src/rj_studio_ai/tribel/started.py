"""Local process lifetime signal, scoped to a single container's private tmpfs."""

import fcntl
import os
import stat
import sys
from contextlib import contextmanager
from pathlib import Path

SERVICES = ("worker", "alerts", "backup", "prepare", "observe")
ROOT = Path("/tmp")


@contextmanager
def handle(name, *, create=False):
    if name not in SERVICES:
        raise ValueError
    path = ROOT / ("tribel-started-" + name)
    fd = os.open(
        path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | (os.O_CREAT if create else 0), 0o600
    )
    try:
        st = os.fstat(fd)
        if not (
            stat.S_ISREG(st.st_mode)
            and st.st_uid == os.getuid()
            and st.st_nlink == 1
            and not st.st_mode & 0o077
            and not st.st_size
            and os.path.samestat(st, path.lstat())
        ):
            raise ValueError
        yield fd
    finally:
        os.close(fd)


@contextmanager
def service(name):
    if os.getenv("TRIBEL_PACKAGED") != "1":
        yield
        return
    with handle(name, create=True) as fd:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def initialized(name):
    # The kernel releases the lock at process exit, including on SIGKILL.
    with handle(name) as fd:
        try:
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        return False


if __name__ == "__main__":
    try:
        ok = len(sys.argv) == 2 and initialized(sys.argv[1])
    except (OSError, ValueError):
        ok = False
    sys.exit(0 if ok else 1)
