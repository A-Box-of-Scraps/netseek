"""Shared template rules for document creation and validation."""

import re
from datetime import date
from pathlib import Path
from typing import ClassVar, Literal, Protocol

from pydantic import BaseModel, ConfigDict
from ruamel.yaml import YAML, YAMLError

ROOT = Path(__file__).resolve().parents[1]


class TemplateReader(Protocol):
	"""Keep untyped YAML input opaque until the template schema validates it."""

	def load(self, stream: Path, /) -> object: ...


class Rule(BaseModel):
	model_config: ClassVar[ConfigDict] = ConfigDict(
		extra="forbid", strict=True, str_strip_whitespace=True, str_min_length=1
	)


class Links(Rule):
	template: str
	minimum: int = 1


class Content(Rule):
	required: bool = False
	guidance: str = ""


class Section(Content):
	name: str
	required_when: dict[str, list[str]] = {}
	links: Links | None = None

	def is_required(self, values: dict[str, str]) -> bool:
		return self.required or any(values.get(key) in allowed for key, allowed in self.required_when.items())

	def check_condition(self, metadata: dict[str, Metadata]) -> None:
		if len(self.required_when) > 1 or (self.required_when and self.required):
			raise ValueError(f"{self.name}: use required or a single required_when condition")
		for key, values in self.required_when.items():
			if key not in metadata or not values:
				raise ValueError(f"{self.name}: invalid required_when condition on {key!r}")
			for value in values:
				if error := metadata[key].check_value(value):
					raise ValueError(f"{self.name}: required_when {key}: {error}")


class Metadata(Section):
	type: Literal["text", "date"] = "text"
	choices: list[str] | None = None
	default: str | None = None

	def check_definition(self) -> None:
		if self.choices is not None and not self.choices:
			raise ValueError(f"{self.name}: empty choices")
		if self.default is not None and (error := self.check_value(self.default)):
			raise ValueError(f"{self.name} default: {error}")

	def check_value(self, value: str) -> str | None:
		if self.choices is not None and value not in self.choices:
			return f"expected one of {', '.join(self.choices)}"
		if self.type == "date":
			try:
				if date.fromisoformat(value).isoformat() == value:
					return None
			except ValueError:
				pass
			return "expected a valid date (YYYY-MM-DD)"
		return None


class Template(Rule):
	name: str
	path: str
	description: str = ""
	guidance: str = ""
	naming: Literal["slug", "sequential"] | None = None
	required: bool = False
	title: Content = Content()
	introduction: Content = Content()
	metadata: list[Metadata] = []
	sections: list[Section] = []

	def identifier(self, path: Path) -> int | None:
		"""Check the filename and return its collection-local ID, if any."""
		if not self.naming:
			return None
		slug = path.stem
		number = None
		if self.naming == "sequential":
			prefix, _, slug = slug.partition("-")
			if not re.fullmatch(r"[0-9]{4,}", prefix) or int(prefix) == 0:
				raise ValueError("expected a positive, zero-padded ID followed by a slug")
			number = int(prefix)
		if not re.fullmatch(r"[^\W_]+(?:-[^\W_]+)*", slug) or slug.lower() != slug:
			raise ValueError(f"expected a lowercase kebab-case slug, got {slug!r}")
		return number

	@classmethod
	def read(cls, path: Path, reader: TemplateReader, templates: set[str]) -> Template:
		try:
			template = cls.model_validate(reader.load(path))
			template.check(templates)
			return template
		except (ValueError, YAMLError) as exc:
			raise ValueError(f"templates/{path.name}: {exc}") from exc

	def check(self, templates: set[str]) -> None:
		if Path(self.path).is_absolute() or ".." in Path(self.path).parts:
			raise ValueError("path must be relative to the Hillclimb directory")
		for fields in (self.metadata, self.sections):
			seen: set[str] = set()
			for field in fields:
				if field.name in seen:
					raise ValueError(f"duplicate field {field.name!r}")
				seen.add(field.name)
		metadata = {field.name: field for field in self.metadata}
		for field in self.metadata:
			field.check_definition()
		for field in [*self.metadata, *self.sections]:
			if field.links:
				if field.links.template not in templates:
					raise ValueError(f"{field.name}: unknown template {field.links.template!r}")
				if field.links.minimum < 1:
					raise ValueError(f"{field.name}: links.minimum must be positive")
			field.check_condition(metadata)


def load_templates(root: Path = ROOT) -> dict[str, Template]:
	paths = {path.stem: path for path in (root / "templates").glob("*.yaml")}
	if not paths:
		raise ValueError(f"No YAML templates found in {root / 'templates'}")
	reader = YAML(typ="safe")
	return {key: Template.read(path, reader, set(paths)) for key, path in sorted(paths.items())}
