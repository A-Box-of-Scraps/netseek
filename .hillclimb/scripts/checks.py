"""Git context and reporting for the project's editable gate."""

import argparse
import os
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from config import Config, GitConfig, load_config

REPOSITORY = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Context:
	repository: Path
	source: str
	target: str
	candidate_commit: str
	target_commit: str
	changed_files: frozenset[str]
	dirty: bool
	remote: str


def git(*args: str, optional: bool = False) -> str:
	result = subprocess.run(
		["git", "--no-optional-locks", *args],
		cwd=REPOSITORY,
		capture_output=True,
		text=True,
		errors="surrogateescape",
		check=False,
	)
	if optional and result.returncode == 1:
		return ""
	if result.returncode:
		raise ValueError(result.stderr.strip() or f"git {args[0]} failed")
	return result.stdout.removesuffix("\n")


def check_branch(remote: str, branch: str) -> None:
	if branch.startswith(("refs/", f"{remote}/", "origin/")) or git("check-ref-format", "--branch", branch) != branch:
		raise ValueError("use a short branch name, not a remote, revision or refspec")


def project_config() -> Config:
	path = REPOSITORY / ".hillclimb/config.toml"
	config = load_config(path)
	try:
		_ = git("check-ref-format", f"refs/remotes/{config.git.remote}/HEAD")
	except ValueError as exc:
		raise ValueError(f"{path}: git.remote: invalid remote name") from exc
	if config.git.target is not None:
		try:
			check_branch(config.git.remote, config.git.target)
		except ValueError as exc:
			raise ValueError(f"{path}: git.target: {exc}") from exc
	return config


def default_branch(settings: GitConfig) -> str:
	if settings.target is not None:
		return settings.target
	prefix = f"refs/remotes/{settings.remote}/"
	default = git("symbolic-ref", "--quiet", prefix + "HEAD", optional=True)
	if not default.startswith(prefix):
		raise ValueError(f"no recorded default branch for {settings.remote}; provide --target <branch>")
	return default.removeprefix(prefix)


def resolve_target(target: str | None, settings: GitConfig) -> tuple[str, str]:
	remote = settings.remote
	if target is None:
		target = default_branch(settings)
		refs = (f"refs/remotes/{remote}/{target}",)
	elif target == "HEAD" or target.startswith(("refs/", f"{remote}/", "origin/")):
		refs = (target,)
	else:
		# Prefer the fetched baseline over a stale local branch, without
		# fetching or moving refs during a development check.
		refs = (f"refs/remotes/{remote}/{target}", f"refs/heads/{target}", target)

	for ref in refs:
		commit = git("rev-parse", "--verify", "--quiet", "--end-of-options", f"{ref}^{{commit}}", optional=True)
		if commit:
			return target, commit
	raise ValueError(f"unknown target {target!r}; fetch the branch or provide an existing --target")


def inspect_candidate(target: str | None) -> Context:
	settings = project_config().git
	target, baseline = resolve_target(target, settings)
	source = git("branch", "--show-current") or "HEAD"
	candidate = git("rev-parse", "--verify", "HEAD")
	diff = git("diff", "--name-only", "-z", "--no-renames", baseline, candidate, "--")
	status = git("status", "--porcelain=v1", "-z", "--no-renames", "--untracked-files=all")
	# Porcelain v1 prefixes each path with two status columns and a space.
	# Disabling rename detection keeps both the old and new paths visible.
	changed = {path for path in diff.split("\0") if path}
	changed.update(record[3:] for record in status.split("\0") if record)
	return Context(REPOSITORY, source, target, candidate, baseline, frozenset(changed), bool(status), settings.remote)


def consumer_environment(repository: Path) -> dict[str, str]:
	"""Undo uv's activation so project checks find the caller's tools."""
	env = os.environ.copy()
	venv = repository / ".hillclimb/.venv"
	if Path(env.get("VIRTUAL_ENV", "")) == venv:
		del env["VIRTUAL_ENV"]
	bin_dir = venv / ("Scripts" if os.name == "nt" else "bin")
	paths = env["PATH"].split(os.pathsep)
	env["PATH"] = os.pathsep.join(path for path in paths if Path(path) != bin_dir)
	return env


class Gate:
	def __init__(self, context: Context) -> None:
		self.context: Context = context
		self.passed: int = 0
		self.failed: list[str] = []

	def require(self, name: str, condition: bool, detail: str = "") -> bool:
		"""Record a project-specific condition without skipping independent checks."""
		if condition:
			self.passed += 1
			print(f"PASS {name}", flush=True)
		else:
			self.failed.append(name)
			print(f"FAIL {name}" + (f": {detail}" if detail else ""), flush=True)
		return condition

	def check(self, name: str, command: list[str]) -> bool:
		"""Stream a command's output and return whether dependent work can proceed."""
		print(f"Checking {name}", flush=True)
		try:
			repo = self.context.repository
			env = consumer_environment(repo)
			# Windows searches the parent process's PATH before applying env.
			if os.name == "nt" and not os.path.dirname(command[0]):
				executable = shutil.which(command[0], path=env["PATH"])
				if not executable:
					return self.require(name, False, f"{command[0]} not found on PATH")
				command = [executable, *command[1:]]
			result = subprocess.run(command, cwd=repo, env=env, check=False)
		except OSError as exc:
			return self.require(name, False, str(exc))
		return self.require(name, result.returncode == 0, f"exit {result.returncode}")


def show_context(context: Context, review_paths: tuple[str, ...]) -> None:
	state = " + uncommitted changes" if context.dirty else ""
	print(f"Candidate: {context.source} {context.candidate_commit}{state}")
	print(f"Remote:    {context.remote}")
	print(f"Target:    {context.target} {context.target_commit}")
	watched = (
		".hillclimb/config.toml",
		".hillclimb/pyproject.toml",
		".hillclimb/uv.lock",
		".hillclimb/scripts",
		".hillclimb/templates",
		*review_paths,
	)
	changes = [path for path in context.changed_files if any(Path(path).is_relative_to(root) for root in watched)]
	if changes:
		print("Review verification changes:")
		for path in sorted(changes):
			print(f"  {path}")


class Arguments(argparse.Namespace):
	target: str | None = None


def run(verify: Callable[[Gate], None], *, review_paths: tuple[str, ...] = ()) -> None:
	parser = argparse.ArgumentParser(description="Run the project gate against a locally known Git target.")
	_ = parser.add_argument("--target", help="branch or revision (default: git.target or the remote HEAD)")
	args = parser.parse_args(namespace=Arguments())
	try:
		context = inspect_candidate(args.target)
	except (OSError, ValueError) as exc:
		parser.error(str(exc))
	show_context(context, review_paths)
	gate = Gate(context)
	verify(gate)
	failures = f": {', '.join(gate.failed)}" if gate.failed else ""
	print(f"{gate.passed} passed, {len(gate.failed)} failed{failures}")
	if gate.failed:
		raise SystemExit(1)
