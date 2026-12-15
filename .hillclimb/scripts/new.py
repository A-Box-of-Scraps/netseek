"""Create a new Hillclimb document without touching existing files."""

import argparse
import re
from pathlib import Path

from templates import ROOT, Template, load_templates


def collection_filename(template: Template, title: str, filename: str | None) -> str:
	ids: set[int] = set()
	if template.naming == "sequential":
		for path in ROOT.glob(template.path):
			if (number := template.identifier(path)) is not None:
				ids.add(number)

	if filename is None:
		slug = "-".join(re.findall(r"[^\W_]+", title.lower()))
		if not slug:
			raise ValueError("cannot derive a slug from the title; supply --filename")
		if template.naming == "sequential":
			slug = f"{max(ids, default=0) + 1:04d}-{slug}"
		filename = slug + Path(template.path).suffix
	if template.identifier(Path(filename)) in ids:
		raise ValueError(f"ID already in use: {filename}")
	return filename


def destination(template: Template, title: str, directory: str, filename: str | None) -> Path:
	pattern = Path(template.path)
	if not any(char in template.path for char in "*?["):
		if directory or filename:
			raise ValueError(f"{pattern} has a fixed path")
		target = ROOT / pattern
	else:
		folder = pattern.parent
		if folder.name == "**":
			folder = folder.parent
		if Path(directory).is_absolute() or ".." in Path(directory).parts:
			raise ValueError("expected a relative subdirectory")
		if filename is not None and Path(filename).name != filename:
			raise ValueError("--filename must be a filename, not a path")

		target = ROOT / folder / directory / collection_filename(template, title, filename)

	# Check the resolved location too: a symlink can escape the collection.
	resolved = target.resolve()
	if not resolved.is_relative_to(ROOT) or not resolved.relative_to(ROOT).full_match(pattern):
		raise ValueError(f"destination must match {pattern}")
	return target


def skeleton(template: Template, title: str) -> str:
	values = {field.name: field.default for field in template.metadata if field.default is not None}
	lines: list[str] = []
	for field in template.metadata:
		if field.is_required(values) or field.name in values:
			lines.append(f"- {field.name}: {values.get(field.name, '')}".rstrip())
	blocks = [f"# {title}"]
	if lines:
		blocks.append("\n".join(lines))
	blocks.extend(f"## {section.name}" for section in template.sections if section.is_required(values))
	return "\n\n".join(blocks) + "\n"


class Arguments(argparse.Namespace):
	template: str = ""
	title: str | None = None
	directory: str = ""
	filename: str | None = None


def main() -> None:
	parser = argparse.ArgumentParser(description=__doc__)
	_ = parser.add_argument("template", help="template filename without .yaml")
	_ = parser.add_argument("title", nargs="?", help="document title (optional for fixed paths)")
	_ = parser.add_argument("--directory", default="", help="subdirectory within a recursive collection")
	_ = parser.add_argument("--filename", help="override the generated filename, including .md")
	args = parser.parse_args(namespace=Arguments())
	try:
		templates = load_templates()
		if args.template not in templates:
			parser.error(f"unknown template; choose from {', '.join(templates)}")
		template = templates[args.template]
		if args.title is None and "*" in template.path:
			parser.error("a title is required for a collection")
		title = (args.title or template.name).strip()
		if not title or len(title.splitlines()) != 1:
			parser.error("expected a non-empty, single-line title")
		path = destination(template, title, args.directory, args.filename)
		path.parent.mkdir(parents=True, exist_ok=True)
		with path.open("x", encoding="utf-8") as file:
			_ = file.write(skeleton(template, title))
		print(f"Created {path}")
	except (ValueError, OSError) as exc:
		parser.error(str(exc))


if __name__ == "__main__":
	main()
