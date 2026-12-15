"""Generate the active batch board from the installed project's documents."""

import argparse
import re
from collections import defaultdict
from urllib.parse import quote

from documents import Document, check_fields, discover, read_document
from templates import ROOT, load_templates

BOARD = ROOT / "board/BOARD.md"


def batch_id(doc: Document) -> int:
	return int(doc.path.stem.partition("-")[0])


def render_board(batches: list[Document]) -> str:
	"""Render already validated batches in a stable order, independent of discovery order."""
	groups: dict[str, list[str]] = defaultdict(list)
	for doc in sorted(batches, key=batch_id):
		if "Status" not in doc.metadata:
			raise ValueError(f"{doc.path.name}: the board requires Status metadata")
		status = doc.metadata["Status"].text
		if status not in {"open", "blocked"}:
			continue
		owner = doc.metadata.get("Responsible")
		name = " ".join(owner.text.split()) if owner else ""
		title = re.sub(r"([\\\[\]])", r"\\\1", " ".join(doc.title.split()))
		link = quote(doc.path.relative_to(BOARD.parent, walk_up=True).as_posix())
		marker = " **Blocked**" if status == "blocked" else ""
		groups[name].append(f"- [{batch_id(doc):04d} - {title}]({link}){marker}")

	blocks = ["# Board", "## Available"]
	if available := groups.pop("", None):
		blocks.append("\n".join(available))
	blocks.append("## Assigned")
	for owner in sorted(groups, key=str.casefold):
		blocks.extend([f"### {owner}", "\n".join(groups[owner])])
	return "\n\n".join(blocks) + "\n"


def generate() -> None:
	templates = load_templates()
	if "batch" not in templates:
		raise ValueError("the board requires a batch template")
	template = templates["batch"]
	collection, errors = discover(templates, set())
	batches: list[Document] = []
	for path, key in collection.items():
		if key != "batch":
			continue
		doc = read_document(path, template)
		check_fields(doc, template, collection)
		errors.extend(doc.errors)
		batches.append(doc)
	if errors:
		raise ValueError("\n".join(errors))

	data = render_board(batches).encode("utf-8")
	if BOARD.is_symlink():
		raise ValueError(f"refusing to overwrite a symbolic link: {BOARD}")
	if BOARD.exists() and BOARD.read_bytes() == data:
		return
	BOARD.parent.mkdir(parents=True, exist_ok=True)
	_ = BOARD.write_bytes(data)


def main() -> None:
	parser = argparse.ArgumentParser(description=__doc__)
	_ = parser.parse_args()
	try:
		generate()
		print(f"Board: {BOARD}")
	except (OSError, ValueError) as exc:
		parser.error(str(exc))


if __name__ == "__main__":
	main()
