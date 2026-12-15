"""Project settings for Hillclimb scripts."""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from threading import TIMEOUT_MAX
from typing import cast


@dataclass(frozen=True)
class LandConfig:
	lock_timeout_seconds: float = 600
	retry_delays_seconds: tuple[float, ...] = (1, 3, 10)
	retry_jitter: float = 0.2


@dataclass(frozen=True)
class GitConfig:
	remote: str = "origin"
	target: str | None = None


@dataclass(frozen=True)
class Config:
	git: GitConfig = GitConfig()
	land: LandConfig = LandConfig()


def parse_git(settings: dict[str, object]) -> GitConfig:
	remote = settings.pop("remote", GitConfig().remote)
	if not isinstance(remote, str) or not remote or remote.startswith(("-", "/")) or remote.strip() != remote:
		raise ValueError("git.remote: expected a Git remote name")
	target = settings.pop("target", None)
	if target is not None and (not isinstance(target, str) or not target or target.strip() != target):
		raise ValueError("git.target: expected a short branch name")
	if settings:
		raise ValueError(f"unknown setting: git.{next(iter(settings))}")
	return GitConfig(remote, target)


def number(key: str, value: object) -> float:
	if isinstance(value, bool) or not isinstance(value, (int, float)):
		raise TypeError(f"{key}: expected a number")
	if not -TIMEOUT_MAX <= value <= TIMEOUT_MAX:
		raise ValueError(f"{key}: expected a finite number within the platform timeout range")
	return float(value)


def parse_land(settings: dict[str, object]) -> LandConfig:
	# Consume known keys so a misspelling cannot silently select a default.
	defaults = LandConfig()
	timeout = number("land.lock_timeout_seconds", settings.pop("lock_timeout_seconds", defaults.lock_timeout_seconds))
	if timeout <= 0:
		raise ValueError("land.lock_timeout_seconds: expected a positive timeout")

	delays = settings.pop("retry_delays_seconds", list(defaults.retry_delays_seconds))
	if not isinstance(delays, list):
		raise TypeError("land.retry_delays_seconds: expected an array")
	schedule = tuple(number("land.retry_delays_seconds", delay) for delay in cast(list[object], delays))
	if any(delay < 0 for delay in schedule):
		raise ValueError("land.retry_delays_seconds: expected non-negative delays")

	jitter = number("land.retry_jitter", settings.pop("retry_jitter", defaults.retry_jitter))
	if not 0 <= jitter <= 1:
		raise ValueError("land.retry_jitter: expected a fraction between 0 and 1")

	if any(delay * (1 + jitter) > TIMEOUT_MAX for delay in schedule):
		raise ValueError("land.retry_delays_seconds: delay with jitter exceeds the platform timeout range")
	if settings:
		raise ValueError(f"unknown setting: land.{next(iter(settings))}")
	return LandConfig(timeout, schedule, jitter)


def table(config: dict[str, object], key: str) -> dict[str, object]:
	value = config.pop(key, {})
	if not isinstance(value, dict):
		raise TypeError(f"{key}: expected a table")
	return cast(dict[str, object], value)


def load_config(path: Path) -> Config:
	try:
		with path.open("rb") as file:
			config: dict[str, object] = tomllib.load(file)
		settings = Config(git=parse_git(table(config, "git")), land=parse_land(table(config, "land")))
		if config:
			raise ValueError(f"unknown setting: {next(iter(config))}")
		return settings
	except FileNotFoundError:
		return Config()
	except (TypeError, ValueError) as exc:
		raise ValueError(f"{path}: {exc}") from exc
