"""Command-line interface. Only the server subcommand starts a stdio session."""

import argparse
import logging
import os
from importlib import metadata

from ableton_mcp.cli.installer import find_ableton_script_path, install_remote_script

__all__ = [
    "find_ableton_script_path",
    "get_version",
    "install_remote_script",
    "main",
    "parse_args",
    "show_info",
    "show_version",
]


def get_version() -> str:
    try:
        return metadata.version("ableton-mcp")
    except metadata.PackageNotFoundError:
        return "unknown"


def parse_args(args: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="ableton-mcp",
        description="Ableton Live integration through the Model Context Protocol",
    )
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("info", help="List MCP tools without connecting to Live")
    commands.add_parser("version", help="Show version information")

    server = commands.add_parser("server", help="Run the MCP server over stdio")
    server.add_argument("--host", default="127.0.0.1", help=argparse.SUPPRESS)
    server.add_argument("--port", type=int, default=8000, help=argparse.SUPPRESS)
    server.add_argument("--debug", action="store_true", help="Enable debug logging")
    server.add_argument("--pool-size", type=int, help="Override ABLETON_MCP_POOL_SIZE")
    server.add_argument("--pool-timeout", type=float, help="Override ABLETON_MCP_POOL_TIMEOUT")

    # Neither replacement nor a Live restart should be selected by a partial flag.
    install = commands.add_parser(
        "install", help="Install the Ableton Live Remote Script", allow_abbrev=False
    )
    install.add_argument("--ableton-path", help="Path to Live's MIDI Remote Scripts directory")
    install.add_argument(
        "--user-library", help="Existing Ableton User Library for Remote Scripts and Max devices"
    )
    install.add_argument(
        "--list-targets",
        action="store_true",
        help="Only report available targets, installed copies and versions",
    )
    install.add_argument(
        "--dry-run",
        action="store_true",
        help="Only show the selected destination and version comparison",
    )
    install.add_argument("--force", action="store_true", help="Replace a previous installation")
    install.add_argument(
        "--restart",
        action="store_true",
        help="Ask Live to quit normally and reopen after installation. Save your work first.",
    )
    return parser.parse_args(args)


def show_version() -> None:
    print(f"Ableton MCP v{get_version()}")
    print("Ableton Live integration through the Model Context Protocol")
    print("https://github.com/itsuzef/ableton-mcp")


def show_info() -> None:
    from ableton_mcp.contracts.catalog import tool_contract_catalog

    tools = tool_contract_catalog()["tools"]
    names = {tool["name"] for tool in tools}
    names.add("tool_contracts")
    print(f"Ableton MCP v{get_version()}")
    print("\nAvailable MCP tools")
    for name in sorted(names):
        print(f"  - {name}")


def _configure_server(args: argparse.Namespace) -> None:
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
    # Preserve legacy flags for callers. Transport is always stdio.
    os.environ["MCP_HOST"] = args.host
    os.environ["MCP_PORT"] = str(args.port)
    if args.pool_size is not None:
        os.environ["ABLETON_MCP_POOL_SIZE"] = str(args.pool_size)
    if args.pool_timeout is not None:
        os.environ["ABLETON_MCP_POOL_TIMEOUT"] = str(args.pool_timeout)


def main() -> None:
    args = parse_args()
    if args.command == "server":
        _configure_server(args)
        from ableton_mcp.server.app import main as server_main

        server_main()
    elif args.command == "version":
        show_version()
    elif args.command == "info":
        show_info()
    elif args.command == "install":
        try:
            install_remote_script(
                args.ableton_path,
                args.force,
                restart=args.restart,
                user_library=args.user_library,
                list_targets=args.list_targets,
                dry_run=args.dry_run,
            )
        except (OSError, RuntimeError) as exc:
            raise SystemExit(f"Installation failed. {exc}") from exc
    else:
        parse_args(["--help"])


if __name__ == "__main__":
    main()
