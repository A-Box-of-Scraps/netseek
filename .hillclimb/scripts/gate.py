"""Validate Hillclimb records and run the same checks as netseek CI."""

import sys

from checks import Gate, run


def verify(gate: Gate) -> None:
	_ = gate.check("Hillclimb documents", [sys.executable, ".hillclimb/scripts/validate.py"])
	_ = gate.check("netseek checks", ["mise", "run", "check"])


if __name__ == "__main__":
	run(
		verify,
		review_paths=(
			"mise.toml",
			".github/workflows/CI.yml",
			"packages/netseek/tests",
			"scripts",
		),
	)
