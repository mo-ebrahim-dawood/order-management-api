"""Compatibility entry point for the original V3 setup command."""
from pathlib import Path

from alembic import command
from alembic.config import Config


def main():
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "head")


if __name__ == "__main__":
    main()
