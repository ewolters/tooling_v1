"""Typer app wrapper with common configuration."""

from typing import Any

import typer
from rich.console import Console

from .console import console as default_console


class JuniperApp(typer.Typer):
    """Extended Typer app with Juniperware defaults."""

    def __init__(
        self,
        name: str,
        help: str | None = None,
        console: Console | None = None,
        **kwargs: Any,
    ) -> None:
        """Create a new Juniperware CLI app.

        Args:
            name: The name of the CLI tool
            help: Help text for the app
            console: Rich console instance (default: juniperware console)
            **kwargs: Additional arguments passed to Typer
        """
        super().__init__(
            name=name,
            help=help,
            no_args_is_help=True,
            rich_markup_mode="rich",
            pretty_exceptions_enable=True,
            pretty_exceptions_show_locals=False,
            **kwargs,
        )
        self.console = console or default_console

        # Add version callback
        self._add_version_option()

    def _add_version_option(self) -> None:
        """Add --version option to the app."""

        def version_callback(value: bool) -> None:
            if value:
                from juniperware import __version__

                self.console.print(f"{self.info.name} v{__version__}")
                raise typer.Exit()

        # We'll add this as a callback option
        self._version_callback = version_callback


def create_app(
    name: str,
    help: str | None = None,
    **kwargs: Any,
) -> JuniperApp:
    """Create a new Juniperware CLI app.

    Args:
        name: The name of the CLI tool
        help: Help text for the app
        **kwargs: Additional arguments passed to JuniperApp

    Returns:
        Configured JuniperApp instance

    Example:
        app = create_app("juniper-audit", help="5S audit tooling")

        @app.command()
        def run():
            print("Running audit...")
    """
    return JuniperApp(name=name, help=help, **kwargs)
