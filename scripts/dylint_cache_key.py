"""Hash the manifest sections used by the CI Dylint cache."""

import hashlib
import json
import tomllib
from pathlib import Path
from typing import cast


def table(path: str, *keys: str) -> dict[str, object]:
    with Path(path).open("rb") as manifest:
        value: dict[str, object] = tomllib.load(manifest)
    for key in keys:
        value = cast(dict[str, object], value[key])
    return value


def main() -> None:
    tools = table("mise.toml", "tools")
    inputs = {
        "tools": {name: tools[name] for name in ("cargo-dylint", "dylint-link")},
        "dylint": table("Cargo.toml", "workspace", "metadata", "dylint"),
    }
    encoded = json.dumps(inputs, sort_keys=True, separators=(",", ":")).encode()
    print(hashlib.sha256(encoded).hexdigest())


if __name__ == "__main__":
    main()
