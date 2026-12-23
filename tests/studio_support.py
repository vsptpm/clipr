"""Shared by Studio tests: a temporary Studio folder that can also be removed on Windows (TST-013)."""
import tempfile
from contextlib import contextmanager


@contextmanager
def temporary_studio():
    """`tempfile.TemporaryDirectory()` for tests that run the worker in this process.

    `studio.worker.queued` keeps one read connection open (INF-011). Windows cannot delete `studio.sqlite3` while it is
    open, so the connection is closed before the folder is removed. Nothing else differs from a plain temporary folder.
    """
    with tempfile.TemporaryDirectory() as folder:
        try:
            yield folder
        finally:
            from studio import worker           # imported late: modules that skip without the Studio packages still load
            worker.close_reader()
