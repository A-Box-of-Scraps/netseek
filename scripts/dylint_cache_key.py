"""Emit independent GitHub Actions cache inputs for the lint library and driver."""

import tomllib
from pathlib import Path


def main() -> None:
    with Path("mise.toml").open("rb") as manifest:
        config = tomllib.load(manifest)
    print(f"abos={config['vars']['abos_lints']}")
    print(f"dylint={config['tools']['cargo-dylint']['version']}")


if __name__ == "__main__":
    main()
