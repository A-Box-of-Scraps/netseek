"""Check Hillclimb templates, documents and local references without changing them."""

import argparse
import sys
from collections.abc import Callable
from functools import cache
from pathlib import Path

from board import BOARD, render_board
from documents import Document, check_fields, discover, read_document
from templates import load_templates


def check_supersession(doc: Document, lookup: Callable[[Path], Document | None]) -> None:
	for key, reciprocal in (("Supersedes", "Superseded by"), ("Superseded by", "Supersedes")):
		entry = doc.metadata.get(key)
		if not entry:
			continue
		for path in sorted(entry.links):
			if path == doc.path:
				doc.report("a decision cannot supersede itself", entry.line)
				continue
			other = lookup(path)
			if not other:
				continue
			back = other.metadata.get(reciprocal)
			if not back or doc.path not in back.links:
				doc.report(f"{path.name} needs a reciprocal '{reciprocal}' link to {doc.path.name}", entry.line)


def check_board(batches: list[Document]) -> str | None:
	expected = render_board(batches)
	if BOARD.exists():
		if BOARD.read_bytes() == expected.encode("utf-8"):
			return None
		problem = "outdated"
	else:
		# Standalone work doesn't require a board until a batch needs coordination.
		if expected == render_board([]):
			return None
		problem = "missing"
	return f"board/BOARD.md is {problem}. Run: uv run --project .hillclimb --locked .hillclimb/scripts/board.py"


def validate(targets: set[Path]) -> int:
	templates = load_templates()
	check_freshness = "batch" in templates and (not targets or BOARD in targets)
	collection, errors = discover(templates, targets - {BOARD})
	selected = targets.intersection(collection) if targets else set(collection)
	if BOARD in targets:
		selected.update(path for path, key in collection.items() if key == "batch")

	# Targeted checks also need the far end of each supersession link.
	@cache
	def lookup(path: Path) -> Document | None:
		key = collection.get(path)
		return read_document(path, templates[key]) if key else None

	batches: list[Document] = []
	for path in sorted(selected):
		doc = lookup(path)
		if doc is None:
			continue
		key = collection[path]
		check_fields(doc, templates[key], collection)
		if key == "decision":
			check_supersession(doc, lookup)
		elif key == "batch":
			batches.append(doc)
		errors.extend(doc.errors)
	if check_freshness and not errors and (problem := check_board(batches)):
		errors.append(problem)
	for error in errors:
		print(error, file=sys.stderr)
	print(f"Templates: {len(templates)}, documents: {len(selected)}, errors: {len(errors)}.")
	return 1 if errors else 0


class Arguments(argparse.Namespace):
	paths: list[Path] | None = None


def main() -> None:
	parser = argparse.ArgumentParser(description=__doc__)
	_ = parser.add_argument("paths", nargs="*", type=Path, help="check only these documents")
	args = parser.parse_args(namespace=Arguments())
	try:
		targets = {path.resolve() for path in args.paths or []}
		sys.exit(validate(targets))
	except (OSError, ValueError) as exc:
		parser.error(str(exc))


if __name__ == "__main__":
	main()
