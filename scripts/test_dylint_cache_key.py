"""Check which manifest changes invalidate the Dylint cache."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from textwrap import dedent

SCRIPT = Path(__file__).with_name("dylint_cache_key.py").resolve()


def digest(
    *, cargo_dylint: str = "1", dylint_link: str = "1", ruff: str = "1", anyhow: str = "1", revision: str = "abc"
) -> str:
    with tempfile.TemporaryDirectory() as temp:
        _ = Path(temp, "mise.toml").write_text(
            dedent(f"""\
                [tools]
                cargo-dylint = {{ version = "{cargo_dylint}", matching = "cargo-dylint" }}
                dylint-link = {{ version = "{dylint_link}", matching = "dylint-link" }}
                ruff = "{ruff}"
                """)
        )
        _ = Path(temp, "Cargo.toml").write_text(
            dedent(f"""\
                [workspace.dependencies]
                anyhow = "{anyhow}"

                [workspace.metadata.dylint]
                libraries = [{{ git = "https://example.org/lints.git", rev = "{revision}" }}]
                """)
        )
        return subprocess.check_output([sys.executable, SCRIPT], cwd=temp, text=True).strip()


class DylintCacheKeyTest(unittest.TestCase):
    def test_unrelated_updates_preserve_digest(self) -> None:
        baseline = digest()
        self.assertEqual(baseline, digest(ruff="2"))
        self.assertEqual(baseline, digest(anyhow="2"))

    def test_lint_updates_change_digest(self) -> None:
        baseline = digest()
        self.assertNotEqual(baseline, digest(cargo_dylint="2"))
        self.assertNotEqual(baseline, digest(dylint_link="2"))
        self.assertNotEqual(baseline, digest(revision="def"))
