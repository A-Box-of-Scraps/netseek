"""Hash the manifest sections used by the CI Dylint cache."""

import hashlib
import json
import tomllib
from pathlib import Path
from typing import cast


def section(path: str, *keys: str) -> object:
    with Path(path).open("rb") as manifest:
        value: object = tomllib.load(manifest)
    for key in keys:
        value = cast(dict[str, object], value)[key]
    return value


def main() -> None:
    inputs = {
        "tools": section("mise.toml", "tools"),
        "dependencies": section("Cargo.toml", "workspace", "dependencies"),
        "dylint": section("Cargo.toml", "workspace", "metadata", "dylint"),
    }
    encoded = json.dumps(inputs, sort_keys=True, separators=(",", ":")).encode()
    print(hashlib.sha256(encoded).hexdigest())


if __name__ == "__main__":
    main()
