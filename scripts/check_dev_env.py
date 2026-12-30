"""Refuse to sync developer tools into the environment used by the stdio client."""

import os
from pathlib import Path


def validate_dev_env(checkout: Path, target: str) -> None:
    checkout = checkout.resolve()
    client = (checkout / ".venv").resolve()
    requested = checkout / target
    # A tool can collapse ".." before following symlinks or after traversing them.
    for path in {requested, Path(os.path.abspath(requested))}:
        dev = path.resolve()
        if (
            not target.strip()
            or dev == checkout
            or dev in checkout.parents
            or dev == client
            or dev in client.parents
            or client in dev.parents
            or (dev.exists() and client.exists() and dev.samefile(client))
        ):
            raise ValueError("DEV_ENV must be separate from the client .venv")


if __name__ == "__main__":
    try:
        validate_dev_env(Path.cwd(), os.environ["DEV_ENV"])
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
