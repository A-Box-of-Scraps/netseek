"""Fast-forward an existing remote branch to a verified commit.

Set remote and target in [git] to override origin and its default branch.
Configure lock_timeout_seconds, retry_delays_seconds and retry_jitter in the
optional [land] table of .hillclimb/config.toml. Each delay permits one retry
after a competing advance. Use [] to disable retries and 0 to disable jitter.
"""

import argparse
import os
import random
import subprocess
import time
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import override

from checks import REPOSITORY, check_branch, default_branch, git, project_config
from config import Config, GitConfig
from filelock import FileLock, Timeout


@dataclass(frozen=True)
class Candidate:
	branch: str
	commit: str

	@classmethod
	def current(cls) -> Candidate:
		return cls(git("branch", "--show-current"), git("rev-parse", "--verify", "HEAD"))

	def check(self) -> None:
		if self != Candidate.current():
			raise ValueError("HEAD or source branch changed during integration; inspect the worktree and retry")
		if git("status", "--porcelain", "--untracked-files=all", "--ignore-submodules=none"):
			raise ValueError("working tree is not clean; commit or set aside changes before landing")
		git_dir = Path(git("rev-parse", "--absolute-git-dir"))
		for state in ("rebase-merge", "rebase-apply", "MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "sequencer"):
			if (git_dir / state).exists():
				raise ValueError(f"unfinished Git operation ({state}); finish or abort it before landing")


@dataclass(frozen=True)
class Destination:
	remote: str
	branch: str

	@override
	def __str__(self) -> str:
		return f"{self.remote}/{self.branch}"


def remote_tip(target: Destination) -> str:
	result = git("ls-remote", "--refs", target.remote, f"refs/heads/{target.branch}")
	if not result:
		raise ValueError(f"{target} does not exist")
	return result.split()[0]


def fetch(target: Destination) -> str:
	tracking = f"refs/remotes/{target}"
	_ = git(
		"fetch",
		"--no-tags",
		"--no-recurse-submodules",
		"--refmap=",
		target.remote,
		f"refs/heads/{target.branch}:{tracking}",
	)
	return git("rev-parse", "--verify", tracking)


def common_base(first: str, second: str) -> str:
	base = git("--no-replace-objects", "merge-base", first, second, optional=True)
	if not base:
		raise ValueError("no common ancestor; check the target and make sure the history is complete")
	return base


def inspect(candidate: Candidate, target: Destination) -> None:
	tip = remote_tip(target)
	print(f"Source: {candidate.branch or 'HEAD'} {candidate.commit}")
	print(f"Target: {target} {tip}")
	print("Dry run: no rebase, gate or push", flush=True)
	candidate.check()
	print("Working tree: clean")
	if not git("--no-lazy-fetch", "rev-parse", "--quiet", "--verify", f"{tip}^{{commit}}", optional=True):
		print("Ancestry unknown: fetch the remote tip and retry")
		return
	base = common_base(candidate.commit, tip)
	if base == candidate.commit:
		print("Already integrated")
	elif base == tip:
		print("Ready for verification; no rebase required")
	else:
		print("Rebase required")


def rebase(candidate: Candidate, target: Destination, baseline: str, settings: GitConfig) -> Candidate:
	if candidate.branch == target.branch:
		raise ValueError("refusing to rebase the local target branch; use a separate working branch")
	print(f"Rebasing onto {target} ({baseline})", flush=True)
	result = subprocess.run(
		[
			"git",
			"-c",
			"rerere.enabled=false",
			"rebase",
			"--no-autostash",
			"--no-update-refs",
			"--no-autosquash",
			"--no-fork-point",
			"--rebase-merges",
			baseline,
		],
		cwd=REPOSITORY,
		check=False,
	)
	if result.returncode:
		raise ValueError("rebase failed; resolve conflicts and continue or abort the rebase before retrying")
	rebased = Candidate.current()
	if rebased.branch != candidate.branch or common_base(rebased.commit, baseline) != baseline:
		raise ValueError("rebase did not produce the expected branch and ancestry")
	# The gate reads configuration from the rebased tree. Never let it
	# verify against a different remote than the one we will push to.
	if project_config().git != settings:
		raise ValueError("Git settings changed during rebase; review .hillclimb/config.toml and retry")
	return rebased


def verify(candidate: Candidate, target: Destination) -> None:
	candidate.check()
	gate = REPOSITORY / ".hillclimb/scripts/gate.py"
	# A rebase may have changed the gate's dependencies since land.py started.
	command = ["uv", "run", "--project", ".hillclimb", "--locked", str(gate), "--target", target.branch]
	result = subprocess.run(command, cwd=REPOSITORY, check=False)
	if result.returncode:
		raise ValueError(f"gate failed (exit {result.returncode}); not pushing")
	candidate.check()


def push(candidate: Candidate, target: Destination, baseline: str) -> bool:
	# Enforce fast-forward ancestry locally. An exact lease also rejects a ref
	# deleted, rewound or advanced to an intermediate commit during the gate.
	if common_base(candidate.commit, baseline) != baseline:
		raise ValueError("refusing a non-fast-forward push")
	ref = f"refs/heads/{target.branch}"
	result = subprocess.run(
		[
			"git",
			"push",
			"--porcelain",
			"--no-follow-tags",
			"--no-recurse-submodules",
			f"--force-with-lease={ref}:{baseline}",
			target.remote,
			f"{candidate.commit}:{ref}",
		],
		cwd=REPOSITORY,
		env={**os.environ, "LC_ALL": "C"},
		text=True,
		capture_output=True,
		check=False,
	)
	if result.returncode == 0:
		print(f"Landed {candidate.commit} on {target}")
		return True

	# A transport failure or a policy rejection is not evidence of a race.
	if "(stale info)" in result.stdout or "(failed to update ref)" in result.stdout:
		current = fetch(target)
		if current != baseline and common_base(current, baseline) == baseline:
			return False
	raise ValueError(f"push failed: {result.stderr.strip()}\n{result.stdout.strip()}")


def land(candidate: Candidate, target: Destination, config: Config) -> None:
	common_dir = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir"))
	# Share the origin lock with worktrees running older Hillclimb versions.
	identity = target.branch if target.remote == "origin" else f"{target.remote}\0{target.branch}"
	key = sha256(identity.encode()).hexdigest()
	lock = FileLock(
		common_dir / f"hillclimb-{key}.lock", timeout=config.land.lock_timeout_seconds, fallback_to_soft=False
	)
	delays = config.land.retry_delays_seconds
	for attempt in range(len(delays) + 1):
		with lock:
			candidate.check()
			baseline = fetch(target)
			candidate.check()
			base = common_base(candidate.commit, baseline)
			if base == candidate.commit:
				print(f"Already integrated into {target}")
				return
			if base != baseline:
				candidate = rebase(candidate, target, baseline, config.git)
			verify(candidate, target)
			if push(candidate, target, baseline):
				return

		if attempt == len(delays):
			raise ValueError(f"{target} kept advancing; retry limit reached")
		delay = delays[attempt] * random.uniform(1 - config.land.retry_jitter, 1 + config.land.retry_jitter)
		print(f"{target} advanced; retrying in {delay:.1f}s", flush=True)
		time.sleep(delay)


class Arguments(argparse.Namespace):
	target: str | None = None
	dry_run: bool = False


def main() -> None:
	parser = argparse.ArgumentParser(description=__doc__)
	_ = parser.add_argument("--target", help="short branch name (default: git.target or the remote HEAD)")
	_ = parser.add_argument("--dry-run", action="store_true", help="inspect only; do not fetch or integrate")
	args = parser.parse_args(namespace=Arguments())
	try:
		config = project_config()
		remote = config.git.remote
		if remote not in git("remote").splitlines():
			raise ValueError(f".hillclimb/config.toml: git.remote: no configured Git remote named {remote!r}")
		branch = default_branch(config.git) if args.target is None else args.target
		check_branch(remote, branch)
		target = Destination(remote, branch)
		candidate = Candidate.current()
		if args.dry_run:
			inspect(candidate, target)
		else:
			land(candidate, target, config)
	except Timeout:
		parser.exit(1, "timed out waiting for the target integration lock\n")
	except (ValueError, OSError) as exc:
		parser.exit(1, f"land: {exc}\n")


if __name__ == "__main__":
	main()
