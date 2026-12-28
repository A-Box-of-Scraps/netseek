"""Offline release recovery against a real Git remote."""

import os
import subprocess
import tempfile
import unittest
from collections.abc import Generator
from contextlib import chdir, contextmanager
from functools import partial
from pathlib import Path
from unittest.mock import patch

from scripts import publish


@contextmanager
def capture_git_output() -> Generator[None, None, None]:
    # Git writes to inherited file descriptors, bypassing unittest's Python stream buffers.
    with tempfile.TemporaryFile(mode="w+", errors="replace") as log:
        run = partial(subprocess.run, stdout=log, stderr=log)
        with patch.object(subprocess, "run", run):
            try:
                yield
            except Exception as error:
                _ = log.seek(0)
                error.add_note(log.read())
                raise


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True).strip()


class RecoveryTest(unittest.TestCase):
    @capture_git_output()
    def test_retry_after_rejected_push(self) -> None:
        with tempfile.TemporaryDirectory() as temp, chdir(temp):
            remote = Path(temp, "origin.git")
            _ = git("init", "--bare", "-b", "main", str(remote))
            _ = git("clone", str(remote), "release")
            artifact = Path(temp, "artifact")
            artifact.mkdir()
            notes = "## [Unreleased]\n\n- A fix\n"
            with chdir("release"):
                _ = git("config", "user.name", "test")
                _ = git("config", "user.email", "test@example.org")
                path = Path("CHANGELOG.md")
                _ = path.write_text(notes)
                _ = git("add", ".")
                _ = git("commit", "-m", "source")
                source = git("rev-parse", "HEAD")
                _ = git("push", "origin", "main")
                _ = git("clone", str(remote), "../retry")
                release = publish.Release(name="demo", version="1.0.0", changelog=str(path))
                with (
                    patch.object(publish, "select_crates", return_value=[release]),
                    patch.dict(os.environ, GITHUB_OUTPUT=str(Path(temp, "output"))),
                ):
                    publish.prepare(artifact)
                with chdir("../retry"):
                    _ = git(
                        "-c",
                        "user.name=test",
                        "-c",
                        "user.email=test@example.org",
                        "commit",
                        "--allow-empty",
                        "-m",
                        "advance",
                    )
                    _ = git("push", "origin", "main")
                with (
                    patch.dict(os.environ, GITHUB_REF="refs/heads/main"),
                    self.assertRaises(subprocess.CalledProcessError),
                ):
                    publish.push_changelogs([str(path)])
            with chdir("retry"), patch.dict(os.environ, GITHUB_REF="refs/heads/main"):
                with (
                    patch.object(publish, "index_versions", return_value=[]),
                    self.assertRaisesRegex(RuntimeError, "not published"),
                ):
                    publish.finalize(artifact, source)
                with patch.object(publish, "index_versions", return_value=["1.0.0"]):
                    _ = path.write_text(notes + "- Another fix\n")
                    _ = git("-c", "user.name=test", "-c", "user.email=test@example.org", "commit", "-am", "new notes")
                    with self.assertRaisesRegex(RuntimeError, "diverged"):
                        publish.finalize(artifact, source)
                    _ = git("revert", "--no-commit", "HEAD")
                    _ = git("-c", "user.name=test", "-c", "user.email=test@example.org", "commit", "-m", "resolve")
                    publish.finalize(artifact, source)
                    finalized = git("rev-parse", "HEAD")
                    self.assertEqual(finalized, git("--git-dir", str(remote), "rev-parse", "main"))
                    self.assertIn("## [1.0.0] - ", path.read_text())
                    self.assertIn("- A fix", path.read_text())
                    publish.finalize(artifact, source)
                    self.assertEqual(git("rev-parse", "HEAD"), finalized)
