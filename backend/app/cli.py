"""Entry point for the admin commands:  python -m app.cli <command> --help

Wires the layers together (like main.py does for the web server): brings the database up to date,
then hands over to the command-line presentation layer.
"""
import sys

from .infrastructure import db
from .presentation import cli


def run(argv: list[str] | None = None) -> int:
    db.migrate()
    return cli.main(argv)


if __name__ == "__main__":
    sys.exit(run())
