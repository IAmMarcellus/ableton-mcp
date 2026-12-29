"""Compatibility exports for ableton_mcp.cli.app."""

from ableton_mcp.cli.app import (
    find_ableton_script_path,
    get_version,
    install_remote_script,
    main,
    parse_args,
    show_info,
    show_version,
)

__all__ = [
    "find_ableton_script_path",
    "get_version",
    "install_remote_script",
    "main",
    "parse_args",
    "show_info",
    "show_version",
]

if __name__ == "__main__":
    main()
