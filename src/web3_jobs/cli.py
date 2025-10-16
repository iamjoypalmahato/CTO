"""Command line interface for the Web3 Jobs scraping toolkit."""

from __future__ import annotations

import typer

from . import __version__

app = typer.Typer(
    add_completion=True,
    help="Utilities for scraping, normalizing, and exporting Web3 job listings.",
)


@app.command()
def version() -> None:
    """Display the application version."""
    typer.echo(__version__)


if __name__ == "__main__":
    app()
