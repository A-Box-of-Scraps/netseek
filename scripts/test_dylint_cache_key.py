"""Check which mise changes invalidate the Dylint caches."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from textwrap import dedent

SCRIPT = Path(__file__).with_name("dylint_cache_key.py").resolve()


def cache_inputs(*, cargo_dylint: str = "1", abos_lints: str = "lints-v1", ruff: str = "1") -> dict[str, str]:
    with tempfile.TemporaryDirectory() as temp:
        _ = Path(temp, "mise.toml").write_text(
            dedent(f"""\
                [tools]
                cargo-dylint = {{ version = "{cargo_dylint}", matching = "cargo-dylint" }}
                ruff = "{ruff}"

                [vars]
                abos_lints = "{abos_lints}"
                """)
        )
        output = subprocess.check_output([sys.executable, SCRIPT], cwd=temp, text=True)
        return dict(line.split("=", 1) for line in output.splitlines())


class DylintCacheKeyTest(unittest.TestCase):
    def test_unrelated_updates_preserve_both_caches(self) -> None:
        self.assertEqual(cache_inputs(), cache_inputs(ruff="2"))

    def test_lint_updates_change_only_the_matching_cache(self) -> None:
        self.assertEqual(cache_inputs(cargo_dylint="2"), {"abos": "lints-v1", "dylint": "2"})
        self.assertEqual(cache_inputs(abos_lints="lints-v2"), {"abos": "lints-v2", "dylint": "1"})
